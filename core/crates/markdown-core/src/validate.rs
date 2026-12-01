use crate::*;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::fmt;

/// Caller-adjustable safety ceilings, not performance or release budgets.
#[derive(Clone, Copy, Debug)]
pub struct ModelLimits {
    pub max_nodes: usize,
    pub max_depth: usize,
    pub max_wire_bytes: usize,
    pub max_source_bytes: usize,
}
impl Default for ModelLimits {
    fn default() -> Self {
        Self {
            max_nodes: 1_000_000,
            max_depth: 256,
            max_wire_bytes: 64 * 1024 * 1024,
            max_source_bytes: 64 * 1024 * 1024,
        }
    }
}

/// Error paths use structural indices, never document contents or private paths.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ModelError {
    pub code: &'static str,
    pub path: String,
}
impl fmt::Display for ModelError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{} at {}", self.code, self.path)
    }
}
impl std::error::Error for ModelError {}
fn err(code: &'static str, path: impl Into<String>) -> ModelError {
    ModelError {
        code,
        path: path.into(),
    }
}
fn require(ok: bool, code: &'static str, path: impl Into<String>) -> Result<(), ModelError> {
    require_lazy(ok, code, || path)
}
fn require_lazy<P: Into<String>>(
    ok: bool,
    code: &'static str,
    path: impl FnOnce() -> P,
) -> Result<(), ModelError> {
    if ok { Ok(()) } else { Err(err(code, path())) }
}
pub(crate) fn id_valid(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_.:-".contains(&b))
}
fn span_valid(span: SourceSpan, source: &str) -> bool {
    let (Ok(start), Ok(end)) = (usize::try_from(span.start), usize::try_from(span.end)) else {
        return false;
    };
    start <= end
        && end <= source.len()
        && source.is_char_boundary(start)
        && source.is_char_boundary(end)
}
fn contains(outer: SourceSpan, inner: SourceSpan) -> bool {
    outer.start <= inner.start && inner.end <= outer.end
}
fn text_present(value: &str) -> bool {
    !value.trim().is_empty()
}
// The front-matter producer's display guards: it never emits these characters,
// so imported metadata must not carry them either (CORE-002B, D-032). Keys take
// the full guard; titles and values allow joiners and flag tags (D-034).
fn display_safe(value: &str) -> bool {
    !value.chars().any(crate::metadata::hidden_character)
}
fn metadata_value_safe(value: &MetadataValue) -> bool {
    use crate::metadata::display_text;
    match value {
        MetadataValue::String { value } => display_text(value),
        MetadataValue::Strings { value } => value.iter().all(|item| display_text(item)),
        _ => true,
    }
}

/// How strictly to check [`SourceInfo`] against the provided source bytes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum FingerprintCheck {
    /// Recompute SHA-256 (untrusted `from_json` / `Document::new`).
    Full,
    /// Parser just set `SourceInfo::of`; only re-check length and digest shape.
    Trusted,
}

/// Immutable validated snapshot. Deserialize via `from_json`, not unchecked serde.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct Document {
    input: DocumentInput,
    /// Every node uses the dense parser ID `n{i}`; derived from `input`
    /// during validation, so it never affects equality or the wire form.
    #[serde(skip)]
    dense_ids: bool,
}
impl Document {
    pub fn new(
        input: DocumentInput,
        source: &str,
        limits: ModelLimits,
    ) -> Result<Self, ModelError> {
        let dense_ids = validate_parts(&input, source, limits, true, FingerprintCheck::Full)?;
        Ok(Self { input, dense_ids })
    }
    /// Parser-produced input: structure checks stay, but the source digest is
    /// not recomputed (the builder already hashed once).
    pub(crate) fn from_parser(
        input: DocumentInput,
        source: &str,
        limits: ModelLimits,
    ) -> Result<Self, ModelError> {
        let dense_ids = validate_parts(&input, source, limits, true, FingerprintCheck::Trusted)?;
        Ok(Self { input, dense_ids })
    }
    pub fn from_json(bytes: &[u8], source: &str, limits: ModelLimits) -> Result<Self, ModelError> {
        require(
            bytes.len() <= limits.max_wire_bytes,
            "wire_limit",
            "document",
        )?;
        let input = serde_json::from_slice(bytes).map_err(|_| err("invalid_json", "document"))?;
        Self::new(input, source, limits)
    }
    pub fn to_json(&self) -> Result<Vec<u8>, ModelError> {
        serde_json::to_vec(&self.input).map_err(|_| err("serialization", "document"))
    }
    pub fn input(&self) -> &DocumentInput {
        &self.input
    }
    pub fn into_input(self) -> DocumentInput {
        self.input
    }
    /// True when node IDs resolve arithmetically (see [`dense_id_index`]).
    pub(crate) fn dense_ids(&self) -> bool {
        self.dense_ids
    }
}

