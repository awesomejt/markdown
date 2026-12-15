# Project Memory

Durable, concise context for future humans and agents. Detailed research and
design belong in `docs/` or `agents/`; runtime transcripts do not belong here.
Run logs, per-phase status notes and superseded handoffs are in
[the memory archive](agents/Memory-Archive.md). It is history, not a required
read.

## Current posture

- WIN-003O and the WIN-003 aggregate are complete under D-029 in
  [PR #129](https://github.com/awesomejt/markdown/pull/129). D-040 accepts
  the Windows MVP presentation and pacing proxies and defers 5 MiB startup
  and intermittent 1 MiB restored-session misses to DESK-003K. D-041 accepts
  the measured Windows memory residue for MVP and tracks it in DESK-003M.
  Physical display measurement is DESK-003L. All three depend on DESK-002.
  [Windows evidence](docs/Windows-Release-Evidence.md#win-003-aggregate-closeout).
  No Windows task is dependency-ready. The next valid tasks require macOS
  (MAC-003E/F) or Linux (LNX-003H).

- WIN-003N (owner Windows manual release checklist) is complete on 2026-12-14
  against installed `Markdown-0.1.0-6aea45a6b843-dirty-windows-x64.zip`
  ([results](docs/Windows-Release-Evidence.md#win-003n--owner-manual-release-checklist)).
  Window controls, About dialog, mixed-DPI 100%/150% moves (CAP-14), and core
  keyboard/menu flows passed. Owner decision **D-039** defers manual
  screen-reader passes (Narrator/VoiceOver/Orca) and clean second-machine /
  Sandbox / quarantined Gatekeeper install checks to post-MVP across all three
  desktop OSes (automated UIA/VoiceOver/AT-SPI checks stay in CI). Manual
  findings and requested post-MVP features are queued after `DESK-002` as
  `DESK-003A`–`DESK-003J` (icons, Windows NAS/UNC, DPI-aware dialog sizing,
  workspace sidebar sync, Windows Dark theme background/title bar, zoom
  shortcuts + stray `Ctrl+O` tooltip, bottom status bar + transient notices,
  code-block Copy button, tabs/split/tear-out, Find focus theft + debounce +
  Escape deselect) and `ADV-006` (direct Markdown URLs + companion server).
- WIN-003M and CORE-009 (`serde_json` 1.0.157) are complete under D-029 in
  [PR #126](https://github.com/awesomejt/markdown/pull/126) (Grok review 2 at
  `9fea0a9`: 0 blockers, 0 concerns, 2 nits recorded for later: give the
  pointer-arrival timeout a specific routing message; note that CORE-009 also
  refreshed the stale fuzz lock's `sha2-asm` closure). One `macos-native`
  relaunch reading-position failure on unchanged macOS code passed on rerun;
  watch for recurrence. On 2026-12-14 the scroll probe's pointer moved to real
  `SendInput` routing with proven `PointerMoved` delivery (`6b47bb4`) after a
  zero-delivery wheel failure; with exclusive desktop input all 30 page/wheel
  measurements then passed. Full Debug/Release/installed-artifact checks and
  48 Python measure tests pass. Independent review found and fixed the DWM packed
  structure size (292 bytes, not 320); the prior unavailable-DWM claim was
  incorrect. Current reports verify received wheel events and reject bad
  DWM evidence. Callback medians are near 16.7 ms; 5 MiB has 9 gaps over
  33.3 ms, max 37.31 ms. Physical pacing and residual disposition remain
  WIN-003N/O. See [results](docs/Windows-Release-Evidence.md#win-003m-results).
- WIN-003 remaining release evidence is split (2026-12-03, `patch/` PR) in
  [Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md), into
  WIN-003J to N, then WIN-003O (residual disposition), then WIN-003. The
  agent shell is not elevated and Windows Sandbox is absent, so a system-wide
  cold series and a clean-machine install need the owner (WIN-003N). Next on
  Windows: WIN-003N (owner), then WIN-003O. No D-016 target is waived; no platform switch is
  needed.
- WIN-003L is complete under D-029 in [PR #125](https://github.com/awesomejt/markdown/pull/125)
  (Grok review 1 at `ea74967`: 0 blockers, 0 concerns, 2 nits, both fixed at
  `c626c7a`). It adds `measure.py window-memory`, which found that every closed window
  was retained with its document and rows. `DispatcherQueueTimer` and
  `Window` are not XAML reference-tracked, so a Tick/`Closed`/`Activated`
  handler that captures its owner roots it through the native delegate.
  Use `Render/WeakTimer.cs` for timers and capture-free, sender-based window
  handlers. Worker loops (file thread, core worker) run each item in a
  non-inlined frame so a waiting loop does not hold the last job's window.
  `check.py` fails if a closed window, reader or loader survives.
  After the fix, private bytes plateau (prose 5 MiB 173.4 MiB at 80 cycles).
  About 2 KiB of GC heap and 2 handles (WinUI's own) per closed window
  remain. The proposed budget awaits the owner in WIN-003O.
- WIN-003K is complete under D-029 in [PR #124](https://github.com/awesomejt/markdown/pull/124)
  (Grok review 1 at `6b3cfc5`: 0 blockers, 0 concerns, 1 nit; the nit is
  addressed at `da8979d`). `measure.py restore-launch(-trace)` seeds an
  isolated restoration file (`restore-seed`, start/deep) and relaunches with no
  document argument to the saved top row. 1 MiB profiles are within 400 ms
  (max 340.82 ms); prose 5 MiB misses (~731–764 ms medians), as
  `external-launch` does, so no restore prefetch was opened. Restoration starts
  after window activation (~105 ms). Fixed: `RenderPlan.PositionAtSourceOffset`
  mapped offsets in text nodes split across fragments to the node's first
  fragment (long-line restore 1844 → 1793). WIN-003J (PR #123): application-cold
  `external-launch` is within 700 ms at 1 MiB but misses prose 5 MiB (max
  729.59 ms). Run checks on this host with `.build/feasibility-venv` Python,
  SDK 10.0.403 and vswhere's VS Installer directory on PATH for a direct
  `dotnet publish`; run `tools/check.py common` from PowerShell, where `npm` is
  on PATH.

- WIN-003G and WIN-003I ([PR #119](https://github.com/awesomejt/markdown/pull/119))
  are complete by owner approval (2026-12-02 for code `2c5debf`; re-approval
  on 2026-12-03 for the combined PR). WIN-003G pins SDK 10.0.403 at the
  repository root for the CVE-2026-111497 Native AOT packs (10.0.14). It is
  installed locally in `.build/dotnet`; prepend that directory to PowerShell
  `PATH` on this host (the system SDK is still 10.0.402). WIN-003I found that
  `DocumentLoader.RefreshExternal` republished the previous document (or none)
  when it cancelled a Reload/Open the core had already accepted. That caused
  3 of 5 hosted smoke failures. A superseding refresh now always reloads with
  `copyUnchanged`. A deterministic document test covers it. Smoke failures
  report loader state, and steps 4-6 check content and generation order.
  Three consecutive hosted Windows runs pass. D-038 (TOOL-004, PR #120):
  multiple atomic commits per branch are encouraged, task PRs use standard
  merge commits, and app READMEs are CI prose. No release gap is waived.
- WIN-003F (PR #118) is complete by direct owner approval of `f087b5f`
  under the supplied Claude review while Grok's quota was exhausted. This
  is an explicit PR-specific approval, not a claimed D-029 Grok review.
  Reading anchors choose the nearest visible fragment boundary; pure tests
  cover clipped headings, tall tails, ties and invalid geometry. Detached
  smoke visuals retry within the existing bound. Actual-viewport relaunch
  checks exposed and fixed item layout while the reader was collapsed and
  redundant same-scale row rebinding. Debug/Release pass 22 core, 23 document
  and 25 render tests; nine local and nine hosted smokes, full-profile probes,
  installed artifact and 15 extra Debug + 15 Release relaunch pairs pass.
  Code CI run 47027516901 is green. WIN-003H adds intra-row retention.
  No D-016 or
  manual/memory/display/clean-machine release gap is waived. No platform
  switch is needed.
- WIN-003D (PR #116) is closed under D-029 (Grok review 1: 0/0/1; the nit
  was fixed at `60f8142`). Activation to root `Loaded`
  (~141 ms) is WinUI first-window bring-up: the UI thread uses ~22 ms CPU
  while the process uses ~185 ms, an empty-`Grid` window keeps the gap, and
  the dispatcher does not run queued work meanwhile. Window construction
  (~54 ms) is UI-thread CPU (our control initializers ~16 ms, `Window` base
  ~20 ms). Production external input already loaded during that wait; the
  `window-launch` proxy (open on `Loaded`) charged it to every load. The
  primary instance now starts loading its first local document input right
  after core validation (`StartupOpen`: loader plus watcher armed before the
  read); the first window adopts it, skips activation refreshes (which would
  cancel it) until it settles, and replays an early change. New `external-launch(-trace)`
  probes and per-mark UI/process CPU. Paired production-path medians: prose
  1 MiB 352.41 → 321.75 ms, 5 MiB 715.81 → 611.87, long lines 302.78 →
  288.02; the `window-launch` proxy is unchanged (~407 / 821 / 319). 5 MiB
  still misses D-016 400 ms, and which probe is the warm-launch release
  evidence is for WIN-003 with the owner (not waived). Restored sessions
  are not prefetched. WIN-003C cut render-plan GC (5 MiB plan stage 214 →
  141 ms). Cold/manual/memory/display and clean-machine release gaps remain
  unwaived.
- WIN-003E (PR #117) is closed under D-029 (Grok review 1: 0/0/2, nits fixed).
  The Debug Native AOT window stall was a GC self-deadlock: the reference-tracker
  GC callout ran `FindReferenceTargetsCallback`'s lazy cctor, which allocated
  inside that GC. Release escapes because ILC `-O` implies `--preinitstatics`;
  the csproj now passes it for unoptimized builds, and all builds probe full
  profiles. The full-profile Debug window probes are the regression guard if
  an ILC bump stops preinitializing that type. An upstream dotnet/runtime
  issue was not filed (external communication; owner's call). `cdb` x64 is
  installed on the Windows host (Windows SDK Debugging Tools).

- Linux release evidence (LNX-003) is split into LNX-003A–G (done),
  CORE-008 (done), LNX-003H (owner manual, Orca, CAP-14 checklist) and
  LNX-003I (residual disposition) before LNX-003. CORE-008 (PR #112, closed
  under D-029) makes the snapshot anchor index resolve dense `n{i}` node IDs
  arithmetically: model validation's density result is kept on both validated
  `Document` types (private, never serialized), and `Builder::add` writes IDs
  without `format!`. Prose 5 MiB, paired medians: first index build 138 → 30 ms,
  `core-probe` parse 262.75 → 251.50 ms, relaunch 729.79 → 646.82 ms (index
  no longer gates the worker), launch 636.54 → 626.63 ms (within noise). Both
  still miss D-016 400 ms, which is not waived. `core_callback` (~287–290 ms)
  remains the largest interval, spread across validation, text/autolink work
  and allocation; native SHA-256 uses SHA-NI (~2.7 ms) and is not a
  contributor on x86-64. Application-cold (LNX-003G) was not re-measured. One
  unexplained 1,318 ms cold sample is kept for LNX-003I. LNX-003I waits on
  the owner's LNX-003H. See [Linux release evidence](docs/Linux-Release-Evidence.md)
  and the [Linux investigation](docs/Linux-Launch-Investigation.md).

- DESK-002 requires MAC-003, WIN-003 and LNX-003 for unwaived release evidence
  and budget gaps. MAC-003A–D closed on Mac through PR #101. CORE-007 closed
  in PR #102: 5 MiB `core_parse_ms` 103.63 / `core_encode_ms` 11.28 (was
  186.61 / 46.53) via dense ID resolution, trusted fingerprint skip, and
  Apple-only sha2 asm; D-016 unwaived. MAC-003 split into MAC-003E (cold
  launch) and MAC-003F (manual checklist) in parallel into MAC-003G (residual
  D-016 / display disposition); evidence package in
  [macOS-Release-Evidence.md](docs/macOS-Release-Evidence.md). Next on Mac:
  MAC-003E (owner `sudo purge`) or MAC-003F (owner manual checks).
- MAC-002 functional aggregate (PR #96) is complete under owner decision
  D-037. Native/common checks passed; Grok follow-up at `100dc94` was clean.
  Warm launch misses, cold launch and manual checks remain open for DESK-002.
  See [macOS MVP acceptance](docs/macOS-MVP-Acceptance.md) and HANDOFF.md.
  Its remaining release evidence is now tracked before DESK-002 as above.
- WIN-002 (PR #95) functional aggregate is closed under the owner's 2026-11-16
  decision to carry explicit gaps to DESK-002 (D-036). Fresh Debug, Release
  and installed Release pass 22 core, 22 document and 23 render tests each,
  native/artifact checks and common checks at source `968e755`. Prose warm
  launch misses, cold/manual evidence and whole-window memory remain open;
  no target is waived. See [Windows MVP acceptance](docs/Windows-MVP-Acceptance.md).
  MAC-002, HARD-001 and LNX-002 are complete; platform release evidence
  remains before DESK-002.
- WIN-001A (PR #53) delivers the
  [Windows shell](apps/windows/README.md) in C# Native AOT/WinUI with native
  New Window/Close/Exit commands, locally deployed App SDK and Debug/Release
  smoke checks.
- WIN-001B (PR #54) adds `apps/windows/tools/package_core.py`
  (`build/windows/core-package/<debug|release>/` with the model-v2
  `markdown_ffi.dll`, import library, header, license, manifest, PE32+ export
  audit of the exact 24 `md_` symbols, and `--remap-path-prefix` / `/PDBALTPATH`
  path-leak checks), the UI-free C# Native AOT adapter under `apps/windows/Core/`
  (5 MiB source, 500k nodes, 1M events, 16 MiB text, 128 MiB copied payload;
  one shared process-wide `markdown-core` worker thread, two process-wide admitted
  parses, prompt queued cancellation and non-blocking `CloseThen`/`Dispose`), 17 consumer tests
  in Debug/Release, relocated Release smoke/probe and required MSVC `cl.exe` C
  smoke (`MD_REQUIRE_C_SMOKE=1` on all three OSes). Release 5 MiB prose: median
  parse 528.5 ms, encode 169.0 ms, copy 18.2 ms (47.77 MiB copied); retained
  working set after 20 sessions is flat at 51.6–52.5 MiB (GC heap 5.13 MiB,
  handles 0,0,0); dense `*a` peaks at 796.9 MiB (8 MiB default) and 502.9 MiB
  (5 MiB host). Grok review 1 at `11aecab` had 0 blockers, 3 concerns and 2 nits;
  all 5 findings were fixed at `059d18c`, threads resolved, and all-host CI run
  41375068539 is green. D-029 approves closeout/merge. See
  [Windows-Core-Integration.md](docs/Windows-Core-Integration.md).
- WIN-001C (PR #55) adds the Windows document capability and loading layer under
  `apps/windows/Document/` (`DocumentAccess.cs`, `DocumentLoader.cs`,
  `DocumentPicker.cs`): native Win32 `GetOpenFileNameW` picker (`File > Open…`,
  `Ctrl+O`), `File > Reload` (`Ctrl+R`), per-user file-association template
  `apps/windows/resources/io.github.awesomejt.markdown.reg.in` (`.md`,
  `.markdown`, `.mdown`, `.mkd`, `.txt`) with primary-instance mutex and
  current-user named-pipe forwarding, path-free `DocumentCapability` with explicit
  `Revoke()`, NTFS ACL withdrawal (`AccessRevoked`), volume-detachment promotion
  (`VolumeUnavailable`), device/non-regular/remote-handle rejection
  (`GetFileType`, `GetFileInformationByHandle`, `GetFinalPathNameByHandleW`),
  64 KiB chunked bounded reads, and serial-tagged `DocumentLoader` cancellation
  with off-thread `Busy` admission retries. Debug, Release, and relocated Release
  each pass 17 core tests, 12 document tests, shell/picker/reload smoke, and
  4-delivery multi-process association check (`apps/windows/tools/check_association.py`).
  Grok review 1 at `3915231` had 0 blockers, 4 concerns and 1 nit; all 5 findings
  were fixed at `60f0970` and all 5 threads resolved.
- WIN-001D (PR #56) delivers the native WinUI 3 virtualized presentation and outline
  navigation view in C# Native AOT linked against the model-v2 core package
  (`apps/windows/Render/`: `RenderPlan.cs`, `IndexList.cs`, `RowItem.cs`,
  `ReaderControl.cs`, `ErrorBanner` InfoBar, within-fragment selection,
  UIA heading level automation properties, 9 `--render-tests` unit tests, and
  extended native smoke). Grok review 1 at `8db9048` reported 0 Blockers, 5 Concerns,
  3 Nits; all findings were addressed at `046178b`, all review threads resolved, and
  fixed-head CI run 41394098208 passed all checks under D-029. WIN-001E is merged.
- WIN-001E (PR #57) delivers Windows native tables (tab-separated cell rows for native TSV clipboard
  copying, monospace font, header bold styling, zebra striping, and border separators), task list
  checkbox markers (`[x]` -> checked `☑`, `[ ]` -> unchecked `☐`) with accent styling and accessible
  UIA labels, and strict folder-contained image resource policy (`DocumentResources.cs`) with raster-only
  format validation (PNG, JPEG, GIF, BMP, WebP), dimension and 32 MP bomb caps, 2048px side cap,
  128 MiB memory budget, off-thread decoding, and per-`ReaderControl` `BitmapImage` surface caching
  (`ImageSourceCache.cs`). Grok review 1 at `4dd0922` reported 1 Blocker, 5 Concerns, 3 Nits; all findings
  were addressed at `fad0ab7`, and follow-up Grok review 2 at `fad0ab7` reported 0 Blockers, 0 Concerns,
  3 Nits (approval under D-029). Minor review nits addressed in `8c4f500`. WIN-001F is merged.
- WIN-001F (PR #58) delivers Windows native document find (`md_snapshot_find` C ABI
  binding, core find integration, UTF-8 to UTF-16 match mapping across fragments and runs,
  FindBar UI with match cycling, status text, and `TextHighlighter` highlights), discrete
  text scaling across 9 steps with scroll retention and keyboard shortcuts (`Ctrl++`/`Ctrl--`/`Ctrl+0`),
  theme switching (System, Light, Dark), and persistent settings via `LocalSettingsPreferenceStore`
  using `%LOCALAPPDATA%` JSON storage. Grok review 1 at `b6070ad` reported 0 Blockers, 5 Concerns, 2 Nits;
  follow-up review 2 at `292e868` reported 0 Blockers, 1 Concern, 2 Nits; follow-up review 3 at `2fcac41`
  reported 0 Blockers, 0 Concerns, 0 Nits (clean approval under D-029). All checks in CI run 41487555337
  passed.
- WIN-001G delivers Windows large-document layout, global multi-fragment
  selection across virtualized rows (`DocumentPosition`, `DocumentSelection`,
  `ReaderControl`), pointer drag selection with edge auto-scrolling, keyboard selection
  extension (Shift+arrows, Shift+Home/End, Escape), Select All (`Ctrl+A`), dual-format
  native Win32 clipboard copy (`CF_UNICODETEXT` plain text with block/table separators and
  registered `"text/markdown"` UTF-8 source bytes, `NativeClipboard.cs`), UIA accessibility
  single-reading fix (`AutomationProperties.SetName(this, ShownText)` on container for focused item
  `ItemType`, `PositionInSet`, and child `TextBlock` heading levels, resolving the Narrator
  double-reading defect), and independent selection vs find text highlighters. Automated
  pipeline measurements (`apps/windows/tools/measure.py`) confirm: 1 MiB prose median
  170.19ms and 1 MiB long lines 22.56ms (both within 400ms target);
  outline target resolution 0.03ms (budget 150ms); copy slice 7.47ms and clipboard write 1.37ms
  for 1 MiB prose (< 10ms total); repeated 5x load/close cycles confirm full memory reclamation
  (RSS drops back to baseline ~19.1 MiB).
- WIN-001H (PR #60) delivers Windows external file watching (`FileSystemWatcher` / `ReadDirectoryChangesW`
  with 100ms debouncing, parent-directory fallback with separator-aware `IsSubpathOrEqual` filtering, burst coalescing, and error recovery),
  external change detection (`CoreSession.ExternalChange` with `copyUnchanged: false` background check),
  anchor preservation and resolution (`CoreSnapshot` wrapping `md_snapshot` with deterministic non-blocking
  worker release), reading position retention across edits and reloads (`ReadingPosition`, `SavedPosition`),
  window state persistence across restarts (`RestorationStore` saving file path, base64 anchors, text scale,
  and outline visibility to `%LOCALAPPDATA%\MarkdownReader\restoration.json`), deletion recovery (retaining
  stale view with warning banner, tracking file recreation), and automated two-phase relaunch verification
  (`--relaunch-check prepare`/`verify`). Automated refresh benchmark measurements (`apps/windows/tools/measure.py refresh --count 5`):
  1 MiB prose median 166.25ms (`kept_place: true`), 1 MiB long lines median 24.63ms
  (`kept_place: true`), 5 MiB prose median 1011.11ms (`kept_place: true`). Grok reviews 1-4 on PR #60:
  review 4 at `6ba3649` reported 0 Blockers, 0 Concerns, 0 Nits (clean approval under D-029).
- WIN-001I (PR #61) delivers the Windows unsigned local development artifact
  (`build/windows/artifacts/Markdown-0.1.0-<commit>-windows-x64.zip`), complete license
  inventory (`Licenses/inventory.json` for 42 linked Rust packages and 19 locked NuGet platform packages)
  and third-party notices (`Licenses/THIRD-PARTY-NOTICES.txt`), build record (`BuildInfo.json`),
  and zero build-machine path leaks via `/PDBALTPATH:Markdown.Windows.pdb`. Relocated extraction
  and launch verification outside the checkout passed all 20 core consumer tests, 14 document tests,
  20 render tests, 13-stage Native AOT smoke, file association check, two-phase relaunch restoration,
  and relocated core probe with 0 leaked handles. Full walking skeleton acceptance across WIN-001A
  through WIN-001I is documented in `docs/Windows-Skeleton-Acceptance.md`. Grok reviews 1 and 2:
  review 2 at `d57dc8f` reported 0 Blockers, 0 Concerns, 0 Nits (clean approval under D-029).
- WIN-001 (PR #62) closes the Windows single-document walking skeleton aggregate
  milestone on already-merged evidence across WIN-001A through WIN-001I (PRs #53 to #61).
  C# Native AOT with WinUI 3 and Windows App SDK 2.5.1 is the accepted Windows desktop host
  (D-017), without general-purpose WebViews or CoreCLR. Fresh native checks (`apps/windows/tools/check.py`)
  passed at `develop` head `5aeed91` across all suites (20 core consumer tests, 14 document
  tests, 20 render tests, Native AOT WinUI smoke, association checks, two-phase relaunch
  restoration, license inventory for 42 Rust + 19 NuGet packages, and relocated development
  artifact verification outside checkout with 0 leaked handles). Full walking skeleton
  acceptance is documented in `docs/Windows-Skeleton-Acceptance.md`. The Windows skeleton
  milestone review (D-030) is next on Windows, and LNX-001D1 is eligible on Linux.
- WIN-002B (PR #90) delivers the Windows native workspace browser and keyboard-accessible
  navigation (`CoreWorkspace` binding `md_workspace_classify_path`, bounded off-main
  `WorkspaceTree` enumeration at 100,000 entries / 256 levels skipping reparse points and
  deferring hidden subdirectories, virtualized `WorkspaceSidebar` with `All` / `.*` / `↻` / `×`
  controls, `⚠` invisible-character flag, UIA `Level` / `PositionInSet` / `SizeOfSet`,
  `Left` / `Right` / `Enter` / `Space` navigation, and `Ctrl+B` sidebar toggle).
  Debug/Release/relocated Release pass 21 core, 19 document, 20 render tests, Native AOT
  smoke, association, relaunch, and probe (`0` leaked handles). Hosted CI run `43816370744`
  passed all checks. Grok review 1 at `87d874a` had 0 Blockers, 2 Concerns, 1 Nit (approved
  under D-029; all 3 fixed in `39d2ad5..082b693`).
- WIN-002C (PR #91) delivers the Windows native workspace search UI over CORE-005B/B2/C
  primitives (`CoreWorkspace.FindNames`/`ContentAdmit`/`ContentSearch` with UTF-8→UTF-16
  snippet match mapping and anchor extraction, bounded cancellable `WorkspaceSearch`/
  `WorkspaceSearchRunner` over `FolderCapability` and `WorkspaceTree`, virtualized
  `WorkspaceSearchPanel` with `Files`/`Search` mode toggle, `Match Case`/`Whole Words`/
  `Include Hidden`/`Stop` controls, 180 ms debounced query input, highlighted snippets,
  `⚠` invisible-character flag, `Edit > Find in Workspace…` `Ctrl+Shift+F`, and source-hash/
  anchor result navigation). Debug/Release/relocated Release pass 22 core, 20 document,
  20 render tests, Native AOT smoke, association, relaunch, and probe (`0` leaked handles).
  Grok review 1 at `a671189` had 0 Blockers, 2 Concerns, 1 Nit (approved under D-029; all 3
  fixed in `d78cd3e`).
- WIN-002D (PR #92) delivers Windows persistent native preferences/settings: versioned
  `preferences.json` schema v2 (`apps/windows/ReaderPreferences.cs`: `showOutlineByDefault`,
  `restoreSessionOnLaunch`, automatic v1→v2 migration on load with text-scale snapping and
  malformed-field fallback, lossless future-version and unknown-field preservation via
  `WriteRawValue`, `MARKDOWN_PREFERENCES_PATH` isolation), expanded `SettingsWindow`
  (`apps/windows/SettingsWindow.cs`: outline default, session restoration, `Reset to Defaults`,
  `_isRefreshing` guard), outline-default and session-restoration gating in
  `ReaderApp`/`ReaderWindow`/`ReaderControl`, and unit/smoke/two-phase `--relaunch-check`
  v1→v2 migration verification. Debug/Release/relocated Release pass 22 core, 20 document,
  21 render tests, Native AOT smoke, association, relaunch, and probe (`0` leaked handles).
  Grok review 1 at `2330d92` had 0 Blockers, 0 Concerns, 2 Nits (approved under D-029; both
  fixed in `48cd581`).
- WIN-002E (PR #93) delivers Windows workspace change watching (`apps/windows/Document/WorkspaceWatcher.cs`:
  recursive root `FileSystemWatcher` with 64 KiB buffer for structural `Created`/`Deleted`/`Renamed`
  events plus parent-directory watcher for root deletion/rename, 150 ms debounce, 1,000 ms max coalesce,
  in-flight enumeration gating via `NotifyRefreshCompleted`, and automatic access-loss detection into
  inline `ErrorBanner` recovery), schema v2 workspace/session restoration (`apps/windows/Restoration.cs`:
  `workspace_path`, `workspace_sidebar_visible`, `expanded_paths`, `show_all_files`, `show_hidden`,
  v1 back-compat, per-segment `IsSafeRelativePath` validation), `WorkspaceSidebar` selection/expansion
  preservation across background refreshes, and `RelaunchCheck` workspace verification.
  Debug/Release/relocated Release pass 22 core, 22 document, 22 render tests, Native AOT smoke,
  association, relaunch, and probe (`0` leaked handles). Grok review 1 at `1080409` had 0 Blockers,
  1 Concern, 2 Nits (approved under D-029; all 3 fixed in `aa9f98e`).
  WIN-002E-FIX corrects the premature closeout and stabilizes smoke-only worker,
  layout and shutdown synchronization, with stage output on timeout. Recovery source
  `42573ab` passed native Debug/Release/relocated suites, 100 Debug + 20 Release
  smokes, common checks and hosted CI run `44008960954` (attempt 2; an
  intermittent hosted smoke hang remains a risk to investigate in WIN-002F). D-029 approval applies
  through the minor-test-follow-up exemption. WIN-002F is next on Windows.
- Phase: `desktop-apps`; the portable-core shared track is complete through
  CORE-006 (GATE-001 approved, D-018). Native chains are now eligible (D-027).
- Product: local-first, read-only native Markdown reader. Windows, macOS and
  Linux desktop apps come first; iOS and iPadOS follow once the desktop
  contracts are stable.
- Organization: one native monorepo (D-004) with independent native UIs,
  shared specs, fixtures and benchmarks, and a Rust/pulldown-cmark core behind
  a hand-written C ABI (D-008, D-009). Source is Apache-2.0 (D-019).
- Merged shared core (PRs #1 to #13): CORE-001A, CORE-002A (model v1),
  CORE-003A and CORE-003B1 to B4 with B2F (parsing, front matter, opt-in model
  v2 with URI targets, extensions, conformance and budgets), CORE-004A
  (sessions), CORE-005A/A2 and CORE-005B/B2 (find, reading stats and
  workspace search, with C ABI) and CORE-006A (C ABI facade). The CORE-003B
  aggregate is closed.
- Three shared-core reviews ([docs/reviews/](docs/reviews/README.md), PR #16)
  found no correctness, memory-safety or file-access defect. The owner
  accepted D-025 (native 001B packages build `model-v2` and request v2; v1
  stays the Rust default), D-026 (the CORE-FIX phase) and D-027 (one linear
  shared track, then one independent chain per host from CORE-006).
- CORE-FIX (DOC-001, CORE-002B, TOOL-002, CORE-003C, TOOL-003, CORE-003D,
  CORE-005C, CORE-005D, CORE-003E; PRs #17 to #27, D-028 to D-032) is merged
  into `main` through the first milestone review, PR #28, tagged
  `m-core-fix`. Its three reviews (Claude, Grok, Codex) found no blocking
  defect. CORE-003F merged in PR #32 (D-034 amends D-032). The CORE-001
  through CORE-006 aggregates closed in PRs #33 to #38; their acceptance
  evidence is linked from [HANDOFF.md](HANDOFF.md). CORE-005 pinned existing
  reference-syntax differences between the v1 workspace index and v2 find.
  CORE-006 documented the ABI v1 zero content-budget change from 8 to 2 MiB
  and passed fresh all-feature release CI on all three OSes. Native packages
  remain platform 001B work; each 001B sets a session memory bound. The next
  Mac step is the macOS skeleton milestone review (MAC-001 closed, PR #48). `main` now requires the
  `Checks / complete` status (M4, 2026-10-29). See [HANDOFF.md](HANDOFF.md) and
  [TODO.md](TODO.md#core-fix-milestone-follow-ups). HARD-001 sits between
  DESK-001 and DESK-002.
- MAC-001A/B (PRs #39/#40) provide the AppKit shell and matching local
  model-v2 static package/Swift owned-value adapter, required debug/release
  consumer CI and explicit per-call bounds: source 5 MiB, nodes 500k, events
  1M, text 16 MiB, copied payload 128 MiB; one worker/two admitted calls.
  Queued cancellation promptly clears owned input/admission; concurrent close
  awaits shared worker cleanup. Bundle ID: `io.github.awesomejt.markdown`.
  [Measurements](docs/macOS-Core-Integration.md) leave repeated-load RSS open
  for MAC-001G before skeleton acceptance.
- MAC-001C (PR #41) adds the Foundation-only `MarkdownDocument` target. It
  covers Open…/Reload, Launch Services delivery with a Viewer/Alternate
  Markdown document type, path-free typed errors (revoked and disk-unavailable
  are distinguished), serial coordinated bounded reads and a per-window
  newest-request-only loader that records failed reads in the core session.
  `NSFileCoordinator` blocks opening a FIFO, so non-regular items are rejected
  before coordination. Not sandboxed.
- MAC-001D (PR #42) adds the `MarkdownRender` target: an off-main renderer
  from the owned v2 snapshot to one attributed string and heading map, shown
  in one read-only TextKit 2 `NSTextView` (never touch `layoutManager`), with
  an outline sidebar and fragment/external link navigation. Only fragment and
  core-external http/https/mailto links get a `.link`. Decode fragments with
  `url.fragment(percentEncoded: false)`, because anchors keep non-ASCII
  letters.
- MAC-001E (PR #43): TextKit 2 stacks `NSTextTable` cells, so tables are one
  paragraph per row with measured, aligned tab stops and a `TableRowFragment`
  (text-layout-manager delegate) drawing the grid. Copy gives TSV. Relative
  images go through `DocumentResources`, which keeps them in the document's
  folder (`realpath` containment, `O_NOFOLLOW_ANY`, regular raster files up
  to 16 MiB, no SVG; it resolves off-main). They decode off-main through
  ImageIO: 32 Mi source pixels, 2,048 px retained side, 128 images and
  128 MiB retained per document. Remote and denied images never reach the
  loader. Share decoded `CGImage`s, never `NSImage`s: alt text is set on each
  `NSImage`.
- MAC-001F (PR #44): find calls `md_snapshot_find` on the core worker over
  `md_session_current`, refusing any generation but the one on screen
  (`CoreError.superseded`). The renderer records each node's display-text
  range, so core segments map exactly to TextKit ranges. Highlight with TextKit
  2 rendering attributes added eagerly (about 26 ms for 10,000 matches): the
  `renderingAttributesValidator` is not re-run for laid-out fragments by
  invalidation. While the find field has focus, don't select the current
  match; the inactive selection paints over it. Text size re-renders at a
  `scale` (75–250%). Settings live in user defaults; the smoke uses
  `MemoryPreferenceStore`, because deleting a suite domain races Quit and
  leaves a plist. Never put the reading surface in an `NSStackView`: hidden
  views detach and lose their frame.
- MAC-001G (PR #45): on macOS 27, a `realloc` that grows a block in the large
  range leaks dirty "Malloc Large (empty)" regions. `markdown-ffi` has a
  macOS-only global allocator that copies reallocations of 1 MiB and more.
  Measure memory with `phys_footprint`, not RSS. TextKit 2 pitfalls: replacing
  a long text in place takes seconds (clear the view first); a paragraph is
  laid out whole (the renderer bounds them); `writablePasteboardTypes` scans
  long selections (~1 s at 5 MiB) and uses legacy type names; and
  `accessibilityLine(for:)` lays out all earlier text. Named pasteboards don't
  send `pasteboardChangedOwner`, so track `changeCount`. A code-built `NSWindow`
  in tests needs `isReleasedWhenClosed = false`. Measure with
  `apps/macos/tools/measure.py`; open budgets are in TODO.md.
- MAC-001H (PR #46): a kqueue vnode watcher (`O_EVTONLY`, re-armed on the
  path after a rename/delete, falling back to the folder) plus a stat on
  window activation feed `md_session_external_change`; refreshes keep the
  shown revision until the new one is ready. `CoreDocument` owns its
  snapshot handle, so positions are anchored in the old snapshot and
  resolved in the new one; keep that in mind for handle-count checks
  (release is async on the worker). Restoration uses AppKit with a cached
  bookmark; `-NSQuitAlwaysKeepsWindows YES` makes a scripted quit keep
  windows. `Data.range(of:)` indexes its argument from zero: never pass a
  slice.
- MAC-001I (PR #47): `apps/macos/tools/artifact.py` zips a `strip -S` copy
  of the release app (strip reapplies the linker ad hoc signature) and
  verifies it extracted outside the checkout, launched directly and through
  Launch Services. `open -a` registers the temporary copy, so unregister it
  with `lsregister -u`. Every bundle carries `Resources/Licenses` from
  `licenses.py` (44 linked packages after CORE-007, a safe superset). The core builds with
  `--remap-path-prefix` for the checkout and CARGO_HOME. Skeleton
  acceptance: [docs/macOS-Skeleton-Acceptance.md](docs/macOS-Skeleton-Acceptance.md).
- MAC-001 aggregate (PR #48) closed on that page with fresh native checks at
  `96d8aea`. The skeleton is AppKit throughout, Settings included; SwiftUI
  stays allowed for later shell surfaces (D-010). No Mac task is eligible
  until DESK-001; the macOS skeleton milestone review (D-030) is next here.
- LNX-001A (PR #49): the [GTK 4 shell](apps/linux/README.md) is Rust/gtk4
  0.11.5 without libadwaita, in its own Cargo workspace (`apps/linux`,
  own `Cargo.lock`, target `build/linux/target`), because the root policy only
  admits members under `core/`. `tools/check_dependencies.py linux` checks it;
  `target-lexicon` 0.13.5 (LLVM exception, build scripts only) is reviewed for
  that graph alone. GTK conventions: single instance over D-Bus as
  `io.github.awesomejt.markdown`, last-window close quits. Smokes run
  `NON_UNIQUE` so they never hand checks to a running reader; only smoke runs
  strip GApplication arguments. CI `linux-native` runs on `ubuntu-24.04`
  (GTK 4.14) under `dbus-run-session xvfb-run` with `GDK_BACKEND=x11`.
  gtk-rs: `WidgetExt::activate_action` and `ActionGroupExt::activate_action`
  clash on windows; read the accessible role through the `accessible-role`
  property.
- LNX-001B (PR #50): `apps/linux/tools/package_core.py` stages
  `build/linux/core-package/<debug|release>/` with the model-v2
  **cdylib** `libmarkdown_ffi.so` (exactly the 24 `md_` exports). Never link
  the Rust staticlib into the Rust host: its private `std` collides with the
  host's in the thin-LTO release link. `apps/linux/core`
  (`markdown-linux-core`, no deps, hand-written bindings) is the UI-free
  adapter; its build.rs links the package matching Cargo's `PROFILE` and sets
  an `$ORIGIN`-relative RUNPATH (the app's build.rs repeats it via
  `DEP_MARKDOWN_FFI_RUNPATH`). Host limits match macOS (5 MiB source, 500k
  nodes, 1M events, 128 MiB copy); admission (two parses) is process-wide.
  Never call blocking `close()` on the GTK main thread; use `close_then` or
  drop. Retained RSS after closing is glibc caching (`malloc_trim` returns
  it); LNX-001G should evaluate trimming. Use `cargo … --workspace` in
  `apps/linux`: the root package alone is the default member.
- LNX-001C (PR #51): native Open/Reload and desktop-entry delivery share a
  selected-file capability and bounded background dispatcher. Request serials
  suppress obsolete reads/errors/results; cancelled reads and admission retries
  release cooperatively, with two process-wide core parses. Poll GTK only during
  a load; clean up on close, application window removal and widget destruction.
  Session creation is transactional. Reload follows the selected path (including
  symlink retargeting), with no sibling authority or persisted grant. Both native
  backends pass 11 document and 15 core tests per debug/release build plus smokes.
  Grok review 1 has no high/critical finding; concerns/nits were fixed or disposed
  at `aef0cd4`. Cross-window read/admission delays and disposal threads remain
  LNX-001G follow-ups in TODO.md. Live AT-SPI inspection failed on this session's
  bus; no new screen-reader evidence is claimed. The Linux 001A–001C milestone packet
  is due under D-030; only the owner merges milestone reviews into `main`.
- LNX-001D (PR #52): a lazy GTK ListView presents bounded native text fragments
  with outline/fragment navigation and within-fragment selection. Plans prepare
  on the core worker under host request cancellation and a 128 MiB accounted
  payload bound. Text/markup is escaped, URI tokens bind to plan/row membership,
  and only core-approved fragments or canonical http/https/mailto can activate.
  Fragments are at most 512 UTF-8 bytes; global selection remains G. Long headings
  retain one Heading role, with styled Paragraph continuations. GTK 4.14 is the
  floor; local Wayland/X11 debug/release suites pass 12 loader, 8 render and
  15 core tests per build plus native smokes. Grok review 1 has no high/critical
  finding; non-serious fixes are at `27e84df`. Reload-position restoration is
  deferred to H in TODO.md. LNX-001D1 is closed under D-035 in PR #63: automated
  AT-SPI inspection verifies heading/paragraph semantics and reading order, with
  off-screen Orca structural navigation and continuous reading deferred to ADV-001.
  LNX-001E is merged. LNX-001F is merged. LNX-001G is merged. LNX-001H is merged. LNX-001I is merged. The LNX-001 aggregate is next on Linux.
- LNX-001E (PR #64): delivers Linux native tables (tab-separated cell rows for
  native TSV clipboard copying, monospace font, bold header row, table-relative
  zebra striping), read-only task list markers (`☑` / `☐`) with accent/muted
  styling and accessible text, and strict folder-contained image resource policy
  (`DocumentResources`) with raster format validation (PNG, JPEG, GIF, BMP, WebP),
  SVG/XML rejection (`UnsupportedType`), canonicalize→open TOCTOU hardening via
  `/proc/self/fd` containment re-check, 32 MP dimension bomb and 2048px side caps,
  128-image count and 128 MiB memory budget, alt-text status messages naming no
  paths, shared `Arc<[u8]>` image data reuse with bounded deduplication accounting,
  and native `gtk::Picture` rendering of decoded GDK textures with per-reader caching
  and `Undecodable` failure surfacing. Grok review 3 at `fcfc2a9` reported 0 Blockers,
  0 Concerns, 0 Nits (clean approval under D-029).
- LNX-001F (PR #65): delivers Linux native document find (`md_snapshot_find` C ABI
  binding in `apps/linux/core/src/ffi.rs`, non-blocking worker find with `FindGate`
  cancellation and buffer retry, `FindMatches`/`RenderPlan::map_matches` mapping core
  node matches into virtualized fragment runs with Pango highlights, `FindBar` GTK 4
  widget with `Ctrl+F`/`F3`/`Shift+F3` navigation, match case/whole word filters,
  and `stop-search` Escape dismissal), discrete 9-step text scaling (75%–250%,
  `Ctrl++`/`Ctrl+-`/`Ctrl+0`, per-reader scoped CSS isolation `.reader-scale-{id}`),
  theme switching (System, Light, Dark) resetting or overriding `gtk-interface-color-scheme`
  and `gtk-application-prefer-dark-theme`, and atomic persistent JSON settings under
  `$XDG_CONFIG_HOME/markdown/preferences.json` with memory mode support. Grok review 3
  at `4b72dd1` reported 0 Blockers, 0 Concerns, 1 Nit (addressed in `41978ee`, clean
  approval under D-029).
- LNX-001G (PR #66): delivers Linux native large-document layout, global
  selection and accessibility; native reader/copy, scaling and performance
  budgets. Implements global document selection model across virtualized
  fragments, continuous drag and keyboard selection with auto-scroll and
  Shift-click expansion, native dual-format GDK clipboard copy (UTF-8
  markdown / plain text via exact byte slices and fallback), AT-SPI
  accessibility tree verification with accessible descriptions and selection
  reporting, and comprehensive interaction / repeated load performance
  measurement harness (`apps/linux/tools/measure.py interaction` /
  `repeated`). Measured budgets: 1 MiB prose pipeline 89.86 ms (< 400 ms target),
  1 MiB long lines pipeline 9.20 ms (< 400 ms target), outline target
  resolution 0.01 ms, 1 MiB copy slice 4.93 ms (< 15 ms target), repeated 5x
  load/close cycles demonstrate complete glibc memory return via `malloc_trim`
  (retained RSS delta ~0.08 MiB). Grok review 3 at `63971c7` reported 0 Blockers,
  0 Concerns, 1 Nit (addressed in `apps/linux/tools/measure.py`, clean
  approval under D-029). LNX-001H is merged in PR #67. LNX-001I (local
  development artifact, licenses, relocated launch) is next on Linux.
- LNX-001H (PR #67): delivers Linux native external file refresh, anchor resolution,
  reading position restoration, and relaunch checks. Adds core snapshot anchor
  functions (`md_snapshot_anchor_at`, `md_snapshot_anchor_for_node`,
  `md_snapshot_resolve_anchor`), `CoreSnapshot` thread-safe handle with non-blocking
  drop release, and `CoreSession::external_change`. In the Linux app, implements
  external file change detection via inotify (`FileMonitor`), external refresh
  preserving reading position via node anchor or fragment percentage fallback,
  atomic JSON session restoration state stored under `$XDG_STATE_HOME/markdown/restoration.json`,
  multi-window and single-window lifecycle management (window count tracked, store
  preserved across clean shutdowns), virtualized layout transition scroll tracking
  preventing race conditions during programmatic repositioning, and comprehensive
  relaunch and refresh test suites (`apps/linux/tools/check.py`, `apps/linux/tools/measure.py refresh`).
  Clean approval under D-029 (0 Blocker, all review feedback resolved).
- **LNX-001I (PR #68)**: delivers the unsigned Linux x86-64 `.tar.gz` local development artifact
  (`apps/linux/tools/artifact.py`), 74-package linked Rust license inventory and notices
  (`apps/linux/tools/licenses.py`), strict `$ORIGIN/../lib` packaged `RUNPATH` (`apps/linux/build.rs`),
  normalized tarball metadata, relocated verification outside the checkout (ELF64, 24 `md_` exports,
  `ldd` resolution, zero build-machine path leaks, smokes, association, and scratch-XDG relaunch),
  and [Linux skeleton acceptance](docs/Linux-Skeleton-Acceptance.md). Grok review 1 at `a0e171e`
  reported 0 Blockers, 1 Concern, 2 Nits (approved under D-029); all 3 findings were fixed at `4f9b15e`.
- **LNX-001 (PR #69)**: closes the Linux single-document walking skeleton aggregate
  on already-merged evidence across LNX-001A through LNX-001I (including LNX-001D1,
  PRs #49–#52 and #63–#68). Fresh `apps/linux/tools/check.py` passed in Debug and Release
  at `develop` head `072cf41` (14 unit, 19 render, 18 core consumer tests, smokes,
  association, relaunch, release `core-probe single`, 74-package license inventory, and
  relocated tarball artifact); hosted `develop` CI run `43542760925` passed. Grok review 1
  at `1c83b79` reported 0 Blockers, 0 Concerns, 1 Nit (approved under D-029; nit fixed in
  closeout). All three desktop walking skeletons (`MAC-001`, `WIN-001`, `LNX-001`) are
  now complete; `DESK-001` (cross-desktop skeleton gate) and the D-030 milestone review
  are next.
- **LNX-002A (PR #74)**: delivers Linux persistent folder/document capability grants
  (`FolderCapability`/`FolderError` with canonical containment, `OutsideFolder` non-recoverable
  variant, and revocation propagation), persistent JSON recents store (`apps/linux/src/recents.rs`,
  capped at 10 files + 10 workspaces, deduplicated, lossless hex encoding for non-UTF-8 paths,
  off-main `gio::spawn_blocking` availability checks), `File > Open Folder…` (`Ctrl+Shift+O`),
  `Recent Items…` dialog (`Open`, `Revoke`, `Relocate…`/`Re-grant…`, `Remove`, `Clear All`),
  and inline `RecoveryBar`. Grok review 1 at `74249a2` reported 0 Blockers, 2 Concerns, 2 Nits
  (approved under D-029); all 4 findings fixed at `ce11c2d` with full Debug/Release
  `apps/linux/tools/check.py` passing. `LNX-002B` and `LNX-002D` are next on Linux.
- **LNX-002C (PR #76)**: delivers Linux native workspace search UI over CORE-005B/B2/C
  primitives (`md_workspace_find_names`, `md_workspace_content_admit`,
  `md_workspace_content_search` C ABI bindings/wrappers in `apps/linux/core`, bounded
  cancellable background `workspace-search` worker with canonical root containment, and
  virtualized GTK 4 `WorkspaceSearchPanel` with `🔍` sidebar toggle, `Ctrl+Shift+F`
  `Edit > Find in Workspace…`, `Match Case`/`Whole Words`/`Stop` controls, Pango snippet
  highlights, and source-offset/anchor result navigation). Grok review 1 at `45c3cbb`
  reported 0 Blockers, 1 Concern, 3 Nits (approved under D-029); all 4 findings fixed
  with full Debug/Release `apps/linux/tools/check.py` passing.
- **LNX-002D (PR #77)**: delivers Linux versioned preferences schema v2
  (`apps/linux/src/preferences.rs`, `show_outline_by_default`, `restore_session_on_launch`,
  automatic v1→v2 migration on load, future-version preservation on save,
  `MARKDOWN_PREFERENCES_PATH` isolation), native GTK 4 Preferences dialog
  (`apps/linux/src/preferences_dialog.rs`, `Edit > Preferences…` / `Ctrl+,` with live Theme,
  Default text size, Outline default, Session restoration toggles, and `Reset to Defaults`),
  and extended smoke + two-phase `--relaunch-check` v1→v2 migration and Dark-theme
  verification. Grok review 1 at `a2a5de8` reported 0 Blockers, 1 Concern, 1 Nit (approved
  under D-029; both findings fixed at `05765cf` with full Debug/Release
  `apps/linux/tools/check.py` passing). `LNX-002E` is next on Linux.
- **LNX-002E (PR #78)**: delivers Linux workspace change watching (`WorkspaceWatcher` in
  `apps/linux/src/document/watcher.rs` monitoring root, parent, and up to 256 subdirectories
  with 150 ms debounce / 1,000 ms max coalesce, in-flight refresh gating, and automatic
  access-loss recovery), extended `WindowRestorationState` (`apps/linux/src/restoration.rs`,
  persisting `workspace_path`, `workspace_sidebar_visible`, `workspace_expanded_paths`,
  `workspace_show_hidden`, and `workspace_markdown_only` with v1 back-compat and missing/revoked
  workspace recovery alongside documents), and precomputed lowercase sorting in
  `WorkspaceTree::enumerate`. Grok review 1 at `af7e85d` reported 0 Blockers, 2 Concerns, 2 Nits
  (approved under D-029; all 4 findings fixed at `1a69223` with full Debug/Release
  `apps/linux/tools/check.py` passing). `LNX-002F` is next on Linux.
- **LNX-002 (PR #80)**: closes the Linux basic MVP aggregate milestone on merged
  `LNX-002A`–`LNX-002F` evidence (PRs #74–#79) in
  [Linux-MVP-Acceptance.md](docs/Linux-MVP-Acceptance.md). Fresh Debug/Release
  `apps/linux/tools/check.py` (26 unit, 20 render, 20 core consumer tests, GTK
  smokes, isolated D-Bus association, two-phase relaunch, `core-probe single`,
  74-package license inventory, relocated + prefix-installed `.tar.gz`),
  `tools/check.py common` (621 local links, 83 Markdown files), and hosted
  `linux-native` CI run `43674118292` passed at `ef97cd9`. Grok review 1 at
  `223e28a` reported 0 Blockers, 0 Concerns, 2 Nits (approved under D-029; both
  nits addressed in closeout).
- **HARD-001 (PR #81)**: delivers shared release hardening ahead of `DESK-002`:
  4 coverage-guided libFuzzer targets in `core/fuzz/` (`fuzz_parser`,
  `fuzz_model_decoder`, `fuzz_ffi_session`, `fuzz_ffi_workspace`) built with
  Rust `sancov-module` coverage instrumentation and `clang -fsanitize=fuzzer,address,undefined`
  via `tools/fuzz.py` (16 s/target on Linux `x86_64`, 0 crashes/leaks), 243
  `markdown-core`/`markdown-ffi` tests passing under `-Z sanitizer=address`,
  `hostile.rs` `"nested image wikilinks"` regression guard, and
  `tools/check_advisories.py` (OSV.dev RustSec scan across `Cargo.lock`,
  `apps/linux/Cargo.lock`, and `core/fuzz/Cargo.lock` — 120 unique crates.io
  packages; `RUSTSEC-2026-0433` on `pulldown-cmark 0.13.5` dispositioned because
  `ENABLE_WIKILINKS` is off in `PARSER_OPTIONS`), wired into `tools/check.py`.
  Recorded in [Hardening-Report.md](docs/Hardening-Report.md). Grok review 1 at
  `ee01f9a` reported 0 Blockers, 1 Concern, 3 Nits (approved under D-029; all
  findings fixed at `1c34d94` with green all-host CI run `43676632520`). Next
  eligible tasks: `MAC-002A` (macOS) and `WIN-002A` (Windows).
- **MAC-002A (PR #82)**: delivers macOS per-window folder grants
  (`FolderCapability`/`FolderGrant`/`FolderError` in
  `apps/macos/Sources/MarkdownDocument/FolderAccess.swift`: realpath containment,
  one shared revocable grant per folder carried by its documents, File > Close Folder
  revoking access in every sharing window), bookmark-based recents
  (`Recents.swift`: 10 documents + 10 folders, deduped by path or device/inode,
  per-entry decoding of an untrusted JSON store under Application Support written via a
  0600 temp file, newer versions never overwritten, `MARKDOWN_RECENTS_PATH`), File >
  Open Folder… (⇧⌘O) / Open Recent / Close Folder, and in-window Locate… / Grant
  Access… / Try Again / Remove from Recents recovery for missing, denied, revoked, moved
  and disconnected items. Grok review 1 at `ef007f9` reported 0 Blockers, 2 Concerns,
  2 Nits (all fixed at `f78cc0c`); review 2 at `f78cc0c` reported 0 Blockers,
  0 Concerns, 1 Nit (approved under D-029; nit fixed at `a954f79`). Debug/Release
  `apps/macos/tools/check.py` passed. Relative document links and the window
  file-identity lookup move to MAC-002B; `MAC-002B` and `MAC-002D` are next on macOS.
- **MAC-002B (PR #83)**: delivers the macOS Files sidebar (`WorkspaceBrowser.swift`:
  Files | Outline switch, ⌥⌘1/⌥⌘2, an `NSOutlineView` over an immutable bounded
  `WorkspaceListing` enumerated off main under the folder grant and filtered by the
  core's `md_workspace_classify_path`; Show Hidden Files ⇧⌘., Show All Files, Refresh
  Files), live relative document links (`LinkDestination.document`, resolved by
  `DocumentCapability.linkedDocument` against the folder grant or the document's own
  folder, never re-decoded), and window lookup by URL or device/inode (cached per
  window at load; the target's stat runs on a GCD queue bounded to 2 s; opens are
  serialized, and checks await `AppDelegate.opensFinished()`). This resolves the MAC-001C
  identity nit. Grok review 1 at `94df56f` reported 0 Blockers, 1 Concern, 2 Nits
  (fixed at `0434f11`); review 2 at `0434f11` reported 0 Blockers, 0 Concerns, 1 Nit
  (approved under D-029; nit fixed at `76904e2`). `MAC-002C` and `MAC-002D` are next on macOS.
- **MAC-002C (PR #84)**: delivers macOS workspace search (`WorkspaceSearchPanel.swift`:
  a Search sidebar pane, Find in Folder ⇧⌘F and View → Search ⌥⌘3) over Swift wrappers
  for `md_workspace_find_names`/`content_admit`/`content_search` (`CoreWorkspace.swift`,
  one process-wide permit for the bounded parse) and the `WorkspaceSearch` adapter, which
  searches exactly the files sidebar's listing through the folder grant (NFC names, then
  contents; bounded uncoordinated scan read, about 0.6 ms per file cheaper than
  `NSFileCoordinator`). A hit opens by its source span when unchanged, else by re-find
  nearest the resolved anchor (`NavigationTarget.match`). Grok review 1 at `902e428`
  reported 0 Blockers, 0 Concerns, 1 Nit (approved under D-029; nit fixed at `0ada12f`).
  `MAC-002D` is next on macOS.
- **MAC-002D (PR #85)**: delivers versioned persistent settings on macOS
  (`MarkdownRender/ReaderPreferences.swift`, moved from the app target for unit tests):
  user defaults `preferencesVersion` 2 with `appearance`, `textScale`, `showsSidebar` and
  `reopensWindows`; MAC-001F's unversioned settings upgrade in place (text size snapped,
  malformed values dropped) and a newer version is never rewritten. Settings gains the
  sidebar-in-new-windows and reopen-windows checkboxes and Restore Defaults; reopening off
  makes windows non-restorable and declines saved state. `check.py` runs a two-launch
  preferences check on a throwaway defaults suite (a test-made `UserDefaults` suite leaves
  an empty plist that cfprefsd rewrites, so unit tests use memory). Grok review 1 at
  `a0c6e21` reported 0 Blockers, 0 Concerns, 0 Nits (approved under D-029). `MAC-002E` is
  next on macOS.
- **MAC-002E (PR #86)**: delivers macOS workspace watching and restoration.
  `MarkdownDocument/WorkspaceWatcher.swift` runs an FSEvents stream (file events, `WatchRoot`)
  with `ChangeCoalescer` (150 ms quiet / 1 s max) and ignores hidden-only changes. The window
  keeps one listing in flight and runs one follow-up for changes during it, and keeps
  expansion, selection and scroll. A lost folder is reported and kept, and it relists on
  return (event, becoming key, Reload Files). Saved window state is v2 (folder bookmark,
  pane, bounded expanded paths, options; v1 still read; folder-only windows). `check.py`
  adds a two-launch folder relaunch check. Smoke storm: 1,500 files, one listing. FSEvents
  splits one write across batches, so tests settle before asserting silence. Grok review 1 at
  `b69746f` reported 0 Blockers, 1 Concern (hidden dot-files in visible folders), 0 Nits. The
  concern was fixed at `c78f17d` with file events, approved under D-029. A slow CI runner exposed a
  watcher refresh re-running a stopped search. It was fixed at `06b45f2`: a refresh keeps Stop.
- **MAC-002F (PR #88)**: completes the macOS R1 conformance and packaging work.
  - A `PropertiesBar` row shows the front matter, kept out of the text. It shows the
    source as written only when the core reports a `front_matter_*` discard warning.
  - `SyntaxHighlighter` highlights code in the render, bounded at 16 Ki units and 2,048
    tokens per block and 512 Ki units per document, with the Linux languages plus Swift.
  - `--version` and About name `model-v2 (ABI v1, anchor v1)`, the core package and the
    source commit.
  - `artifact.py` adds a drag-to-Applications `.dmg`. It is verified by installing into a
    stand-in Applications folder, comparing with the zip, launching it and uninstalling.
  - The smoke timeout is 60 s, because the hosted debug smoke takes about 30 s.
  - Warm launch, prose 1 MiB: 419 ms; `develop` measures the same, and the growth is
    AppKit start-up. Grok review 1: 3 nits, all fixed (approved under D-029).
  - The `MAC-002` aggregate is next on macOS.
- **WIN-002A (PR #89)**: delivers Windows persistent folder/document capability grants
  (`FolderCapability`/`FolderGrant`/`FolderError` in `apps/windows/Document/FolderAccess.cs`
  with Win32 canonical root validation, symlink/junction and sibling-prefix containment,
  and revocation propagation to bound `DocumentCapability` instances), persistent JSON
  `RecentsStore` (`apps/windows/Document/Recents.cs`, `%LOCALAPPDATA%\MarkdownReader\recents.json`,
  capped at 10 files + 10 folders, case-insensitive dedup, untrusted entry filtering,
  future-version preservation, off-main availability checks), native `IFileOpenDialog`
  (`FOS_PICKFOLDERS`) folder picking, `File > Open Folder…` (`Ctrl+Shift+O`), `Open Recent`,
  `Close Folder`, `RecentItemsWindow`, and inline `ErrorBanner` recovery actions (`Locate…`,
  `Grant Access…`, `Try Again`, `Remove from Recents`). Grok review 1 at `7498bd4` reported
  0 Blockers, 2 Concerns, 3 Nits (approved under D-029); all 5 findings were fixed at
  `ce29c41` with full Debug/Release/relocated `apps/windows/tools/check.py` passing.
  `WIN-002B` and `WIN-002D` are next on Windows.
- Workflow: task PRs target `develop` and merge on a Grok review with no
  serious finding (D-029). `main` takes only owner-approved milestone reviews
  from `review/<milestone>`, tagged `m-<milestone>` (D-030). The shared-core
  milestone boundary is reached: CORE-001 through CORE-006 are closed.
  Hand off the combined packet to Claude, then owner review; task completion
  does not approve a merge into `main`.
- Milestone reviews: Claude writes the packet; Grok and Codex add independent
  reviews in `docs/reviews/` on the review branch, not normal PR reviews.
- Grok reviews come from its GitHub integration (D-033): creating a PR starts
  one, `/grok review` asks for another, and the runner polls the PR for it.
  Grok ignores `review/*` and `patch/*`; `patch/` carries unreviewed docs,
  workflow, state and behavior-free nit changes and merges on green CI.
- The owner confirmed on 2026-10-29 that Cursor/Grok reviews post as
  `awesomejt`, with no GitHub app identity and the heading “🤖 Automated
  first-pass review by Grok Bot” (PR #33). Task PRs merge after Grok and CI;
  only critical/high/important fixes need re-review, within the three-review
  cap. The owner handles combined milestone reviews into `main`.
- Each 001B also measures flat-view and retained RSS on its host, and WIN-001B
  makes the MSVC C smoke a required CI step.
- Node IDs are snapshot-local and block anchors carry position (D-021). ABI v1
  grows only by new functions (D-022), and the flat view is frozen (D-023).
  Parser defaults are 1,000,000 nodes and 2,000,000 events (D-024).
- Real-host feasibility evidence for all three desktops is recorded and
  reconciled in the capability matrix. Deferred engine work is ADV-005, after
  DESK-002 (D-014).

## Host notes

- Mac host setup: the project-state skill/backend and workflow contract have
  been restored from the owner's Linux user-level Codex directory. Supported
  inspection works. Xcode 27.1 is installed and selected. Use the normal pass
  lifecycle and re-inspect rather than relying on an earlier revision. The
  reviewed portability patch is now applied to this installed Mac backend,
  with its original backup; native coordination and fixture/path checks passed.
- Windows host setup: Codex roles/skill were copied from Mac, and the native
  build tools and fixture Python dependencies are installed. State coordination
  is restored: the backend detects native Windows versus POSIX Python, and
  `tools/patch_project_state_backend.py` reproduces the reviewed patch on each
  host. Windows, isolated native Mac, and native Linux regression suites passed
  on 2026-10-25. Use `--platform-info` to verify the selected path.
- Windows host facts from FEAS-008 (2026-10-26):
  - Agent shells are not elevated. Cold-cache runs (standby purge) need the
    owner to run the harness from an elevated terminal.
  - Developer Mode is on, so Python `os.symlink` works; PowerShell 5.1
    `New-Item -ItemType SymbolicLink` still needs admin.
  - The feasibility venv has no pip, and markdownlint-cli2 is not installed.
  - Native AOT linking needs `vswhere` on `PATH`; `build_windows.py` adds it.
  - Displays are three 2560×1440 at 150%.
  - Use the native UIA3 client (`UiaProbe.exe`), not Windows PowerShell's
    managed UIA, which lacks `HeadingLevel`.
  - Use forward slashes in Git Bash commands given to the owner.
- On this Mac, `cargo` is not on `PATH` and `~/.rustup` lacks `std`. Use the
  project toolchain: set `RUSTUP_HOME` and `CARGO_HOME` to
  `build/feas002-macos/toolchains/{rustup,cargo}` and prepend its `cargo/bin`.
- On this Mac, Homebrew `python3` lacks PyYAML. Use
  `.build/feas004-venv/bin/python` for `tools/check.py` and
  `tools/project_state.py`.

- Linux host (CachyOS, KDE Plasma 6.8 Wayland, Ryzen 9 5950X): system
  `cargo`/`rustc` 1.99.1 from Arch (no rustup), GTK 4.24.1, Orca, flatpak and
  `gh`. Run Linux smokes on the live Wayland session or with
  `GDK_BACKEND=x11` via Xwayland. Local `tools/check.py common` fails only on
  stale ignored `.agents/loop/` Markdown that markdownlint's `**/*.md` glob
  picks up; lint tracked files instead and leave that runtime state alone
  (`npx markdownlint-cli2 --no-globs <files>`). Also installed: gdb, Orca,
  Accerciser, python-gobject with AT-SPI, xvfb-run, patchelf, appstreamcli,
  desktop-file-validate, makepkg and the Flathub GNOME 50/51 and
  Freedesktop runtimes. Missing on 2026-11-01: flatpak-builder, the GNOME
  SDK and rust-stable SDK extension, namcap (LNX-001I), heaptrack/valgrind
  (LNX-001G) and xdotool/ydotool.

## Durable context

- The related `markdown-viewer` repository was reviewed at commit `0ab59c0`
  on 2026-10-24. Its worktree was clean and its `main` was 258 commits ahead of
  `origin/main`; the review therefore describes local behavior that may not be
  published upstream.
- `markdown-viewer` is primarily a requirements and functionality source for
  this project. Existing code or dependencies are reused only when they fit the
  native performance and platform goals.
- The web application remains independently useful for LAN/iPad access. The
  native project does not replace it and must not regress it.
- “Native” currently means a platform-owned application and document UI, not a
  wrapper around the complete React app. Diagram compilation may use a bundled
  non-UI engine if security and App Store constraints allow it.
- Mermaid and D2 are the largest parity risks. D2 is rendered by a Go library
  in the web project; iOS cannot depend on spawning that renderer. Diagram
  support is gated and excluded from the first vertical slice.
- Desktop applications should establish thin native walking skeletons on all
  three operating systems early, before deepening one implementation enough to
  bias the shared contract.
- Moderate platform deviation is acceptable. Limitations must be documented in
  a capability matrix and surfaced clearly to users.
- `project.yaml` is stored as readable block-style YAML. State mutations use
  `tools/project_state.py`, which preserves YAML while delegating the atomic
  project-state contract to the installed backend.
- The independent corpus under `fixtures/` is pinned to `markdown-viewer`
  commit `0ab59c0f7bf91730bf9683b47a5eb2658f331b00`: eight semantic cases,
  four generated performance profiles, provenance/hashes, JSON Schemas in
  YAML, and a validator that does not access the sibling repository.
- Unicode fixture contents now use ASCII filenames in Git. The manifest's
  `runtime_path` generates Unicode/NFC/NFD names in separate ignored run
  directories; `tools/validate_fixtures.py` checks three generated paths.
  `.gitattributes` preserves exact corpus bytes across Windows checkouts.
  Windows, macOS, and Linux checks passed on 2026-10-25.
- Never enable pulldown-cmark's YAML metadata option: it accepts `---` blocks
  mid-document and hides a setext heading. Detect front matter on line 1 in
  shared code, and keep voice scans bounded (FEAS-010).
- On Linux and Windows, one continuous text control is rejected for unbounded
  documents. Virtualized semantic blocks (GTK `GtkListView`, WinUI `ListView`)
  must keep document-wide selection and reading order. macOS leads with
  TextKit 2 (FEAS-003 to FEAS-005, FEAS-008).
- GTK keeps about 205 rows realized, so fragments are bounded (1 KiB, 512 B
  unbreakable) and labels need `width-chars` (FEAS-008 Linux).
- WinUI pitfalls (FEAS-008 Windows): put the heading level on the row's text
  element, not the `ListViewItem`; recycled containers must keep template
  content; use Win32 clipboard formats, because DataPackage stream formats
  fail after Flush; Native AOT needs QueryInterface casts for template parts.
- Per-spike evaluation summaries are in the archive; the full reports are in
  `docs/`.

## Known risks

- A rich native attributed-text document can become slow or inaccessible if
  represented as one monolithic view.
- Virtualized document lists make the app own accessibility structure. Open
  gaps: Orca H heading navigation on Linux; on Windows, Narrator reading each
  row twice, and whole-tree UIA searches exceeding the provider timeout at
  5 MiB.
- Parser source ranges may be insufficient for every web behavior; the core
  model needs stable block identities and explicit source mapping.
- iOS security-scoped bookmarks can become stale and require user recovery.
- Raw HTML, remote resources, local links, and SVG each need separate policy.
- Feasibility FFI and local package consumption pass on Windows, macOS, and
  Linux, but production ABI stability, clean deployment, platform packages and
  Apple XCFramework concerns remain open.
- MAC-001B release consumer repeats retained 112.2 MiB RSS after the first
  5 MiB document and 1,698.1 MiB after twenty sessions, despite zero native
  handles, live malloc about 5.1–5.2 MiB and a separate zero-leak diagnostic.
  The host bound is 5 MiB source; dense 8 MiB core/default and 5 MiB host
  sessions peak at 577.9/361.8 MiB process RSS before NodeLimit, distinct
  from the older counted-heap metric below. No whole-app memory acceptance
  is claimed: MAC-001G must resolve or obtain owner disposition before the
  skeleton aggregate. See the current integration report for methodology.
- Dense token input at the 8 MiB source ceiling peaks at about 1,152 MiB
  before the node limit stops it (D-024): pulldown-cmark's first pass costs
  up to 144 bytes per source byte, and the model a few hundred per node.
  Sessions inherit it. Content search bounds one call to 334 MiB measured
  (420 MiB budget) with a 2 MiB default file budget and a node allowance of
  `max_file_bytes / 4` (CORE-005C); hosts still cap concurrency.
