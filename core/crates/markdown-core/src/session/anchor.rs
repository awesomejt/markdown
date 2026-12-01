//! Scroll/reading anchors: a value recording a position in one snapshot that
//! resolves best-effort against another snapshot of the same lineage.
//!
//! Anchorable blocks are leaf blocks in reading order (paragraph, heading,
//! code block, rule, table, unsupported block). Container blocks are descended.
//! Within a snapshot a block is identified by its `NodeId`; across snapshots by
//! a content fingerprint, its occurrence ordinal and its neighbours.
use super::{Generation, Snapshot};
use crate::{Node, NodeId, NodeKind};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// Current wire version of [`Anchor`].
pub const ANCHOR_VERSION: u32 = 1;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BlockKind {
    Paragraph,
    Heading,
    CodeBlock,
    ThematicBreak,
    Table,
    Unsupported,
}
impl BlockKind {
    fn tag(self) -> u8 {
        self as u8 + 1
    }
}

/// Persistable position. Fingerprints are deterministic, non-cryptographic
/// FNV-1a hashes of block source; treat anchors as private document-derived
/// state (never log them). All fields are untrusted on input.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Anchor {
    pub version: u32,
    /// Generation it was taken from; informational only across sessions.
    pub generation: Generation,
    /// Snapshot-local block node ID at creation.
    pub node: NodeId,
    pub kind: BlockKind,
    pub fingerprint: u64,
    /// Index among earlier blocks with the same kind and fingerprint.
    pub occurrence: u32,
    /// Byte offset within the block's source span.
    pub offset: u64,
    /// Absolute source byte offset and source length at creation.
    pub source_offset: u64,
    pub source_len: u64,
    /// Fingerprints of the neighbouring anchorable blocks, if any.
    pub previous: Option<u64>,
    pub next: Option<u64>,
    /// Fingerprint of the nearest preceding heading block, if any.
    pub section: Option<u64>,
}

/// How faithfully an anchor resolved.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AnchorMatch {
    /// The same block content was found; the intra-block offset is preserved.
    Exact,
    /// The block changed but was identified by kind and neighbours; the offset
    /// is clamped to the new block.
    Relocated,
    /// The block is gone; this is the closest surviving block, offset zero.
    Nearest,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ResolvedAnchor {
    pub quality: AnchorMatch,
    pub node: NodeId,
    /// Byte offset within the block span (a UTF-8 boundary).
    pub offset: u64,
    /// Absolute source byte offset (a UTF-8 boundary).
    pub source_offset: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AnchorError {
    /// The snapshot has no anchorable block (for example an empty document).
    NoBlocks,
    UnknownNode,
    UnsupportedVersion,
}
impl std::fmt::Display for AnchorError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::NoBlocks => "no_blocks",
            Self::UnknownNode => "unknown_node",
            Self::UnsupportedVersion => "unsupported_version",
        })
    }
}
impl std::error::Error for AnchorError {}

struct Block {
    node: usize,
    kind: BlockKind,
    start: u64,
    end: u64,
    fingerprint: u64,
    occurrence: u32,
    section: Option<u64>,
}

/// Node ID to node index. Parser output uses dense `n{i}` IDs, which resolve
/// arithmetically; other validated layouts keep a string map (CORE-008).
enum NodeIds {
    Dense(usize),
    Map(HashMap<String, usize>),
}
impl NodeIds {
    /// `dense` comes from model validation, which already checked every ID.
    fn new(nodes: &[Node], dense: bool) -> Self {
        if dense {
            Self::Dense(nodes.len())
        } else {
            Self::Map(
                nodes
                    .iter()
                    .enumerate()
                    .map(|(i, n)| (n.id.0.clone(), i))
                    .collect(),
            )
        }
    }
    fn get(&self, id: &NodeId) -> Option<usize> {
        match self {
            Self::Dense(len) => crate::dense_id_index(&id.0, b'n').filter(|i| i < len),
            Self::Map(map) => map.get(&id.0).copied(),
        }
    }
}