/// Parse a dense parser id (`n12`, `l3`, `r0`) into its index, rejecting
/// leading zeros so `n01` cannot collide with `n1`.
pub fn dense_id_index(id: &str, prefix: u8) -> Option<usize> {
    let bytes = id.as_bytes();
    if bytes.len() < 2 || bytes[0] != prefix {
        return None;
    }
    let digits = &bytes[1..];
    if digits[0] == b'0' {
        return if digits.len() == 1 { Some(0) } else { None };
    }
    let mut value = 0usize;
    for &digit in digits {
        if !digit.is_ascii_digit() {
            return None;
        }
        value = value
            .checked_mul(10)?
            .checked_add(usize::from(digit - b'0'))?;
    }
    Some(value)
}

fn digest_shape(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}

#[cfg(feature = "model-v2")]
pub(crate) fn validate_structure(
    d: &DocumentInput,
    source: &str,
    limits: ModelLimits,
) -> Result<bool, ModelError> {
    validate_parts(d, source, limits, false, FingerprintCheck::Full)
}
#[cfg(feature = "model-v2")]
pub(crate) fn validate_structure_trusted(
    d: &DocumentInput,
    source: &str,
    limits: ModelLimits,
) -> Result<bool, ModelError> {
    validate_parts(d, source, limits, false, FingerprintCheck::Trusted)
}
fn validate_parts(
    d: &DocumentInput,
    source: &str,
    limits: ModelLimits,
    intents: bool,
    fingerprint: FingerprintCheck,
) -> Result<bool, ModelError> {
    require(
        d.model_version == MODEL_VERSION,
        "model_version",
        "model_version",
    )?;
    require(id_valid(&d.document_id.0), "invalid_id", "document_id")?;
    require(id_valid(&d.revision_id.0), "invalid_id", "revision_id")?;
    require(
        source.len() <= limits.max_source_bytes,
        "source_limit",
        "source",
    )?;
    match fingerprint {
        FingerprintCheck::Full => require(
            d.source == SourceInfo::of(source),
            "source_mismatch",
            "source",
        )?,
        FingerprintCheck::Trusted => {
            require(
                d.source.bytes == source.len() as u64 && digest_shape(&d.source.sha256),
                "source_mismatch",
                "source",
            )?;
        }
    }
    require(d.nodes.len() <= limits.max_nodes, "node_limit", "nodes")?;
    // Parser IDs are dense `n{i}`. Skip SipHash indexing when every node uses
    // that layout; untrusted documents with custom IDs keep the HashMap path.
    let dense = d
        .nodes
        .iter()
        .enumerate()
        .all(|(i, node)| dense_id_index(&node.id.0, b'n') == Some(i));
    let index = if dense {
        None
    } else {
        let mut index = HashMap::with_capacity(d.nodes.len());
        for (i, node) in d.nodes.iter().enumerate() {
            require_lazy(id_valid(&node.id.0), "invalid_id", || {
                format!("nodes[{i}].id")
            })?;
            require_lazy(
                index.insert(node.id.0.as_str(), i).is_none(),
                "duplicate_id",
                || format!("nodes[{i}].id"),
            )?;
        }
        Some(index)
    };
    let resolve = |id: &NodeId| -> Result<usize, ModelError> {
        if dense {
            dense_id_index(&id.0, b'n')
                .filter(|&i| i < d.nodes.len())
                .ok_or_else(|| err("unknown_node", "tree"))
        } else {
            index
                .as_ref()
                .expect("hash index")
                .get(id.0.as_str())
                .copied()
                .ok_or_else(|| err("unknown_node", "tree"))
        }
    };
    let mut caps = BTreeSet::new();
    let mut anchors = BTreeSet::new();
    let mut footnotes = BTreeSet::new();
    for (i, node) in d.nodes.iter().enumerate() {
        let path = || format!("nodes[{i}]");
        if dense {
            require_lazy(id_valid(&node.id.0), "invalid_id", || {
                format!("nodes[{i}].id")
            })?;
        }
        require_lazy(span_valid(node.span, source), "invalid_span", || {
            format!("nodes[{i}].span")
        })?;
        match &node.content {
            NodeKind::Heading { level, anchor, .. } => {
                require_lazy((1..=6).contains(level), "heading_level", path)?;
                require_lazy(
                    !anchor.is_empty() && !anchor.chars().any(char::is_whitespace),
                    "heading_anchor",
                    path,
                )?;
                require_lazy(anchors.insert(anchor), "duplicate_anchor", path)?;
            }
            NodeKind::List {
                ordered,
                start,
                items,
                ..
            } => {
                require_lazy(
                    *ordered == start.is_some() && !items.is_empty(),
                    "list_shape",
                    path,
                )?;
            }
            NodeKind::ListItem {
                checked: Some(_), ..
            } => {
                caps.insert(Capability::TaskLists);
            }
            NodeKind::Table { alignments, rows } => {
                require_lazy(
                    !alignments.is_empty() && !rows.is_empty(),
                    "table_shape",
                    path,
                )?;
                caps.insert(Capability::Tables);
            }
            NodeKind::FootnoteDefinition { label, .. } => {
                require_lazy(
                    text_present(label) && footnotes.insert(label),
                    "footnote_label",
                    path,
                )?;
                caps.insert(Capability::Footnotes);
            }
            NodeKind::FootnoteReference { .. } => {
                caps.insert(Capability::Footnotes);
            }
            NodeKind::Strikethrough { .. } => {
                caps.insert(Capability::Strikethrough);
            }
            NodeKind::Alert { .. } => {
                caps.insert(Capability::Alerts);
            }
            NodeKind::UnsupportedBlock { feature, .. }
            | NodeKind::UnsupportedInline { feature, .. } => {
                require_lazy(text_present(feature), "unsupported_feature", path)?;
            }
            _ => {}
        }
    }
    let mut parents = vec![0usize; d.nodes.len()];
    let ordered = |ids: &[NodeId]| -> Result<(), ModelError> {
        let mut end = 0;
        for id in ids {
            let node = &d.nodes[resolve(id)?];
            require(node.span.start >= end, "sibling_order", "tree")?;
            end = node.span.end;
        }
        Ok(())
    };
    ordered(&d.roots)?;
    for root in &d.roots {
        let i = resolve(root)?;
        parents[i] += 1;
        require(d.nodes[i].content.is_block(), "root_kind", "roots")?;
    }
    for (i, node) in d.nodes.iter().enumerate() {
        let ids = node.content.children();
        ordered(ids)?;
        for (position, id) in ids.iter().enumerate() {
            let child_index = resolve(id)?;
            parents[child_index] += 1;
            let child = &d.nodes[child_index];
            require_lazy(contains(node.span, child.span), "child_span", || {
                format!("nodes[{i}]")
            })?;
            let category = match &node.content {
                NodeKind::List { .. } => matches!(child.content, NodeKind::ListItem { .. }),
                NodeKind::Table { alignments, .. } => {
                    matches!(&child.content, NodeKind::TableRow { header, cells }
                        if *header == (position == 0) && cells.len() == alignments.len())
                }
                NodeKind::TableRow { .. } => matches!(child.content, NodeKind::TableCell { .. }),
                NodeKind::BlockQuote { .. }
                | NodeKind::ListItem { .. }
                | NodeKind::FootnoteDefinition { .. }
                | NodeKind::Alert { .. } => child.content.is_block(),
                _ => child.content.is_inline(),
            };
            require_lazy(category, "child_kind", || format!("nodes[{i}]"))?;
        }
        if let NodeKind::FootnoteReference { label } = &node.content {
            require_lazy(footnotes.contains(label), "unknown_footnote", || {
                format!("nodes[{i}]")
            })?;
        }
    }
    require(parents.iter().all(|n| *n == 1), "parent_count", "tree")?;
    let mut stack: Vec<_> = d.roots.iter().rev().map(|id| (id, 1usize, false)).collect();
    let mut visited = vec![false; d.nodes.len()];
    let mut visits = 0usize;
    let mut headings = Vec::new();
    while let Some((id, depth, inside_link)) = stack.pop() {
        let i = resolve(id)?;
        require(depth <= limits.max_depth, "depth_limit", "tree")?;
        require(!std::mem::replace(&mut visited[i], true), "cycle", "tree")?;
        visits += 1;
        let node = &d.nodes[i];
        let link = matches!(node.content, NodeKind::Link { .. });
        require_lazy(!(inside_link && link), "nested_link", || {
            format!("nodes[{i}]")
        })?;
        if matches!(node.content, NodeKind::Heading { .. }) {
            headings.push(i);
        }
        stack.extend(
            node.content
                .children()
                .iter()
                .rev()
                .map(|child| (child, depth + 1, inside_link || link)),
        );
    }
    require(visits == d.nodes.len(), "unreachable_node", "tree")?;
    require(
        headings.len() == d.outline.len(),
        "outline_coverage",
        "outline",
    )?;
    for (heading, entry) in headings.into_iter().zip(&d.outline) {
        let node = &d.nodes[heading];
        if let NodeKind::Heading { level, anchor, .. } = &node.content {
            require(
                entry.node == node.id && entry.level == *level && entry.anchor == *anchor,
                "outline_mismatch",
                "outline",
            )?;
        }
    }
    if let Some(span) = d.metadata.front_matter_span {
        require(
            span_valid(span, source) && span.start == 0,
            "front_matter_span",
            "metadata",
        )?;
        require(
            d.roots.first().is_none_or(|id| {
                resolve(id)
                    .map(|i| d.nodes[i].span.start >= span.end)
                    .unwrap_or(false)
            }),
            "front_matter_overlap",
            "metadata",
        )?;
        caps.insert(Capability::FrontMatter);
    } else {
        require(
            d.metadata.properties.is_empty(),
            "metadata_without_front_matter",
            "metadata",
        )?;
    }
    require(
        d.metadata
            .properties
            .keys()
            .all(|k| text_present(k) && display_safe(k)),
        "metadata_key",
        "metadata",
    )?;
    require(
        d.metadata
            .title
            .as_deref()
            .is_none_or(crate::metadata::display_text)
            && d.metadata.properties.values().all(metadata_value_safe),
        "metadata_text",
        "metadata",
    )?;
    require(d.capabilities == caps, "capabilities", "capabilities")?;
    if intents {
        validate_intents(d, source)?;
    }
    for (i, diagnostic) in d.diagnostics.iter().enumerate() {
        require_lazy(
            text_present(&diagnostic.code) && text_present(&diagnostic.message),
            "diagnostic_text",
            || format!("diagnostics[{i}]"),
        )?;
        require_lazy(
            diagnostic.span.is_none_or(|s| span_valid(s, source)),
            "invalid_span",
            || format!("diagnostics[{i}].span"),
        )?;
        require_lazy(
            diagnostic
                .node
                .as_ref()
                .is_none_or(|id| resolve(id).is_ok()),
            "unknown_node",
            || format!("diagnostics[{i}].node"),
        )?;
    }
    Ok(dense)
}

