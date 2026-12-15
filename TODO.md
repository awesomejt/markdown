# Project Roadmap

`project.yaml` is authoritative for live status, dependencies, blockers,
leases, and passes. This document defines task scope and acceptance criteria.

## Implementation delivery policy (after GATE-001)

CORE/WIN/MAC/LNX/IOS entries below are aggregate milestones. Execute the small,
platform-focused delivery phases in [the catalog](docs/Implementation-Plan.md),
batching ready work on the current OS. Each delivery phase uses one feature
branch and PR into `develop`. Opening the PR when ready starts the Grok review;
address the feedback, and merge into `develop` once a review has no serious
finding (D-029). Unreviewed housekeeping uses `patch/` branches (D-033). The owner reviews and merges milestones from
`review/<milestone>` into `main` (D-030). Follow
[Delivery-Workflow.md](docs/Delivery-Workflow.md) for branch, review and handoff
rules. GATE-001 is approved (D-018). CORE-001A through CORE-003A, CORE-003B1
through CORE-003B4 (with B2F), CORE-004A, CORE-005A/A2, CORE-005B/B2 and
CORE-006A are merged, and the CORE-003B aggregate is closed. The owner's
[holistic CORE review](docs/reviews/2026-10-28-core-holistic-review.md)
(PR #16, merged) accepted D-025 (native hosts use model v2). Reconciled with the
[Grok](docs/reviews/2026-10-28-grok-shared-core-review.md) and
[Codex](docs/reviews/2026-10-28-codex-shared-core-review.md) reviews, its
follow-ups form the [CORE-FIX phase](#core-fix-phase-shared-core-review-follow-ups)
(D-026), which completes before any platform phase starts. Work runs as one
linear shared track, then one independent chain per host (D-027; see the
[dependency summary](#dependency-summary)). ADV-005 carries deferred engine
work after DESK-002.

## Current phase: desktop apps

The shared `portable-core` phase is complete through CORE-006 (PR #38).
`desktop-apps` is active and each platform chain begins at its 001A task.
MAC-001A closed in PR #39 with the [AppKit shell](apps/macos/README.md),
native build/check instructions and required macOS 27 debug/release CI.
MAC-001B closed in PR #40 with the [model-v2 core package/adapter](docs/macOS-Core-Integration.md),
release consumer tests and measured session/source bounds. MAC-001C closed in
PR #41 with [file open, typed access errors and generation-safe loading](apps/macos/README.md#opening-documents-mac-001c).
MAC-001D closed in PR #42 with [TextKit 2 rendering, outline and navigation](apps/macos/README.md#reading-documents-mac-001d).
MAC-001E closed in PR #43 with [tables, task lists and the image resource policy](apps/macos/README.md#tables-task-lists-and-images-mac-001e).
MAC-001F closed in PR #44 with [find, text size and appearance](apps/macos/README.md#find-text-size-and-appearance-mac-001f).
MAC-001G closed in PR #45 with [large documents, copy, VoiceOver rotors and budgets](apps/macos/README.md#large-documents-and-accessibility-mac-001g);
its fix bounds repeated-load memory, and its open budgets are [listed below](#open-native-budgets).
MAC-001H closed in PR #46 with [external refresh, anchored reading positions and restoration](apps/macos/README.md#external-refresh-and-restoration-mac-001h).
MAC-001I closed in PR #47 with [the development artifact, license inventory and relocated launch](apps/macos/README.md#development-artifact-and-licenses-mac-001i)
and [skeleton acceptance](docs/macOS-Skeleton-Acceptance.md). The MAC-001 aggregate closed in PR #48
([aggregate evidence](docs/macOS-Skeleton-Acceptance.md#mac-001-aggregate)); the macOS skeleton
milestone review (D-030) is next on this Mac.
LNX-001A closed in PR #49 with the [GTK 4 shell](apps/linux/README.md), a
separate Linux Cargo workspace under the dependency policy and required
`linux-native` debug/release CI. LNX-001B closed in PR #50 with the
[model-v2 core library package and Rust adapter](docs/Linux-Core-Integration.md),
debug/release consumer tests, a 5 MiB host source limit and measured
encode/copy/RSS costs. LNX-001C closed in PR #51 with native file opening,
association delivery and generation-safe loading. LNX-001D closed in PR #52
with native fragments, outline and basic selection; LNX-001D1 closed under D-035 (AT-SPI semantics verified, off-screen Orca continuous reading deferred to ADV-001); LNX-001E closed in PR #64 (tables, task list markers, and folder-contained image resource policy); LNX-001F closed in PR #65 (document find, theme, and text controls); LNX-001G closed in PR #66 with large-document layout, global selection, dual-format clipboard copy, interaction/repeated measurement harness, and AT-SPI accessibility verification; LNX-001H closed in PR #67 with external refresh, anchors, reading position restoration, and relaunch checks; LNX-001I closed in PR #68 with the unsigned x86-64 `.tar.gz` development artifact, 74-package license inventory, relocated verification, and [Linux skeleton acceptance](docs/Linux-Skeleton-Acceptance.md). The `LNX-001` aggregate closed in PR #69 ([aggregate evidence](docs/Linux-Skeleton-Acceptance.md#lnx-001-aggregate)). All three desktop walking skeletons (`MAC-001`, `WIN-001`, `LNX-001`) are complete, and `DESK-001` ([cross-desktop skeleton gate](docs/Desktop-Skeleton-Gate.md)) reconciles semantics, performance, deviations, and MVP task materialization; the D-030 milestone review (`review/<milestone>` into `main`), `HARD-001`, and `002A` MVP tasks follow.
WIN-001A closed in PR #53 with the [WinUI 3 C# Native AOT shell](apps/windows/README.md)
and required `windows-native` CI. WIN-001B closed in PR #54 with the
[model-v2 core DLL package and C# Native AOT adapter](docs/Windows-Core-Integration.md),
required MSVC C smoke, 5 MiB host source bound and measured encode/copy/working-set
costs. WIN-001C closed in PR #55 with native file opening, association delivery and
generation-safe background loading. WIN-001D closed in PR #56 with native virtualized
presentation and outline navigation. WIN-001E closed in PR #57 with tables, task lists,
and folder-contained image resource policy. WIN-001F closed in PR #58 with native document find, theme switching, and text scaling; WIN-001G closed in PR #59 with large-document selection, native clipboard, UIA accessibility fixes, and performance budgets; WIN-001H closed in PR #60 with external file watching, change detection, anchors, reading position restoration, and relaunch checks; WIN-001I closed in PR #61 with [the development artifact, license inventory and relocated launch](apps/windows/README.md#development-artifact-and-licenses-win-001i) and [skeleton acceptance](docs/Windows-Skeleton-Acceptance.md). The WIN-001 aggregate closed in PR #62 ([aggregate evidence](docs/Windows-Skeleton-Acceptance.md#win-001-aggregate)); the Windows skeleton milestone review (D-030) is next on this Windows machine.
The shared-core milestone boundary is reached:
Claude prepares the combined packet for the owner under D-030; only the owner
merges that milestone into `main`.
CORE-001A infrastructure, CORE-002A semantic v1 and CORE-003A basic parsing are
merged. CORE-003B1 adds [bounded typed front matter](docs/Front-Matter.md).
CORE-003B2 adds [opt-in v2 provenance/URI targets](specs/semantic-model/v2/README.md)
while preserving default v1 (owner-selected D-020).
Native app shells remain separate; no working reader UI is delivered by the
core alone.

## Immediate session handoff

- **WIN-002E-FIX - Recover WIN-002E CI and merge.** Recovered PR #93's
  premature closeout with bounded smoke synchronization, position settling,
  validated native shutdown and timeout diagnostics. Acceptance: native suites,
  100 Debug + 20 Release serial smokes and hosted CI pass before actual D-029
  merge; original completed pass history is preserved. Hosted attempt 1 still
  timed out at restoration; attempt 2 and all local checks passed. Carry this
  intermittent hosted smoke risk into WIN-002F validation.

- The current task, branch and exact next step are in [HANDOFF.md](HANDOFF.md).
- The current posture, host notes and risks are in [MEMORY.md](MEMORY.md).
- The merge-by-merge history of the completed shared phases, the CORE-003B2F
  scope and the GATE-001 preparation steps are in
  [the memory archive](agents/Memory-Archive.md#todomd-session-handoff-history).

The shared-core reviews (PR #16) are merged, and so is the
[CORE-FIX phase](#core-fix-phase-shared-core-review-follow-ups): DOC-001,
CORE-002B, TOOL-002 and CORE-003C in PRs #17 to #21, the D-029 and D-030
workflow changes in PR #22 and on `main`, TOOL-003 in PR #23, CORE-003D in
PR #24, CORE-005C in PR #25, CORE-005D in PR #26 and CORE-003E in PR #27
(D-032). The owner merged the first milestone review (PR #28) into `main`,
tagged `m-core-fix`. Its first [follow-up](#core-fix-milestone-follow-ups),
CORE-003F, merged in PR #32 (D-034); CORE-001 closed in PR #33 with both
TOOL-003 findings fixed and hosted three-OS CI green. CORE-002 closed in PR #34
with [model acceptance](docs/Core-Model-Acceptance.md). CORE-003 closed in PR #35
with [parsing/safety acceptance](docs/Core-Parser-Acceptance.md). CORE-004 closed
in PR #36 with [session acceptance](docs/Core-Session-Acceptance.md). CORE-005
closed in PR #37 with [search/read acceptance](docs/Core-Search-Acceptance.md)
and explicit reference-syntax boundaries. CORE-006 closed in PR #38 with
[facade acceptance](docs/Core-Facade-Acceptance.md), the ABI v1 default-change
history and fresh three-OS all-feature release CI. The desktop chains are
eligible; MAC-001A to MAC-001I closed in PRs #39 to #47 and the MAC-001 aggregate in PR #48. The macOS
skeleton milestone review is next on this Mac. LNX-001A through LNX-001D closed in PRs #49 through #52, LNX-001D1 closed under D-035 in PR #63, LNX-001E closed in PR #64, LNX-001F closed in PR #65, LNX-001G closed in PR #66, LNX-001H closed in PR #67, and LNX-001I closed in PR #68 (`LNX-001` aggregate next on Linux); WIN-001A through WIN-001I closed in PRs #53 to #61 and the WIN-001 aggregate in PR #62. The Windows skeleton milestone review is next on this Windows machine. Inspect
state and `HANDOFF.md` before any pass. Scoped commits, pushes, PR updates and
review requests are authorized; a Grok review with no serious finding approves
a merge into `develop` (D-029); only the owner merges into `main` (D-030);
concurrency remains one.

### Requirements and feasibility

- **TOOL-001 — Restore portable project-state coordination.** Detect the
  Python runtime host, preserve the existing state contract, and provide a
  guarded portable backend patch. Acceptance: Windows native locking/atomic
  writes, POSIX compatibility, disposable-state concurrency/conflict/idempotency
  and failure checks, real-project inspection and supported pass closeout.
  Platform evidence and unrun host checks are recorded in `AGENT_WORKFLOW.md`.

- **DEC-001 — Accept native monorepo strategy.** Record owner approval of D-004
  and align durable project documentation. Completed 2026-10-24.
- **REQ-001 — Rebaseline requirements and repository strategy.** Extract the
  web project's functionality into phased native requirements; make Windows,
  macOS, and Linux first-class; document iOS constraints; recommend repository
  boundaries. Acceptance: requirements, platform, architecture, repository,
  implementation, memory, decisions, and task state agree.
- **FEAS-001 — Freeze semantic and performance corpora.** Copy representative,
  licensed inputs and semantic expectations from `markdown-viewer` at a pinned
  commit. Add large/hostile performance fixtures and a provenance manifest.
  Completed 2026-10-24: eight semantic cases, four deterministic performance
  profiles, three schemas, copied Apache-2.0 license, and offline validation.
- **FEAS-002 — Compare core/parser candidates.** Measure Rust/Comrak,
  cmark-gfm/C or C++, and justified platform alternatives. Compare semantics,
  source spans, extension cost, safety, performance, memory, package impact,
  and maintainability. Completed 2026-10-24: pulldown-cmark is the lead Rust
  candidate for the next core/integration spikes; Comrak remains the semantic
  fallback/oracle and cmark-gfm the GFM conformance oracle.
  Supplemental macOS measurements, including Swift Markdown, are recorded in
  `docs/Parser-Evaluation-macOS.md`. They retain the lead recommendation and
  require investigation of repeated-parser RSS before production acceptance.
- **FEAS-003 — Prove Windows native rendering.** Evaluated 2026-10-25 on
  Windows 11/Ryzen 9 5950X: WinUI 3 shell viable; rich edit is a bounded-document
  candidate and block virtualization needs global selection/accessibility.
  See `docs/Windows-Rendering-Evaluation.md` for failures and remaining checks.
- **FEAS-004 — Prove macOS native rendering.** Prototype the same corpus using
  AppKit/SwiftUI candidates; measure equivalent native behaviors. Evaluated
  2026-10-24 on Apple M5 Max/macOS 27.0.1: TextKit 2 is the lead document-surface
  candidate; TextKit 1 far navigation stalls and reusable rows lose continuous
  selection. See `docs/macOS-Rendering-Evaluation.md` for measured limits and
  deferred production checks. All three desktop renderer evaluations are now recorded.
- **FEAS-005 — Prove Linux native rendering.** Prototype the same corpus using
  GTK/native Linux candidates; measure equivalent native behaviors across the
  selected desktop environments. Completed 2026-10-24 on KDE Wayland with an
  XWayland smoke: GTK 4/gtk-rs is viable, but a monolithic `GtkTextView` is not
  the production large-document strategy; LNX-001 must prove virtualized
  blocks without losing selection or accessibility.
- **FEAS-006 — Prove shared-core integration.** Starts only after FEAS-003 and
  FEAS-004. Package and consume a minimal
  candidate core on Windows, macOS, and Linux. Measure call/copy overhead,
  lifecycle, errors, cancellation, debugging, and release packaging.
  Windows checkpoint evaluated 2026-10-25: Rust C ABI, C#/C++ ownership,
  errors/cancellation, WinUI integration and local package passed; continuous
  controls retain layout failures. macOS checkpoint evaluated 2026-10-25:
  Swift/AppKit ownership, cancellation, concurrency, live source debugging and
  relocated normal-library bundles passed. Repeated native RSS grows in empty
  malloc regions despite zero handles; no production mitigation is accepted.
  Linux checkpoint evaluated 2026-10-25: a separate gtk-rs host consumed the C
  facade with negotiated layouts, copied ownership, lifecycle/error/panic/
  cancellation coverage, GTK timing, Rust source debugging and a stripped,
  path-scanned relocated normal-library package. The monolithic long-line case
  retained an 11.4-second layout delay; no production ABI/model or renderer is
  accepted. See the three `docs/Shared-Core-*-Evaluation.md` reports.
- **FEAS-007 — Complete the platform capability matrix.** Starts only after
  FEAS-003 and FEAS-004. Test advanced
  rendering, file watching, network folders, background work, print/export,
  and later iOS/iPadOS constraints. Mark supported, deferred, alternative, or
  unavailable per platform. Evaluated 2026-10-25: 30 atomic capabilities in
  `docs/Platform-Capability-Evaluation.md`, each with evidence, fallback and a
  named next check, mechanically validated by `tools/validate_capabilities.py`.
  iOS/iPadOS cells remain authoritative or unverified until IOS-001.
- **REV-001 — Review feasibility studies.** Owner-requested quality review of
  FEAS-001–007 before GATE-001. Acceptance: reports checked against raw data,
  host-reproducible results rerun, factual errors corrected and findings in
  `docs/Feasibility-Review.md`. Completed 2026-10-25; it blocks GATE-001 in state.
- **FEAS-010 — Prove core syntax extensions on pulldown-cmark.** Owner-added at
  GATE-001. Prove front matter, math, GitHub alerts, voice-over syntax, diagram
  fences and other custom syntax with exact spans, and compare with Comrak.
  Acceptance: each extension passes its semantic expectation with span checks,
  costs are measured on the performance corpus, and a recommendation keeps or
  replaces pulldown-cmark. Evaluated 2026-10-25: keep pulldown-cmark; see
  `docs/Core-Extension-Evaluation.md`.
- **FEAS-008 — Prove virtualized native renderer and Windows host language.**
  Owner-added at GATE-001; runs on Linux and Windows. Acceptance: whole-document
  selection and Ctrl+A copy of 5 MiB; Orca and Narrator reading order
  (owner-confirmed plus AT-SPI/UIA inspection); find and heading jump to
  off-screen blocks; local images and links under resource policy; D-012
  launch-to-presented-content timings. On Windows, the same view in C# (JIT
  and Native AOT) and C++/WinRT; on both, a WebView document baseline comparing
  performance with implementation cost. Linux part evaluated 2026-10-25:
  recommend native `GtkListView`; see
  `docs/Virtualized-Renderer-Linux-Evaluation.md`. Windows part evaluated
  2026-10-26: recommend a native WinUI `ListView` in C# Native AOT, with
  C++/WinRT as the fallback; see
  `docs/Virtualized-Renderer-Windows-Evaluation.md`.
- **FEAS-009 — Compare diagram and math engines.** Owner-added at GATE-001.
  For Mermaid, D2 and KaTeX-syntax math, compare an offscreen web engine,
  existing engines (D2 in Go) and custom Rust implementations or ports.
  Acceptance: latency, memory, fidelity, sanitization, package size, iOS fit,
  port effort and licensing per engine, with a recommendation. Mac checkpoint
  2026-10-26: compiler-only KaTeX/JSC, Mermaid/WKWebView and D2/Go screen;
  see `docs/Diagram-Math-Engine-Evaluation.md`. Owner requests best-effort,
  timeboxed work. Closed by owner-approved scope disposition D-014: Windows/
  Linux checks and deeper fidelity, native presenter/sanitizer, Rust-candidate
  and iOS engine/runtime work move to ADV-005 after DESK-002. These original
  criteria remain unrun; closure is a deferral, not a full technical pass.
- **GATE-001 — Accept implementation baseline.** Completed by owner approval
  D-018 on 2026-10-26. Choices/conditions D-008–D-017 and the 36-task/92-edge
  initial graph are recorded in `docs/Implementation-Baseline.md` and live state.
  The rehearsal, native evidence, approved deferral and phase transition are
  recorded. CORE-001A starts implementation; no spike model becomes production
  merely through gate acceptance.

### Portable contract and core

The CORE aggregates close in order (CORE-001 to CORE-006) at the end of the
shared track, after CORE-FIX, on shared acceptance only. Native evidence
belongs to each platform's 001A and 001B (D-027).

- **CORE-001 — Scaffold monorepo workspaces and CI.** The accepted core
  workspace, platform-isolated CI definitions, lint/test commands, dependency
  inventory and license checks, passing in hosted CI on all three OSes. Each
  native shell's CI job is that platform's 001A. Includes the two TOOL-003
  deferred findings: first-push whitespace checks must handle forced Git color
  and non-UTF-8 problem content, with regression tests that still reject new
  whitespace violations.
- **CORE-002 — Define semantic document model v1.** Version blocks, inlines,
  spans, stable identity, diagnostics, outline, properties, link/resource
  intents, capabilities, and unsupported-feature nodes with goldens.
- **CORE-003 — Implement parsing and safety policy.** Produce bounded semantic
  snapshots against the conformance corpus.
- **CORE-004 — Implement document session semantics.** Define generations,
  cancellation, immutable revisions, external changes, and scroll anchors
  without platform filesystem assumptions.
- **CORE-005 — Implement search and read metadata.** Add source-accurate find,
  workspace search primitives, word count, section timing, and budgets.
- **CORE-006 — Stabilize desktop facade and packages.** Publish coarse values,
  typed errors, cancellation/lifetime handles and model negotiation through the
  C ABI. Release-mode Rust/FFI tests pass in hosted CI on all three OSes. Each
  native package consumer is that platform's 001B. Closing CORE-006 completes
  `portable-core`.

### CORE-FIX phase: shared-core review follow-ups

Three reviews of the shared core at the same implementation baseline (`39d1a56`):
[Claude holistic](docs/reviews/2026-10-28-core-holistic-review.md) (F1–F7),
[Codex](docs/reviews/2026-10-28-codex-shared-core-review.md) (C1–C7) and
[Grok](docs/reviews/2026-10-28-grok-shared-core-review.md) (G1–G6). None
found a correctness, memory-safety or file-access defect. The owner
dispositioned them on 2026-10-28 (D-026). CORE-FIX starts the shared track
and runs before any platform phase, including the 001A shells. State chains
the seven tasks in the order below, so only the next one is eligible. Each task
is one feature branch and PR under
[Delivery-Workflow.md](docs/Delivery-Workflow.md).

1. **DOC-001 — Agent-facing docs cleanup (F5, G5, C6).** Docs only. It goes
   first because every later session reads these files.
   - Cut MEMORY.md's posture to a current summary of about 30 lines. Move the
     run logs and per-phase notes to an archive file, without deleting any
     durable fact.
   - Remove the stale CORE-003B2 "Resume here" section from HANDOFF.md.
   - Fix stale status text: D-020 still says it awaits merge, HANDOFF.md
     calls D-024 "proposed", and some contract headers still say "under
     review".
   - Trim this file's "Immediate session handoff" to pointers.
   - Qualify the snippet invariant in the
     [workspace-search spec](specs/workspace-search/README.md#snippets).
     `normalize(match) == normalize(query)` does not hold for sanitized
     (U+FFFD) or clipped display text. Source ranges and anchors stay
     authoritative. The tested display behavior does not change.
   - Acceptance: Markdown lint and local link checks pass, and the
     required-reading files agree with `project.yaml` and Decisions.md.
2. **CORE-002B — Import-policy parity and FFI host guidance (F3, F4, G3, C2).**
   - V1 validation, including `from_json`, re-runs the parser's own
     link/resource policy (`classify_link`/`local`) for intents that are not
     denied, as v2 does.
   - Shared structural validation (`validate_structure`, which v1 and v2 both
     use) applies the producer's control/Cf/bidi guards to the metadata title
     and to scalar and list string properties. It keeps the deliberate
     allowance for variation selectors and CGJ in display text.
   - Scope is parity with the producer, not a stricter policy. The v1 parser
     itself emits `https://user:pw@…` as `External` (Codex's correction to
     F3), so v1 `from_json` keeps accepting it. Native hosts get credential
     denial from v2 (D-025).
   - Add host guidance to the [C ABI spec](specs/ffi/README.md): call the
     find, read-stats and workspace functions off the UI thread, and size
     record arrays from `max_matches` so that one call is enough.
     Cancellable variants are added only if 001F measures a need (D-022
     additive rule).
   - Acceptance: regression tests for the review probes on both models.
     Traversal, encoded dot segments, whitespace and a U+202E destination are
     rejected; a U+202E title or property is rejected under v1 and v2. No
     wire, schema or parser-golden change. One owner-approved exception
     (2026-10-28): the hand-written v1 model golden `resources.json` claimed
     `requires_capability` for `../café.md#part`, which the parser denies,
     so that one intent is now denied, with the source and spans unchanged.
3. **CORE-003C — V2 corpus conformance assertions (C5).** Test-only. After
   D-025, v2 is the shipped model, but the generated conformance suite
   compares only the outline and the link count for v2.
   - Run the supported corpus check tokens on v2 as well, with explicit
     version-specific expectations for intents rather than identical wire
     shapes.
   - Cover resources, metadata, diagnostics, capability flags and denied
     schemes. Keep the coverage for references that v1 deliberately leaves
     inert.
   - It goes before CORE-003D so that the autolink change is checked against
     the strengthened v2 assertions.
4. **CORE-003D — Bare GFM autolinks (C3).** R1.2 requires GFM autolinks, and
   the owner decided on 2026-10-28 to implement them in the shared core.
   Today only angle autolinks link.
   - One bounded shared pass detects `http(s)://`, `www.` and email
     autolinks, following the GFM extended-autolink rules for trailing
     punctuation, balanced parentheses and entity-like suffixes.
   - It produces exact source spans across split text events. It never
     applies inside code spans, code blocks, raw HTML or existing links.
   - Targets pass through the normal URI policy. Under v2, the provenance
     re-parse proves them like any other link.
   - It respects parse limits, cancellation and the counted heap budgets.
   - Record in Decisions.md whether v1 output also gains autolinks. This is
     a change to parser output, not to the wire format.
   - Add conformance fixtures, mutation and pathological cases (long
     URL-like runs, many `www.` prefixes), and regenerate the goldens on
     purpose with a reviewed diff.
   - Update [Parsing.md](docs/Parsing.md).
5. **CORE-005C — Workspace content-search memory guard (F2, G1, C1, G4).**
   - Lower the per-file default for content search, for example to 2 MiB,
     and/or add a delimiter-density admission check that skips with a typed
     reason.
   - Any density heuristic gets false-positive tests on legitimate documents
     (the corpus prose and table profiles).
   - Prove the bound with a counted heap budget, with Rust/FFI parity. Do not
     present it as an application memory bound: hosts still cap concurrency,
     and each 001B measures its own cost.
   - Document in the [workspace-search spec](specs/workspace-search/README.md)
     that content search is a text index that does not depend on the model
     version, so its v1 parse is deliberate (owner decision, 2026-10-28).
     Richer semantics come from the document session.
   - Each platform's 002C needs it.
6. **CORE-005D — Wider invisible-filename warnings (C4).**
   `WorkspacePath::has_invisible()` flags only Cf characters.
   - Also flag blank characters that are not Cf: the Hangul fillers U+115F,
     U+1160, U+3164 and U+FFA0, and U+2800 BRAILLE PATTERN BLANK. Reuse the
     v2 URI table of invisible characters where it fits.
   - Keep the ZWJ/ZWNJ exemptions. Never reject or rewrite a name, and keep
     the exact name and the opaque entry ID.
   - Add Rust/FFI flag parity tests and update the workspace-search spec.
     Each platform's 002B needs it.
7. **CORE-003E — Front-matter invisible-character parity (Grok, PR #17).**
   The owner added it on 2026-10-28 as its own follow-up, without widening
   CORE-002B or CORE-005D. `metadata::unsafe_character` covers only Cf, while
   v2 URI targets deny Default_Ignorable_Code_Point and U+2800 (B2F) and
   CORE-005D flags Hangul fillers and U+2800 in filenames.
   - Decide and record whether the metadata title and scalar and list string
     properties also reject or diagnose blank or invisible characters that
     are not Cf: the Hangul fillers, U+2800 and other default-ignorable
     values. Keep the variation-selector and CGJ display allowance.
   - Reuse the shared tables with provenance: since CORE-005D,
     `metadata::invisible_character` (Default_Ignorable plus U+2800) and
     `metadata::display_modifier` sit beside `unsafe_character`. Apply the rule in the
     producer and in shared `validate_structure`, so v1, v2 and `from_json`
     keep the parity CORE-002B establishes.
   - Acceptance: v1 and v2 tests for each new range and for the allowance,
     goldens unchanged or regenerated with a reviewed diff, and
     docs/Front-Matter.md and the model specs updated.

**TOOL-002 — CI speed-up (owner request after PR #18, before CORE-003C).**
Cache Rust builds in the core job, split `tools/check.py` into a PR tier and a
`core-extended` tier that runs on `main` and manual runs, and skip the host
matrix for PR pushes that add only state or docs after a green head (D-028).
Acceptance: regression tests for the skip rules, `tools/check.py all` passes,
green hosted CI with a measured warm-cache time and a state-only push that
skips the host steps.

Not in CORE-FIX, kept where they belong:

- **D-025 enforcement (F1, G2), flat-view/RSS measurement (F2) and the
  required MSVC C smoke (F6, C7).** These belong to each platform's 001B. It
  builds the core with `model-v2`, requests v2, measures the flat-view and
  retained-RSS cost for one document and for repeated documents on its host,
  and on Windows makes the MSVC C smoke a required CI step. If 001F measures
  real latency from the search calls that can't be cancelled (F4), add
  cancellable variants under D-022. MAC-001F measured 46–56 ms for a release
  find over the 5 MiB prose profile, run off the main thread, so macOS needs
  none; WIN-001F and LNX-001F measure their own hosts.
- **HARD-001 — Release hardening (F7, G6, C7).** Follows DESK-001 and blocks
  DESK-002. Coverage-guided fuzzing of the parser, the model decoder and the
  safe FFI inputs (with valid backing buffers), sanitizer runs where
  supported, and a dependency advisory scan wired into the checks.
- **Maintenance (F7, C7), when a concrete change touches the code.** Split
  `parse.rs` by responsibility, replace ordinal parsing of IDs with a side
  index, and stop charging footnote labels to the copy budget twice. Any
  upgrade of the `pulldown-cmark` pin is its own gated task that re-runs the
  conformance, mutation and pathological suites. No broad refactor.

### CORE-FIX milestone follow-ups

The [CORE-FIX milestone review](docs/reviews/README.md) (PR #28, tag
`m-core-fix`) had three independent reviewers: Claude, Grok and Codex. None
found a blocking defect. The items they agreed on, or that should be
addressed later, are recorded here and in state:

- **CORE-003F — Front-matter joiner allowance (M1, all three).** Done in
  PR #32 (D-034): joiners between visible characters and subdivision flags
  are allowed in titles and values, not keys; LRM, RLM and bidi controls
  stay rejected. A new task
  between CORE-003E and CORE-001. Front matter rejects ZWNJ and ZWJ (Cf), so a
  title or value holding either discards the whole map: Persian,
  Arabic-script, Indic and emoji ZWJ titles lose their metadata. File names
  already exempt both.
  - Allow ZWNJ and ZWJ in the title and string and list values, not in keys,
    in the producer and in shared validation (v1, v2, `from_json`).
  - Keep the bidi embedding, override and isolate controls rejected. LRM and
    RLM stay rejected unless the owner decides otherwise (Grok suggested
    allowing them; Codex treats it as a separate choice).
  - Decide and record whether emoji tag characters are allowed only inside a
    well-formed tag sequence (U+1F3F4 … U+E007F), as Grok suggests.
  - It amends D-032, so record a new decision. Acceptance: v1 and v2 tests
    for Persian, Devanagari and ZWJ emoji, keys still rejecting joiners, bidi
    controls still rejected, goldens unchanged or regenerated with a reviewed
    diff.
- **TOOL-003 deferred findings (M3, C-M4).** Resolved by CORE-001 in PR #33:
  color-free diffs, lossless decoding and safe filename diagnostics, with
  real-Git regressions; new whitespace violations still fail.
- **2 MiB content-search default (Grok, C-M2).** A zero `max_file_bytes` now
  means 2 MiB instead of 8 MiB. Reviewers differ on whether that strains
  D-022; it changes no layout or signature and no host had shipped. CORE-006
  records the before/after behavior in the FFI spec.
- **Session memory bound (Grok, C-M3).** Content search is bounded, but a
  session can still reach about 1,152 MiB on a dense 8 MiB input. Each
  host's 001B now measures that and sets the host's session
  `max_source_bytes`, or records why the default is acceptable, before
  IOS-001.
- **No change:** the ASCII-letter autolink boundary matches cmark-gfm (M2).
  The specs already tell hosts to cap concurrent content searches.
- **Done:** `main` requires `Checks / complete` (M4, C-M5), approved by the
  owner and applied 2026-10-29.

### Desktop walking skeletons

Each host is one chain in `desktop-apps`, from CORE-006 through 001A–001I to
its 001 aggregate (D-027). The 001 aggregate also confirms the native CI job
(001A) and the release-mode core package consumer (001B) that CORE-001 and
CORE-006 no longer carry. The three host chains are independent.

- **WIN-001 — Windows single-document skeleton.** WinUI 3/C# Native AOT
  (C++/WinRT fallback only for a concrete blocker). Native file open, core call,
  basic GFM blocks, outline, theme/text controls, selection, accessibility,
  external refresh, and a development package. Following FEAS-003, prove
  off-thread bounded parsing/cancellation and virtualized blocks with global
  selection and UIA reading order; exercise mixed DPI, font scaling and real
  input frame pacing before accepting a large-document strategy. Outcome:
  C# Native AOT throughout with WinUI 3 and Windows App SDK 2.5.1
  ([aggregate evidence](docs/Windows-Skeleton-Acceptance.md#win-001-aggregate)).
- **MAC-001 — macOS single-document skeleton.** Equivalent native macOS slice
  with AppKit/SwiftUI responsibilities decided from measurements. Outcome:
  AppKit throughout, Settings included; SwiftUI stays allowed for later
  shell surfaces under D-010
  ([aggregate evidence](docs/macOS-Skeleton-Acceptance.md#mac-001-aggregate)).
- **LNX-001 — Linux single-document skeleton.** GTK/gtk-rs native virtualized
  blocks, conditional on LNX-001D1 after basic text/navigation: prove AT-SPI
  heading semantics, outline navigation and basic selection; off-screen Orca
  continuous reading deferred to post-MVP (D-035). LNX-001E follows.
- **DESK-001 — Cross-desktop skeleton gate.** Compare semantics and performance,
  fix contract bias, document deviations, and choose the MVP deepening order
  ([gate report](docs/Desktop-Skeleton-Gate.md)). Before closeout, materialize
  the platform MVP delivery tasks (`MAC-002A`–`F`, `WIN-002A`–`F`, `LNX-002A`–`F`)
  and dependencies.

### Desktop basic MVPs

- **WIN-002 — Windows basic MVP.** Folder workspace, recents, browse/find/search,
  preferences, watcher/restoration, native integration, and performance tuning.
  Owner-approved functional aggregate boundary (2026-11-16): fresh native/common
  checks pass; measured performance misses and unrun native evidence remain
  explicit DESK-002 obligations in the [Windows acceptance report](docs/Windows-MVP-Acceptance.md#owner-approved-aggregate-boundary).
  No numeric target or release check is waived.
- **MAC-002 — macOS basic MVP.** Equivalent basic functionality optimized for
  macOS permissions, filesystem, menus, text system, and packaging. Under
  owner decision D-037, the functional aggregate closes on fresh native/common
  checks while explicit performance and manual gaps carry to DESK-002 without
  waiving targets ([acceptance report](docs/macOS-MVP-Acceptance.md)).
- **LNX-002 — Linux basic MVP.** Equivalent basic functionality optimized for
  Linux filesystems, portals, desktop environments, and packages.
- **DESK-002 — Desktop MVP conformance and release gate.** Validate all three
  basic products, budgets, capability documentation, privacy, and artifacts.
  Needs HARD-001, the three 002 aggregates, and the platform release-evidence
  prerequisites below. No outstanding target is waived.
- **MAC-003A — Investigate macOS launch budget misses.** Reproduce and profile
  warm launch on the baseline Mac, document measured contributors and create
  focused follow-up delivery tasks. This precedes MAC-003.
- **MAC-003B — Attribute macOS document loading time.** Done in PR #99:
  instrumented 5 MiB load stages, fixed `Task.detached` scheduling, recorded
  profiler evidence, and materialized CORE-007 for the dominant core cost.
- **CORE-007 — Optimize shared core 5 MiB parse and flat-view encoding.**
  Done in PR #102: dense `n{i}` ID resolution, trusted parser fingerprint
  skip, and Apple-only sha2 `asm`. 5 MiB medians on Mac: `core_parse_ms`
  103.63 (was 186.61), `core_encode_ms` 11.28 (was 46.53). D-016 unwaived.
- **MAC-003C — Attribute macOS startup and presentation time.** Done: stage
  timers for startup and load→install presentation, synchronous `openAtLaunch`
  so loading overlaps launch, and evidence in
  [macOS-Launch-Investigation.md](docs/macOS-Launch-Investigation.md).
  Window construction (~130 ms) is tracked as MAC-003D.
- **MAC-003D — Reduce macOS ReaderWindow construction cost at launch.** Done
  (PR #101): defer Files/Search/Find until needed; single-show `openAtLaunch`;
  remeasured stages in
  [macOS-Launch-Investigation.md](docs/macOS-Launch-Investigation.md).
- **MAC-003E — Measure macOS cold Launch Services launch.** Five cold runs per
  D-016 profile with `measure.py launch --cold` (`sudo purge`); record against
  700 ms in [macOS-Release-Evidence.md](docs/macOS-Release-Evidence.md).
  Parallel with MAC-003F.
- **MAC-003F — Collect macOS manual release evidence.** Owner checklist:
  VoiceOver properties / 5 MiB end-line pause, About panel, real
  `/Applications` install, quarantined second-Mac Gatekeeper path. Parallel
  with MAC-003E.
- **MAC-003G — Reconcile residual macOS D-016 and display gaps.** After E and
  F, disposition warm-launch misses (rebaseline on same OS/Xcode), refresh
  footprint and mixed-scale (CAP-14) via further tasks or explicit owner
  decisions; enables MAC-003 closeout.
- **WIN-003A / LNX-003A — Investigate native performance gaps.** On each
  named host reproduce and profile the recorded misses and materialize focused
  follow-up phases before the respective platform aggregate.
- **WIN-003B — Verify Windows launch and off-screen jump evidence.** Assert
  matching realized viewport text and distant end/start/middle jump targets on
  all three profiles, including long lines; add wrong-target and timeout
  rejection checks. Correct reporting that confuses pipeline/frame proxies
  with presentation acceptance, and record five-run native spreads. See the
  [Windows investigation](docs/Windows-Launch-Investigation.md). No D-016
  target is waived.
- **WIN-003C — Profile and reduce Windows render-plan construction cost.**
  After WIN-003B, profile the measured 5 MiB plan interval
  (201.93 / 208.54 / 218.28 ms), reduce a bounded contributor, and retain
  semantic/source, selection, image, cancellation and publication contracts.
  Record paired five-run plan and real-window spreads; shared-core changes
  need a separate task.
- **WIN-003D — Investigate Windows startup delay before file loading.** After
  WIN-003C, attribute the root Loaded delay (~235 ms from process spawn,
  including ~135 ms after activation), assess safe load overlap or a bounded
  construction fix, and verify external-input, association and restoration
  behavior. Elapsed delay is not assumed to be removable CPU work.
- **WIN-003E — Resolve the Debug window stall on larger documents.** After
  WIN-003D, find why the Debug Native AOT package stops making progress, with
  idle CPU and a stopped watchdog thread, while loading a document of about
  512 KiB or more in a real window, or while throwing a probe exception on a
  256 KiB one. Capture thread stacks with a native debugger, establish
  whether Release can reach the same state, fix the cause, and restore
  full-profile Debug window probes in `apps/windows/tools/check.py`. See the
  [Windows investigation](docs/Windows-Launch-Investigation.md#win-003b-verified-viewport-and-off-screen-jump-evidence).
- **WIN-003F — Fix the Windows external-edit top-line drift in smoke.** After
  WIN-003E, find why the hosted `windows-native` Release or installed smoke
  intermittently restores the live document's top line two fragments past
  the Part 80 heading after an external edit (`firstVis=224, target=222`,
  stable through the 3 s settle loop; seen on PRs #115 and #116, re-runs
  pass). Fix the cause while keeping the exact top-line and selection
  assertions, and confirm repeated local and hosted smoke passes.
- **WIN-003G — Assess and remediate the Windows Native AOT Brotli advisory.**
  After WIN-003F, verify applicability of
  [GHSA-p3jp-9v83-76w9](https://github.com/advisories/GHSA-p3jp-9v83-76w9)
  to the shipped artifact and build/runtime packs. WIN-003F validation emits
  NU1903 for pinned ILCompiler 10.0.13; the advisory lists 10.0.14 as patched.
  Remediate affected pinned versions or record an evidence-backed disposition
  before WIN-003. Run locked restore, Debug/Release/installed native checks
  (including full-profile Debug preinitialization guards), common checks and
  hosted CI for tooling changes. Do not silently suppress the warning; any
  residual exposure needs owner disposition.
- **WIN-003I — Diagnose and fix Windows stale-load smoke failures.**
  Closed in PR #119 (2026-12-03): `RefreshExternal` supersession fix,
  deterministic regression test and smoke predicate diagnostics.
  After WIN-003G, inside PR #119 by owner direction (2026-12-03). Hosted
  `windows-native` failed three of five full runs on identical code: smoke
  step 8 `Stale slow-load supersession failed` (Debug, then installed) and
  step 5 `Recovery reload after missing file failed` (Debug). Add
  privacy-safe predicate diagnostics (title, typed error, generation, loading
  state, discard count) while keeping the assertions. Leading hypothesis:
  `DocumentLoader.RefreshExternal` cancels the active load before asking the
  core, and an `Unchanged`/`Pending` answer then republishes the previous
  document (or none) as finished. Acceptance: a deterministic regression test
  fails before and passes after the fix; Debug/Release/installed and repeated
  hosted native checks pass; the owner re-approves PR #119. Do not extend
  timeouts blindly or infer compiler causation.
- **WIN-003H — Preserve intra-row reading position.** After WIN-003I,
  preserve the visible position inside tall code/image rows across external
  edits, Reload and relaunch, including reflow, scaling and changed targets.
  PR #118's nearest-visible-boundary rule minimizes fragment-start snap but
  does not persist a pixel offset. Cover a 600-DIP row at 300/590 DIPs,
  sole visible rows, malformed offset state, old restoration data and native
  Debug/Release/installed checks. Keep this before WIN-003 release acceptance.
  [Implementation and native evidence](docs/Windows-Launch-Investigation.md#win-003h-retain-the-position-within-a-row)
  records proportional retention after reflow, end clamping, cancellation and
  restoration v3 compatibility with v1/v2.
- **WIN-003J — Measure Windows application-cold launch.** Five runs per
  D-016 profile with `external-launch` and `window-launch`, no warm-up, after
  an unprivileged eviction of the app's file set. Per-run hard faults and
  read bytes beside a warm series must show that the treatment worked;
  otherwise defer to the owner series in WIN-003N. Measure against 700 ms.
  See [Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md#win-003j--cold-launch-scope).
- **WIN-003K — Measure Windows restored-session relaunch.** Add a mode that
  relaunches from saved restoration state without a document argument. Time
  it to the verified restored top fragment, at near-start and deep positions,
  against 400 ms. Restored sessions are not prefetched today.
  [Results](docs/Windows-Release-Evidence.md#win-003k-results): both 1 MiB
  profiles are within 400 ms at both positions (max 340.82 ms); prose 5 MiB
  misses (medians 763.80 / 730.84 ms), as `external-launch` does, so no
  prefetch change is opened. Fixed a long-line restore position bug.
- **WIN-003L — Measure Windows whole-window retained memory.** Run at least
  20 open/reload/close and New Window/Close cycles in one process. Sample
  private bytes, working set, GC heap, handles, GDI/USER objects and core
  handles. Give a leak verdict and propose a budget for WIN-003O.
  [Results](docs/Windows-Release-Evidence.md#win-003l-results): every closed
  window was retained through WinRT timer and window-event cycles (fixed;
  `check.py` now guards it). Private bytes then plateau (80 cycles: prose
  1 MiB ~112–115 MiB, prose 5 MiB 173.4 MiB). Residual growth of about 2 KiB
  GC heap and 2 kernel handles (WinUI `Window`) per closed window is recorded
  for WIN-003O with a proposed budget.
- **WIN-003M — Measure Windows scroll frame-pacing proxy.** Measure page and
  smooth-wheel scrolling on each profile: frame-time percentiles, counts over
  16.7 and 33.3 ms, and row churn. This is a compositor-side proxy only.
- **WIN-003N — Collect Windows manual release evidence.** The owner checked
  keyboard, window controls, About and mixed-DPI moves (CAP-14). D-039
  defers manual Narrator and clean-machine install checks. The owner skipped
  the optional elevated system-wide cold series.
  [Results](docs/Windows-Release-Evidence.md#win-003n--owner-manual-release-checklist).
- **WIN-003O — Reconcile residual Windows D-016, memory and display gaps.**
  After J to N, take each open gap to a focused task or an owner decision:
  which probe is warm-launch evidence, the D-012 frame proxy, the prose 5 MiB
  warm miss and any cold miss, the memory budget, pacing and mixed DPI.
  Rebaseline warm launch first. This enables WIN-003 closeout.
- **LNX-003B — Correct Linux measurement target reporting.** Cover D-016
  profiles in Python and Rust and distinguish pipeline proxies from launch evidence.
- **LNX-003C — Attribute Linux 5 MiB presentation latency.** Instrument the
  actual load-to-present path, assess the frame proxy, and scope optimization.
- **LNX-003D — Investigate Linux long-line layout latency.** Measure and
  improve launch and navigation with valid off-screen evidence, preserving
  accessibility, selection, and text fidelity. See the
  [investigation](docs/Linux-Launch-Investigation.md).
- **LNX-003E — Reduce Linux restoration work before the first frame.**
  LNX-003C identifies synchronous reading-position capture during restoration
  saving as a measurable GTK-thread cost. Profile and reduce that work while
  preserving generation-safe anchors, selection, reload and relaunch behavior;
  record five-run before/after launch and stage spreads. Shared core changes
  require a separately scoped task. No D-016 target is waived.
- **LNX-003F — Resolve restored Linux reading position off the GTK thread.**
  LNX-003E moved the load-time restoration save after the first frame, but a
  relaunch with a saved position still resolves anchors synchronously and
  builds the snapshot's anchor index on the GTK thread before the frame.
  Measure that relaunch path and remove or reduce the index build, restoring
  top line and selection without a visible post-frame jump. Shared core changes
  require a separately scoped task. No D-016 target is waived.
- **LNX-003G — Measure Linux application-cold launch.** Evict the app's own
  file set with `posix_fadvise(DONTNEED)` before each of five
  `window-launch-trace` runs per D-016 profile; record major faults and block
  reads beside warm runs, against 700 ms, without root. See
  [Linux-Release-Evidence.md](docs/Linux-Release-Evidence.md).
- **CORE-008 — Reduce shared core 5 MiB session and anchor index cost.**
  Profile `core_callback` (~295 ms on Linux) and the lazy snapshot anchor
  index (~137 ms on relaunch) with `core-probe`; reduce the measured dominant
  contributor without changing model output, goldens or the C ABI; record
  five-run before/after spreads.
- **CORE-009 - Patch serde_json for December 2026 advisories.** Update exact
  pins and the root/fuzz lock graphs to 1.0.157 for RUSTSEC-2026-0649, 0650 and
  0659; preserve semantic/model/FFI contracts, review dependency licenses and
  inventories, run full core and Windows validation plus affected-host CI.
  This small compatible CI repair travels with WIN-003M in PR #126 under
  the delivery-workflow exception; CORE-009 blocks WIN-003M closeout. No
  advisory waiver or disposition is added. Obtain Grok review of the patch.
- **LNX-003H — Collect Linux manual release evidence.** Owner checklist:
  physical keyboard, window controls, About, live portal pickers, Orca,
  mixed-scale display (CAP-14), optional system-wide `drop_caches` series.
- **LNX-003I — Reconcile residual Linux D-016 and presentation gaps.** After
  G, H and CORE-008, take each open gap to a focused task or an explicit owner
  decision, including whether the `after-paint` proxy suffices for D-012.
- **MAC-003, WIN-003, LNX-003 — Platform release evidence.** Resolve each
  platform's open performance and native validation gaps before DESK-002.
  macOS is split into MAC-003E→F→G then MAC-003; see
  [macOS-Release-Evidence.md](docs/macOS-Release-Evidence.md). Linux is
  split into LNX-003G, LNX-003H and CORE-008, then LNX-003I and LNX-003; see
  [Linux-Release-Evidence.md](docs/Linux-Release-Evidence.md). Windows
  closed its [investigation](docs/Windows-Launch-Investigation.md) in
  WIN-003A–I and is split into WIN-003J, K, L, M and N, then WIN-003O and
  WIN-003; see [Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md).
- **DESK-003A — Add native application icons across desktop platforms.** After
  DESK-002 and before DESK-003 closeout, create a consistent application icon
  asset (with clear license/provenance) and wire platform-native icon formats
  into each desktop app and its installable artifact: Windows (`.ico` / WinUI
  app and shortcut icons), macOS (`.icns` / `AppIcon` in `Markdown.app` and
  DMG), and Linux (scalable SVG and PNG hicolor icons referenced by the
  `.desktop` entry and tarball/installer). Split per-platform delivery tasks
  before implementation if work spans multiple OS hosts.
- **DESK-003B — Support Windows NAS mapped drives and UNC shares.** Allow
  user-selected files and folders on mapped network drives and UNC shares
  (stop rejecting `\\?\UNC\...` handles in `DocumentAccess`, `FolderAccess`,
  `DocumentResources` and `Recents`) while keeping folder containment,
  device rejection, activation-refresh fallback and default remote-URL blocks.
- **DESK-003C — Use DPI-aware content-fitted default dialog and window sizing.**
  Fix `SettingsWindow`, `RecentItemsWindow` and `ReaderWindow` default sizing
  on Windows (scale DIPs to physical pixels / fit measured content clamped to
  display work area so controls are not clipped at 150% DPI), and audit macOS
  and Linux dialogs at non-100% scales.
- **DESK-003D — Sync workspace sidebar selection and improve empty-window
  onboarding.** Update workspace sidebar selection when opening a file via
  `Ctrl+O`, File menu, Recents or link navigation (expand parent folders if
  inside the workspace; clear if outside), and mention opening a folder as
  well as a file in the empty-window placeholder instructions.
- **DESK-003E — Fix Windows Dark theme root backgrounds and title bar styling.**
  Apply theme-aware root container backgrounds (`ApplicationPageBackgroundThemeBrush`
  or `SystemBackdrop`) and Win32 dark title bar styling
  (`DWMWA_USE_IMMERSIVE_DARK_MODE`) across all Windows windows so Dark theme
  is not white-on-white.
- **DESK-003F — Fix Windows zoom keyboard shortcuts and hide stray accelerator
  tooltip.** Fix `Ctrl+=`, `Ctrl+Shift+=`, `Ctrl+-` and numpad
  `Ctrl+Add`/`Ctrl+Subtract` shortcuts on Windows, and set
  `KeyboardAcceleratorPlacementMode.Hidden` on the window root so hovering
  does not show a floating `Ctrl+O` tooltip.
- **DESK-003G — Add bottom status bar and transient feedback notices.** Add a
  bottom status bar showing document stats (word/character count, reading
  time/WPM, syntax/theme status) plus brief transient notices for silent
  actions such as Reload and Copy.
- **DESK-003H — Add Copy button to fenced code and source blocks.** Add a
  per-block Copy button on fenced code/source blocks with brief confirmation.
- **DESK-003I — Add tabbed multi-document, split-screen and window tear-out
  support.** Add native tabs, side-by-side split view, and breaking a tab
  out into a separate window (plus merging back where native); split per
  platform before implementation.
- **DESK-003J — Fix Windows Find focus theft, add search debounce and Escape
  deselect.** Prevent `ReaderControl.ScrollToFragment` from stealing keyboard
  focus out of the Find input when highlighting matches, add a short debounce
  (or Enter-to-search for large workspaces) to Find and Workspace Search, and
  make `Escape` clear active document selection when Find is closed.
- **DESK-003K — Bring Windows prose startup within D-016.** After
  DESK-002, profile the shared-core and render-plan costs and reduce fresh
  warm, restored warm and application-cold startup latency on the baseline
  Windows host for 5 MiB prose. Investigate intermittent 1 MiB prose
  restored-session misses and check both 1 MiB fixtures for regressions.
  Keep the 400 ms warm and 700 ms cold targets (D-040).
- **DESK-003L — Measure physical Windows presentation and scroll pacing.**
  After DESK-002, measure first visible content, off-screen jumps and page
  and wheel pacing on the named Windows host. Compare physical results with
  the WinUI/compositor and callback probes and record monitor modes, scaling,
  and measurement uncertainty (D-040).
- **DESK-003M — Bound Windows repeated-window memory growth.** After DESK-002,
  diagnose sustained 1 MiB prose private-byte growth and track the WinUI
  kernel-handle residue. Use task evaluation thresholds of 128 MiB (1 MiB
  fixtures) and 192 MiB (5 MiB) at idle, 64 KiB/cycle late private-byte
  slope and 8 KiB/cycle GC heap. D-016 has no numeric memory budget.
  Preserve the automated collection/core-handle guard (D-041).
- **DESK-003 — Desktop refinement.** Prioritize R2 features and platform-specific
  polish after the basic MVP gate.

### Mobile

- **IOS-001 — Prove iOS/iPadOS integration.** Validate core packaging, UIKit/
  SwiftUI text rendering, memory, lifecycle, document providers, and capability
  deviations.
- **IOS-002 — Build iOS/iPadOS basic MVP.** Implement the mobile-appropriate R1
  subset with native adaptive UI, access recovery, restoration, share/print,
  performance, and real-device evidence.

### Advanced functionality

- **ADV-001 — Reading refinement parity.** Selected styles, properties, timing,
  focus, print/share/export, and project settings by platform.
- **ADV-002 — Math and diagrams.** After ADV-005, implement only explicitly
  accepted platform/engine combinations, with safe offline fallbacks.
- **ADV-003 — Projects.** Add compatible or migrated project files and
  cross-root behavior where permission models allow it.
- **ADV-004 — Voice-over and teleprompter.** Add selected script semantics,
  timing, presentation, wake behavior, and documented platform deviations.

- **ADV-005 — Validate post-MVP diagram and math engines.** Owner-deferred
  FEAS-009 remainder (D-014). Depends on DESK-002 and blocks ADV-002. Reuse the
  bounded Mac evidence, run short Windows/Linux compiler/resource checks, then
  compare shortlisted engines with real MVP documents. Acceptance: named-host
  latency distributions, total process memory/package costs, reference fidelity,
  native presentation/accessibility, SVG/resource safety, licensing/provenance,
  Rust alternatives/port effort and relevant iOS fit or explicit scoped deferral;
  recommend adoption or further deferral per engine. Split into bounded
  platform/engine delivery tasks before implementation. It lives in the
  desktop-apps state bucket so it need not wait for the entire mobile phase.
- **ADV-006 — Support direct Markdown URLs and companion document server
  browsing.** After DESK-002, add explicit user-initiated opening of Markdown
  documents from `http(s)://` URLs (preserving offline-by-default R5 safety
  with bounded downloads and explicit remote-asset policy) and a companion
  document server index/TOC contract so remote Markdown services can be
  browsed in the sidebar like a local workspace.
- **Follow-up:** Revisit persistent cross-revision node identity (see D-021).

## Deferred review findings

- **WIN-003I / PR #119, Grok review of `7582d8a` (2026-12-03), nit:**
  `IsLoading` is also true while an earlier `RefreshExternal` is still
  checking with the core, so in a burst of watcher or activation events every
  later refresh is treated as superseding a load and forces a full read and
  submit, even for unchanged content. This is correct but costs extra work on
  5 MiB documents. If watcher bursts show up in traces, track whether a load
  was actually submitted, or carry over the cancelled refresh's own
  `supersedesLoad`.

- **WIN-003F / PR #118, owner-supplied Claude review (2026-12-02):** the two
  medium findings are handled by nearest-visible-boundary geometry (including
  tall-row tails) and bounded retries for detached smoke visuals. Exact
  intra-row restoration remains WIN-003H before release acceptance. Keep the
  existing +/-1 post-layout fragment assertion: it is a coarse layout check,
  while the new saved-anchor regression is exact. The precise hosted 224/222
  timing was not reproduced; retain the recent-scroll fallback as a diagnostic
  suspect if it recurs. Geometry decisions now have pure render-unit coverage.
  Stable YAML anchor naming is deferred: changing the state backend is outside
  this UI fix; semantic comparison confirmed unchanged historical passes and
  phases. Three smokes per configuration remain intentional regression coverage.

- **State helper idempotency snapshots (PR #97):** Grok observed that cached
  response snapshots may alias live project data, changing replayed responses
  and causing YAML anchor churn. Reproduce and fix in a separate reviewed tool
  task; do not assume that suppressing aliases alone fixes replay semantics.
  PR #113's Grok review again noted anchor-renumbering noise; its state changes
  use the required helper and leave this existing tool follow-up open.

- **WIN-001A / PR #53 clock nit:** before the next cross-machine pass handoff,
  the owner should check Windows time synchronization. `w32tm /query /status`
  reports unsynchronized / Local CMOS Clock, and host-generated UTC pass
  timestamps were about six hours ahead of GitHub review/CI timestamps on
  2026-11-01. Keep helper-generated records intact; do not infer elapsed
  cross-host time from this pass. No OS time settings were changed by the agent.

Low findings and nits from Grok reviews that were merged under D-029 without
being fixed. A later pass fixes them or records why not; remove each entry
when it is resolved.

- **WIN-001G (PR #59, Grok review 5741891496):** `SourceBetween` narrows leaf
  text runs to exact selected UTF-8 source bytes for literal text, and falls
  back to whole-node spans when a node contains escapes, entities or inline
  code formatting where decoded text length differs from raw source. Verified
  in `RenderTests` that partial selection across code and backslash escapes
  copies the exact selected range (`code` followed by `and \*star\*`), without byte drift
  or over-copying trailing text. If sub-escape or sub-entity character slicing
  is ever required, core model-v2 can provide a per-node char-to-source-byte
  mapping in a future pass.

- **WIN-001C (PR #55, Grok review 5731847930):** `Busy` admission retries now
  yield off the `markdown-files` worker thread so other windows' file reads do
  not stall behind admission backoff, while file reads themselves remain
  serialized on `markdown-files`. In WIN-001G, evaluated cross-window file read
  pooling alongside large-document measurements: 5 MiB file read overhead is
  negligible (< 5ms on disk vs ~860ms parse in core), while busy retries yield
  cooperatively without stalling `markdown-files`. Serialized file reads remain
  the accepted design, avoiding cross-thread race complexity for capability
  revocation and revision tokens.

- **LNX-003F (PR #109, Grok review 6140812532), nit:** reload and external
  refresh request the off-thread anchor index whenever a document is shown,
  but `Reader::save_position` can return `None` (no plan, no fragments, or a
  failed anchor), so no position is restored. That happens only for empty or
  near-empty documents, where the build is trivial. For an exact signal,
  capture the position before `loader.reload()` / `refresh_external()` and
  pass `saved_position.is_some()` as `open_restoring` does, if a later change
  touches that ordering.

- **LNX-001D (PR #52, Grok review 5729937327), nit:** Reload clears the
  current reader and returns to the top, including unchanged content. Preserve
  the shown revision and restore an anchor/selection in LNX-001H, alongside
  external refresh and reading restoration. Basic D loading still invalidates
  stale navigation immediately; keeping an older view alive needs the H
  lifecycle and position policy rather than a partial implementation here.

- **LNX-001C (PR #51, Grok review 5727226665):** the single file dispatcher
  permits cross-window delays from a stalled FUSE/network read or a Busy
  admission retry (up to 30 seconds for the latter). The limitation and
  recovery behavior are documented. In LNX-001G, measure a bounded read pool
  and fair admission scheduling while preserving the source-buffer bound.
  Also replace per-disposal OS threads with a bounded disposal mechanism if
  rapid reload measurements justify it (review nit); current cancellation
  and stale-publication checks remain intact. These performance changes
  need their own measurements rather than expanding the file-opening slice.

- **Hosted `macos-native` flakiness (found 2026-10-30 during PR #42), not a
  review finding:** on the `xcode-27-arm64` image 20261026.0314.1, some
  runners fail before any project code runs. When `rust-toolchain.toml` adds
  `rustfmt`, rustup reports `detected conflict: 'bin/cargo-fmt'`. Two
  dispatched runs of unchanged `develop`
  ([41125975665](https://github.com/awesomejt/markdown/actions/runs/41125975665))
  also failed in MAC-001C checks: once a release smoke document load exceeded
  its 10-second settle deadline, and once `hdiutil` exited 1 in
  `detachedVolumeIsUnavailable`. All of these passed locally and on other
  hosted attempts. A reviewed CI/test fix should make the toolchain step
  tolerate a preinstalled `cargo-fmt` and give the runner-sensitive smoke and
  disk-image steps diagnostics and bounded retries, before the Mac milestone
  review. It recurred on 2026-11-01 for PR #49
  ([run 41266613674](https://github.com/awesomejt/markdown/actions/runs/41266613674)),
  a Linux-only change that selects macOS through shared `tools/`.
  TOOL-004 (PR #120) fixed the toolchain part: `macos-native` now installs
  `rustfmt` and `clippy` in the toolchain step, and passed on run 47055870944
  after two `cargo-fmt`/`cargo-clippy` conflicts on image 20261123.0387.2.
  The smoke and disk-image diagnostics remain open.

- **TOOL-004 / PR #120, Grok follow-up review nit (2026-12-03):**
  `windows-native` also leaves `rustfmt`/`clippy` to the lazy
  `rust-toolchain.toml` install. It passes today; add
  `components: rustfmt, clippy` there in a later reviewed CI change so all
  four Rust jobs match.

Before MAC-001C, none were open after CORE-001 (PR #33). The two TOOL-003 findings from PR #23,
Grok review 5692910610, are resolved: forced color and non-UTF-8 problem
content no longer cause false failures. Both PR #33 review nits are also fixed.

## Open native budgets

Measured budgets that merged skeleton tasks left open for the owner, from
[the MAC-001G/H evidence](apps/macos/README.md#mac-001g-local-evidence),
[the WIN-001G/H evidence](apps/windows/README.md),
[the LNX-001G/H evidence](apps/linux/README.md), and
[the DESK-001 gate](docs/Desktop-Skeleton-Gate.md).
They stay open until fixed or explicitly accepted; none is waived.

- **5 MiB prose warm launch (macOS) and pipeline/refresh (all three hosts; D-016, 400 ms):**
  all three hosts exceed 400 ms on the 5 MiB stress fixture: macOS warm launch
  takes 533–573 ms to first text (median 547 ms; about 255 ms is AppKit start-up
  and about 215 ms the core read and parse, so meeting 400 ms needs a faster or
  incremental core parse, or an owner revision of the target), 1,155 ms whole doc,
  and 1,050 ms refresh; Windows in-process `read/parse/plan` pipeline takes
  993.20 ms (refresh 996.00 ms); Linux in-process `read/parse/plan` pipeline takes
  578.36 ms (refresh 582.07 ms). On `prose-1mib`, the in-process pipeline is
  170.19 ms on Windows and 89.86 ms on Linux, while macOS Launch Services warm
  launch had one of five runs at 404 ms (median 355 ms first text).
- **macOS 1 MiB warm launch (D-012/D-016, 400 ms; MAC-002F):** prose 1 MiB
  now takes a median of 419 ms to first text (388–426 ms), where MAC-001G
  measured 355 ms; the unchanged `develop` head measures the same (417 ms),
  and the growth is AppKit start-up before `applicationDidFinishLaunching`
  (about 290 ms, from about 255 ms). Prose 5 MiB is 605 ms (first text) and
  1,242 ms (whole document); long lines 1 MiB is 398 ms
  ([evidence](apps/macos/README.md#mac-002f-local-evidence)).
- **Windows warm launch to presented frame (D-012/D-016, 400 ms):**
  WIN-002F adds the real-window presentation proxy: 1 MiB prose median
  456.95 ms (445.11-477.96), 5 MiB prose 1,258.03 ms (1,233.42-1,296.16),
  and long lines 1 MiB 301.78 ms (299.82-314.21). The two prose profiles
  exceed 400 ms; these open targets are not waived. Jumps take at most
  35.12 ms against 150 ms. See [Windows MVP acceptance](docs/Windows-MVP-Acceptance.md).
  WIN-003A rebaselines warm launch after CORE-007/008: prose 1 MiB
  396.27 / 401.22 / 417.86 ms, prose 5 MiB 875.12 / 886.27 / 915.10 ms,
  long lines 297.64 / 300.34 / 315.41 ms. Both prose profiles still miss.
  WIN-003B verifies viewport text and off-screen targets: warm launch
  416.30 / 904.14 / 324.85 ms medians (prose 1 MiB / 5 MiB / long lines),
  so both prose profiles still miss; verified end/start/middle jumps take at
  most 33.37 ms.
  [WIN-003O](docs/Windows-Release-Evidence.md#win-003o-warm-launch-rebaseline)
  measures production external launch medians of 312.21–361.25 ms for prose
  1 MiB, 644.53–745.87 ms for prose 5 MiB and 287.80–326.99 ms for long
  lines, including the fresh comparison runs for restored startup. Both
  1 MiB profiles fit the 400 ms frame-proxy target, and 5 MiB still misses.
  D-040 accepts the Windows MVP probe
  and tracks the 5 MiB startup misses and the intermittent 1 MiB prose
  restored-session misses in DESK-003K.
  Linux `window-launch` is now measured end-to-end
  from process spawn to GTK `after-paint` (LNX-002F: `prose-1mib` median
  357.83 ms / max 368.30 ms <= 400 ms; `long-lines-1mib` median
  409.68 ms / max 412.50 ms, 1 MiB single-line Pango wrapping).
- **Cold launches across all three hosts (D-012/D-016, 700 ms):** unmeasured on
  macOS (`measure.py launch --cold`; MAC-003E + owner `sudo purge`).
  Windows application-cold (WIN-003J, file-set eviction without elevation,
  production `external-launch`): prose 1 MiB max 504.47 ms and long lines max
  482.28 ms are within 700 ms; prose 5 MiB 688.06 / 698.82 / 729.59 ms misses
  (two of five over, deferred under D-040 to DESK-003K). WIN-003N skipped
  the optional elevated standby-list series. Linux application-cold
  (LNX-003G, file-set eviction without
  root): prose 1 MiB max 505.21 ms and long lines max 558.65 ms are within
  700 ms; prose 5 MiB 775.02 / 791.77 / 820.86 ms misses; one unexplained
  1,318 ms first-eviction prototype sample is kept. An optional owner
  `drop_caches` series remains in LNX-003H.
- **Mixed-scale displays and display pacing (CAP-14):** WIN-003N verified
  Windows moves between 100% and 150% scale. Physical pacing remains
  unmeasured on Windows and is tracked in DESK-003L. Mixed-scale moves and
  display pacing remain unmeasured on macOS and Linux.
- **macOS first VoiceOver line query on 5 MiB:** `accessibilityLine(for:)`
  near the end lays out all earlier text, 3.6 s once (0.7 s for 1 MiB), and
  the footprint then stays near 1 GiB while the document is open. Confirm
  the effect with VoiceOver (README manual check 9) before choosing between
  accepting it, paragraph-based accessibility lines, or a bounded
  accessibility model.
- **macOS footprint after external refreshes (MAC-001H):** a refresh holds
  both revisions for a moment, and the allocator keeps the freed blocks, so
  the footprint with prose 5 MiB open rises from 531 MiB to a flat
  887–1,043 MiB over ten refreshes (prose 1 MiB: 288 to 348–410 MiB). It
  stops growing after two or three refreshes. Releasing the old revision
  before rendering the new one would lower the peak, at the cost of
  anchoring the reader's place earlier than the moment the new text
  appears ([evidence](apps/macos/README.md#mac-001h-local-evidence)).
- **Linux end-to-end GTK frame-clock jump timing (LNX-002F):** `prose-1mib`
  median 30.26 ms and `prose-5mib` median 30.74 ms (both <= 150 ms);
  `long-lines-1mib` median 181.63 ms (exceeds 150 ms on first jump due to
  Pango wrapping a 1 MiB single-line paragraph).

## Process options under consideration

Harder gates the owner deferred on 2026-10-28 to see how the D-030 workflow
works first, revisited at the first milestone review (PR #28).

- None open. Requiring the `Checks / complete` status on `main` was applied
  on 2026-10-29 after all three CORE-FIX milestone reviewers recommended it.

## Dependency summary

```text
REQ-001 -> FEAS-001 -> FEAS-002 ---------------------------+
       \-> FEAS-003 (Windows renderer) --+                  |
       \-> FEAS-004 (macOS renderer) ----+-> FEAS-006 ------+-> GATE-001
                                         +-> FEAS-007 ------+
       \-> FEAS-005 (Linux renderer) -----------------------+

Completed shared foundation (history):
GATE-001 -> CORE-001A -> CORE-002A -> CORE-003A -> CORE-004A -> CORE-006A
CORE-003A -> CORE-003B1..B4 (with B2F) -> CORE-003B
CORE-004A -> CORE-005A -> CORE-005A2;  CORE-005A -> CORE-005B -> CORE-005B2

Shared track (portable-core, one chain; D-026, D-027):
DOC-001 -> CORE-002B -> TOOL-002 -> CORE-003C -> CORE-003D -> CORE-005C -> CORE-005D
  -> CORE-003E -> CORE-003F -> CORE-001 -> CORE-002 -> CORE-003 -> CORE-004 -> CORE-005 -> CORE-006
  -> portable-core complete, desktop-apps active

Each host (desktop-apps; MAC, LNX and WIN chains are independent):
CORE-006 -> 001A -> 001B -> 001C -> 001D [-> LNX-001D1] -> 001E -> 001F
  -> 001G -> 001H -> 001I -> MAC-001 / LNX-001 / WIN-001

Joins:
MAC-001 + LNX-001 + WIN-001 -> DESK-001
DESK-001 -> HARD-001
DESK-001 -> each host 002A -> ... -> 002F -> platform 002 aggregate
  (002B also needs CORE-005D; 002C also needs CORE-005B, CORE-005B2, CORE-005C)
MAC-003A -> MAC-003B -> CORE-007 -> MAC-003; MAC-003A -> MAC-003C -> MAC-003D -> MAC-003
MAC-003E -> MAC-003G; MAC-003F -> MAC-003G -> MAC-003
WIN-003A -> WIN-003B -> WIN-003C -> WIN-003D -> WIN-003E -> WIN-003F -> WIN-003G -> WIN-003I -> WIN-003H -> WIN-003
WIN-003J/K/L/M/N -> WIN-003O -> WIN-003
LNX-003A -> LNX-003B -> LNX-003C -> LNX-003E -> LNX-003F -> LNX-003
LNX-003B -> LNX-003D -> LNX-003
LNX-003G -> LNX-003I; LNX-003H -> LNX-003I; CORE-008 -> LNX-003I -> LNX-003
MAC-003 + WIN-003 + LNX-003 -> DESK-002
HARD-001 + all platform 002 aggregates -> DESK-002 -> DESK-003A..M -> DESK-003
DESK-002 -> IOS-001 -> IOS-002
DESK-002 -> ADV-001/ADV-003/ADV-004/ADV-006
DESK-002 -> ADV-005 -> ADV-002
```

Live state in `project.yaml` matches these chains: every open task has one
open predecessor, except the DESK-001 and DESK-002 joins. The catalog in
[Implementation-Plan.md](docs/Implementation-Plan.md) defines each child's
scope. The platform 002 children are created in state at DESK-001 closeout.