/// Lazily built per-snapshot index of anchorable blocks in reading order.
pub(crate) struct BlockIndex {
    blocks: Vec<Block>,
    by_id: NodeIds,
}

fn fnv1a(tag: u8, bytes: &[u8]) -> u64 {
    let mut hash: u64 = 0xcbf2_9ce4_8422_2325;
    for &b in std::iter::once(&tag).chain(bytes) {
        hash ^= u64::from(b);
        hash = hash.wrapping_mul(0x0100_0000_01b3);
    }
    hash
}
fn leaf_kind(kind: &NodeKind) -> Option<BlockKind> {
    Some(match kind {
        NodeKind::Paragraph { .. } => BlockKind::Paragraph,
        NodeKind::Heading { .. } => BlockKind::Heading,
        NodeKind::CodeBlock { .. } => BlockKind::CodeBlock,
        NodeKind::ThematicBreak {} => BlockKind::ThematicBreak,
        NodeKind::Table { .. } => BlockKind::Table,
        NodeKind::UnsupportedBlock { .. } => BlockKind::Unsupported,
        _ => return None,
    })
}
fn container(kind: &NodeKind) -> bool {
    matches!(
        kind,
        NodeKind::BlockQuote { .. }
            | NodeKind::List { .. }
            | NodeKind::ListItem { .. }
            | NodeKind::FootnoteDefinition { .. }
            | NodeKind::Alert { .. }
    )
}

impl BlockIndex {
    /// Iterative walk over a validated tree; bounded by the node count.
    pub(crate) fn new(source: &str, roots: &[NodeId], nodes: &[Node], dense_ids: bool) -> Self {
        let by_id = NodeIds::new(nodes, dense_ids);
        let mut blocks = Vec::new();
        let mut occurrences: HashMap<(BlockKind, u64), u32> = HashMap::new();
        let mut section = None;
        let mut stack: Vec<&NodeId> = roots.iter().rev().collect();
        while let Some(id) = stack.pop() {
            let Some(i) = by_id.get(id) else { continue };
            let node = &nodes[i];
            if let Some(kind) = leaf_kind(&node.content) {
                let text = node.span.slice(source).unwrap_or("");
                let fingerprint = fnv1a(kind.tag(), text.as_bytes());
                let seen = occurrences.entry((kind, fingerprint)).or_insert(0);
                let occurrence = *seen;
                *seen = seen.saturating_add(1);
                blocks.push(Block {
                    node: i,
                    kind,
                    start: node.span.start,
                    end: node.span.end,
                    fingerprint,
                    occurrence,
                    section,
                });
                if kind == BlockKind::Heading {
                    section = Some(fingerprint);
                }
            } else if container(&node.content) {
                stack.extend(node.content.children().iter().rev());
            }
        }
        Self { blocks, by_id }
    }
    fn fingerprint_at(&self, i: Option<usize>) -> Option<u64> {
        i.and_then(|i| self.blocks.get(i)).map(|b| b.fingerprint)
    }
    fn neighbours(&self, i: usize) -> (Option<u64>, Option<u64>) {
        (
            self.fingerprint_at(i.checked_sub(1)),
            self.fingerprint_at(i.checked_add(1)),
        )
    }
    /// Block containing `offset`, else the first block after it, else the last.
    fn locate(&self, offset: u64) -> Option<usize> {
        let after = self.blocks.partition_point(|b| b.end <= offset);
        if after < self.blocks.len() {
            Some(after)
        } else {
            self.blocks.len().checked_sub(1)
        }
    }
}

fn floor_boundary(source: &str, mut offset: usize) -> usize {
    offset = offset.min(source.len());
    while !source.is_char_boundary(offset) {
        offset -= 1;
    }
    offset
}
/// Distance between a candidate start in the new source and the anchor's
/// proportional position, compared without floating point.
fn distance(anchor: &Anchor, start: u64, new_len: u64) -> u128 {
    let candidate = u128::from(start) * u128::from(anchor.source_len.max(1));
    let target = u128::from(anchor.source_offset) * u128::from(new_len.max(1));
    candidate.abs_diff(target)
}