fn validate_intents(d: &DocumentInput, source: &str) -> Result<(), ModelError> {
    let mut links = BTreeMap::new();
    for (i, link) in d.links.iter().enumerate() {
        let path = || format!("links[{i}]");
        require_lazy(
            id_valid(&link.id.0) && links.insert(&link.id, i).is_none(),
            "intent_id",
            path,
        )?;
        require_lazy(span_valid(link.span, source), "invalid_span", path)?;
        // Re-run the parser's own policy, as v2 does: a decoded document may
        // narrow an intent to Denied but never claim one the parser withheld.
        let allowed = match &link.disposition {
            LinkDisposition::Denied { reason } => text_present(reason),
            disposition => *disposition == crate::parse::classify_link(&link.destination),
        };
        require_lazy(allowed, "link_policy", path)?;
    }
    let mut resources = BTreeMap::new();
    for (i, resource) in d.resources.iter().enumerate() {
        let path = || format!("resources[{i}]");
        require_lazy(
            id_valid(&resource.id.0) && resources.insert(&resource.id, i).is_none(),
            "intent_id",
            path,
        )?;
        require_lazy(span_valid(resource.span, source), "invalid_span", path)?;
        let allowed = match &resource.access {
            ResourceAccess::RequiresCapability {} => crate::parse::local(&resource.destination),
            ResourceAccess::Denied { reason } => text_present(reason),
        };
        require_lazy(allowed, "resource_policy", path)?;
    }
    let mut link_uses = vec![0; d.links.len()];
    let mut resource_uses = vec![0; d.resources.len()];
    for (i, node) in d.nodes.iter().enumerate() {
        match &node.content {
            NodeKind::Link { target, .. } => {
                let pos = *links
                    .get(target)
                    .ok_or_else(|| err("unknown_link", format!("nodes[{i}]")))?;
                link_uses[pos] += 1;
                require_lazy(
                    contains(node.span, d.links[pos].span),
                    "intent_span",
                    || format!("nodes[{i}]"),
                )?;
            }
            NodeKind::Image { resource, .. } => {
                let pos = *resources
                    .get(resource)
                    .ok_or_else(|| err("unknown_resource", format!("nodes[{i}]")))?;
                resource_uses[pos] += 1;
                require_lazy(
                    contains(node.span, d.resources[pos].span),
                    "intent_span",
                    || format!("nodes[{i}]"),
                )?;
            }
            _ => {}
        }
    }
    require(
        link_uses.iter().all(|n| *n == 1) && resource_uses.iter().all(|n| *n == 1),
        "intent_uses",
        "intents",
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn validation_paths_are_only_built_for_errors() {
        let mut calls = 0;
        require_lazy(true, "example", || {
            calls += 1;
            "unused"
        })
        .unwrap();
        assert_eq!(calls, 0);
        let error = require_lazy(false, "example", || {
            calls += 1;
            "nodes[7]"
        })
        .unwrap_err();
        assert_eq!(calls, 1);
        assert_eq!(error, err("example", "nodes[7]"));
    }

    #[test]
    fn dense_ids_reject_leading_zeros_and_bad_prefixes() {
        assert_eq!(dense_id_index("n0", b'n'), Some(0));
        assert_eq!(dense_id_index("n12", b'n'), Some(12));
        assert_eq!(dense_id_index("l3", b'l'), Some(3));
        assert_eq!(dense_id_index("r0", b'r'), Some(0));
        assert_eq!(dense_id_index("n01", b'n'), None);
        assert_eq!(dense_id_index("n", b'n'), None);
        assert_eq!(dense_id_index("x1", b'n'), None);
        assert_eq!(dense_id_index("n1a", b'n'), None);
    }

    #[test]
    fn digest_shape_requires_lowercase_hex() {
        assert!(digest_shape(&"a".repeat(64)));
        assert!(!digest_shape(&"A".repeat(64)));
        assert!(!digest_shape(&"a".repeat(63)));
        assert!(!digest_shape(&format!("{}g", "a".repeat(63))));
    }

    fn dense_paragraph(source: &str) -> DocumentInput {
        DocumentInput {
            model_version: MODEL_VERSION,
            document_id: DocumentId("doc".into()),
            revision_id: RevisionId("rev".into()),
            source: SourceInfo::of(source),
            capabilities: BTreeSet::new(),
            roots: vec![NodeId("n0".into())],
            nodes: vec![
                Node {
                    id: NodeId("n0".into()),
                    span: SourceSpan {
                        start: 0,
                        end: source.len() as u64,
                    },
                    content: NodeKind::Paragraph {
                        children: vec![NodeId("n1".into())],
                    },
                },
                Node {
                    id: NodeId("n1".into()),
                    span: SourceSpan {
                        start: 0,
                        end: source.len() as u64,
                    },
                    content: NodeKind::Text {
                        text: source.to_string(),
                    },
                },
            ],
            outline: Vec::new(),
            metadata: Metadata::default(),
            links: Vec::new(),
            resources: Vec::new(),
            diagnostics: Vec::new(),
        }
    }

    #[test]
    fn dense_path_rejects_out_of_range_child_ids() {
        let source = "hi";
        let mut input = dense_paragraph(source);
        if let NodeKind::Paragraph { children } = &mut input.nodes[0].content {
            children[0] = NodeId("n9".into());
        }
        assert_eq!(
            Document::new(input, source, ModelLimits::default())
                .unwrap_err()
                .code,
            "unknown_node"
        );
    }

    #[test]
    fn mixed_ids_use_hash_map_and_catch_duplicates() {
        let source = "hi";
        let mut input = dense_paragraph(source);
        input.nodes[1].id = NodeId("text".into());
        if let NodeKind::Paragraph { children } = &mut input.nodes[0].content {
            children[0] = NodeId("text".into());
        }
        input.nodes.push(Node {
            id: NodeId("text".into()),
            span: SourceSpan { start: 0, end: 2 },
            content: NodeKind::SoftBreak {},
        });
        assert_eq!(
            Document::new(input, source, ModelLimits::default())
                .unwrap_err()
                .code,
            "duplicate_id"
        );
    }

    #[test]
    fn from_parser_rejects_mismatched_source_length() {
        let source = "hello";
        let mut input = dense_paragraph(source);
        input.source.bytes = 1;
        assert_eq!(
            Document::from_parser(input, source, ModelLimits::default())
                .unwrap_err()
                .code,
            "source_mismatch"
        );
    }
}