impl Snapshot {
    /// Anchor for an absolute source byte offset (for example the first
    /// visible character). Offsets between blocks snap to the next block.
    pub fn anchor_at(&self, source_offset: u64) -> Result<Anchor, AnchorError> {
        let index = self.blocks();
        let i = index.locate(source_offset).ok_or(AnchorError::NoBlocks)?;
        let block = &index.blocks[i];
        let source_offset = source_offset.clamp(block.start, block.end);
        let source_offset = floor_boundary(
            self.source(),
            usize::try_from(source_offset).unwrap_or(usize::MAX),
        ) as u64;
        let (previous, next) = index.neighbours(i);
        let (_, nodes) = self.structure();
        Ok(Anchor {
            version: ANCHOR_VERSION,
            generation: self.generation,
            node: nodes[block.node].id.clone(),
            kind: block.kind,
            fingerprint: block.fingerprint,
            occurrence: block.occurrence,
            offset: source_offset.saturating_sub(block.start),
            source_offset,
            source_len: self.source().len() as u64,
            previous,
            next,
            section: block.section,
        })
    }
    /// Anchor for a byte offset within any node (block, container or inline).
    pub fn anchor_for(&self, node: &NodeId, offset: u64) -> Result<Anchor, AnchorError> {
        let index = self.blocks();
        let (_, nodes) = self.structure();
        let i = index.by_id.get(node).ok_or(AnchorError::UnknownNode)?;
        let span = nodes[i].span;
        self.anchor_at(span.start.saturating_add(offset).min(span.end))
    }
    /// Resolve an anchor (possibly from an older snapshot or a previous
    /// process) against this snapshot. `Ok(None)` means the position is lost
    /// because this snapshot has no anchorable blocks.
    pub fn resolve(&self, anchor: &Anchor) -> Result<Option<ResolvedAnchor>, AnchorError> {
        if anchor.version != ANCHOR_VERSION {
            return Err(AnchorError::UnsupportedVersion);
        }
        let index = self.blocks();
        if index.blocks.is_empty() {
            return Ok(None);
        }
        let new_len = self.source().len() as u64;
        let best = |candidates: &mut dyn Iterator<Item = (usize, u32)>| {
            candidates.max_by(|(a, sa), (b, sb)| {
                let (da, db) = (
                    distance(anchor, index.blocks[*a].start, new_len),
                    distance(anchor, index.blocks[*b].start, new_len),
                );
                // Highest score, then nearest proportional position, then earliest.
                sa.cmp(sb).then(db.cmp(&da)).then(b.cmp(a))
            })
        };
        // Only a real shared neighbour counts; absent == absent earns nothing.
        let same = |a: Option<u64>, b: Option<u64>| a.is_some() && a == b;
        // Context score: shared predecessor/successor (2 each), same heading (1).
        let context = |i: usize| {
            let (previous, next) = index.neighbours(i);
            let (p, n) = (same(previous, anchor.previous), same(next, anchor.next));
            let section = same(index.blocks[i].section, anchor.section);
            (
                p || n,
                2 * u32::from(p) + 2 * u32::from(n) + u32::from(section),
            )
        };
        // 1. Identical content; occurrence only breaks context ties.
        let exact = best(
            &mut index
                .blocks
                .iter()
                .enumerate()
                .filter(|(_, b)| b.kind == anchor.kind && b.fingerprint == anchor.fingerprint)
                .map(|(i, b)| {
                    (
                        i,
                        2 * context(i).1 + u32::from(b.occurrence == anchor.occurrence),
                    )
                }),
        )
        .map(|(i, score)| (i, score / 2));
        // 2. Same kind with a shared neighbour, excluding the old neighbours.
        let relocated = best(&mut index.blocks.iter().enumerate().filter_map(|(i, b)| {
            if b.kind != anchor.kind
                || Some(b.fingerprint) == anchor.previous
                || Some(b.fingerprint) == anchor.next
            {
                return None;
            }
            let (neighbour, score) = context(i);
            neighbour.then_some((i, score))
        }));
        // 3. Nearest survivor: after the old predecessor, the old successor,
        // the enclosing heading, then the proportional source position.
        let find = |fingerprint: Option<u64>| {
            let fingerprint = fingerprint?;
            best(
                &mut index
                    .blocks
                    .iter()
                    .enumerate()
                    .filter(|(_, b)| b.fingerprint == fingerprint)
                    .map(|(i, _)| (i, 0)),
            )
            .map(|(i, _)| i)
        };
        // A surviving old neighbour pins the position (step 3 below).
        let anchored = find(anchor.previous)
            .map(|i| (i + 1).min(index.blocks.len() - 1))
            .or_else(|| find(anchor.next));
        // Identical content wins unless an edited block sits in a strictly
        // better-matching context (for example a duplicate elsewhere). An
        // identical block without a shared neighbour is only trusted when no
        // surviving neighbour pins a position: otherwise it is likely an
        // unrelated duplicate of a deleted block.
        let exact = exact.filter(|&(i, _)| context(i).0 || anchored.is_none());
        match (exact, relocated) {
            (Some((i, e)), Some((_, r))) if e >= r => {
                return Ok(Some(self.resolved(i, anchor.offset, AnchorMatch::Exact)));
            }
            (Some((i, _)), None) => {
                return Ok(Some(self.resolved(i, anchor.offset, AnchorMatch::Exact)));
            }
            (_, Some((i, _))) => {
                return Ok(Some(self.resolved(
                    i,
                    anchor.offset,
                    AnchorMatch::Relocated,
                )));
            }
            (None, None) => {}
        }
        let nearest = anchored.or_else(|| find(anchor.section)).or_else(|| {
            let target = u128::from(anchor.source_offset) * u128::from(new_len)
                / u128::from(anchor.source_len.max(1));
            index.locate(u64::try_from(target).unwrap_or(u64::MAX))
        });
        Ok(nearest.map(|i| self.resolved(i, 0, AnchorMatch::Nearest)))
    }
    fn resolved(&self, i: usize, offset: u64, quality: AnchorMatch) -> ResolvedAnchor {
        let index = self.blocks();
        let block = &index.blocks[i];
        let (_, nodes) = self.structure();
        let wanted = block.start.saturating_add(offset).min(block.end);
        let source_offset =
            floor_boundary(self.source(), usize::try_from(wanted).unwrap_or(usize::MAX)) as u64;
        // Spans are UTF-8 boundaries, so flooring never crosses the block start.
        let source_offset = source_offset.max(block.start);
        ResolvedAnchor {
            quality,
            node: nodes[block.node].id.clone(),
            offset: source_offset - block.start,
            source_offset,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{DocumentId, ParseLimits, RevisionId, SourceSpan, parse_markdown};
    use std::sync::Arc;

    const SOURCE: &str = "# Title\n\nFirst paragraph.\n\n> Quoted *text*.\n\n- one\n- two\n\n\
                          | a | b |\n| - | - |\n| 1 | 2 |\n\n```\ncode\n```\n\n---\n\n\
                          First paragraph.\n\n## Next\n\nLast words.\n";

    fn parsed() -> crate::Document {
        let id = DocumentId("doc".into());
        let revision = RevisionId("r1".into());
        parse_markdown(SOURCE, id, revision, ParseLimits::default()).unwrap()
    }

    /// The same document with every parser ID `n{i}` renamed to `x{i}`, so
    /// validation sees a non-dense layout and the index keeps a string map.
    fn renamed() -> crate::Document {
        let json = String::from_utf8(parsed().to_json().unwrap()).unwrap();
        let mut out = String::with_capacity(json.len());
        let mut rest = json.as_str();
        while let Some(at) = rest.find("\"n") {
            let digits = rest[at + 2..]
                .bytes()
                .take_while(u8::is_ascii_digit)
                .count();
            let is_id = digits > 0 && rest[at + 2 + digits..].starts_with('"');
            out.push_str(&rest[..at]);
            out.push_str(if is_id { "\"x" } else { "\"n" });
            rest = &rest[at + 2..];
        }
        out.push_str(rest);
        assert_ne!(json, out, "fixture IDs were renamed");
        crate::Document::from_json(out.as_bytes(), SOURCE, Default::default()).unwrap()
    }

    fn snapshot(document: crate::Document) -> Snapshot {
        Snapshot::detached(Arc::from(SOURCE), super::super::SnapshotModel::V1(document))
    }

    #[test]
    fn dense_and_mapped_ids_build_identical_indexes() {
        let (dense, mapped) = (snapshot(parsed()), snapshot(renamed()));
        assert!(dense.dense_ids());
        assert!(!mapped.dense_ids());
        assert!(matches!(dense.blocks().by_id, NodeIds::Dense(_)));
        assert!(matches!(mapped.blocks().by_id, NodeIds::Map(_)));
        let rename = |id: &NodeId| NodeId(id.0.replacen('n', "x", 1));
        for offset in 0..=SOURCE.len() as u64 {
            let (a, b) = (
                dense.anchor_at(offset).unwrap(),
                mapped.anchor_at(offset).unwrap(),
            );
            assert_eq!(
                Anchor {
                    node: rename(&a.node),
                    ..a.clone()
                },
                b
            );
            let (ra, rb) = (
                dense.resolve(&b).unwrap().unwrap(),
                mapped.resolve(&a).unwrap().unwrap(),
            );
            assert_eq!(
                (ra.quality, ra.source_offset),
                (rb.quality, rb.source_offset)
            );
            assert_eq!(rename(&ra.node), rb.node);
        }
        let (_, nodes) = dense.structure();
        for node in nodes {
            let SourceSpan { start, end } = node.span;
            let a = dense.anchor_for(&node.id, end - start).unwrap();
            let b = mapped.anchor_for(&rename(&node.id), end - start).unwrap();
            assert_eq!(
                Anchor {
                    node: rename(&a.node),
                    ..a
                },
                b
            );
        }
    }

    #[cfg(feature = "model-v2")]
    #[test]
    fn v2_parser_documents_use_the_dense_index() {
        let (id, revision) = (DocumentId("doc".into()), RevisionId("r1".into()));
        let document =
            crate::parse_markdown_v2(SOURCE, id, revision, ParseLimits::default()).unwrap();
        let snapshot =
            Snapshot::detached(Arc::from(SOURCE), super::super::SnapshotModel::V2(document));
        assert!(snapshot.dense_ids());
        assert!(matches!(snapshot.blocks().by_id, NodeIds::Dense(_)));
        assert_eq!(
            snapshot.anchor_at(0).unwrap(),
            self::snapshot(parsed()).anchor_at(0).unwrap()
        );
    }

    #[test]
    fn unknown_ids_are_rejected_in_both_layouts() {
        let (dense, mapped) = (snapshot(parsed()), snapshot(renamed()));
        let count = dense.structure().1.len();
        for id in [
            format!("n{count}"),
            "n01".into(),
            "x0".into(),
            "n".into(),
            "missing".into(),
        ] {
            assert_eq!(
                dense.anchor_for(&NodeId(id.clone()), 0),
                Err(AnchorError::UnknownNode),
                "{id}"
            );
        }
        for id in [format!("x{count}"), "n0".into(), "missing".into()] {
            assert_eq!(
                mapped.anchor_for(&NodeId(id.clone()), 0),
                Err(AnchorError::UnknownNode),
                "{id}"
            );
        }
    }
}
