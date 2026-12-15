# Agent Session and Platform Handoff

## WIN-003O and WIN-003 closeout

[PR #129](https://github.com/awesomejt/markdown/pull/129) records D-040,
D-041 and the Windows release evidence through the WIN-003 aggregate.
[Grok review 1](https://github.com/awesomejt/markdown/pull/129#pullrequestreview-6345149581)
of `5c40e3d` had zero blockers, two concerns and one nit. `b2fcf4f` widened
the baseline summary to include both fresh batches, clarified the DESK-003M
thresholds, and added report fingerprints. All nine checks passed on
`5c40e3d`. The closeout head requires its own green CI.

Local Windows checks passed at `bafccde` with the Release executable
identified in [the evidence](docs/Windows-Release-Evidence.md#win-003o-warm-launch-rebaseline).
This includes Debug, Release, relocated installed-artifact and 48 Python
measurement tests. DESK-003K/L/M track launch misses, physical display
measurements and memory. D-039 still covers manual screen-reader and
clean-machine deferrals.

No Windows task is dependency-ready. Use a native macOS host for
MAC-003E (cold launch) or MAC-003F (remaining manual checks after D-039),
or a native Linux host for LNX-003H (remaining owner manual checks after
D-039). Pull current `develop` and run
`python3 tools/project_state.py --file project.yaml inspect` before work.

## WIN-003N complete and D-039 recorded (2026-12-14)

Owner completed the Windows manual release checklist (`WIN-003N`) on
2026-12-14 against installed `Markdown-0.1.0-6aea45a6b843-dirty-windows-x64.zip`
in `%LOCALAPPDATA%\MarkdownDev` (AMD Ryzen 9 5950X, Windows 11 Pro build 26300,
RTX 4080). Results are recorded in
[Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md#win-003n--owner-manual-release-checklist):
window controls, About dialog, mixed-DPI 100%/150% moves (CAP-14), and core
shortcuts passed; manual findings and owner-requested post-MVP features are
queued in `project.yaml` and `TODO.md` as `DESK-003A`–`DESK-003J` and `ADV-006`
(all gated after `DESK-002`). Owner decision **D-039** in
[agents/Decisions.md](agents/Decisions.md) defers manual screen-reader checks
(Narrator/VoiceOver/Orca) and clean second-machine/Sandbox/quarantined install
checks to post-MVP across Windows, macOS and Linux (automated accessibility
checks remain active in CI).

Next on Windows: **`WIN-003O`** (residual D-016, memory, presentation and
display disposition) is now eligible — rebaseline warm launch on the current
software stack, then present the four residual owner decisions before closing
`WIN-003`. Other eligible tasks: `MAC-003E`/`F` (macOS), `LNX-003H` (Linux).

## PR #126 closeout: WIN-003M + CORE-009 complete (2026-12-14)

Grok review 2 on PR #126 at `9fea0a9` found 0 blockers, 0 concerns and 2 nits:
standing approval under D-029. All nine checks are green on `9fea0a9`; the
first `macos-native` attempt failed only the relaunch reading-position check on
unchanged macOS code and passed on rerun (noted on the PR; watch for
recurrence). Nits for later: rethrow the scroll probe's pointer-arrival
`TimeoutException` with a specific routing message, and note that CORE-009
also refreshed the stale fuzz lock (`sha2-asm`, `cc`, `find-msvc-tools`,
`shlex`). State revision 1145: CORE-009 and WIN-003M completed, no active
pass, lease or working task. This closeout commit goes on the PR branch; after
its CI, merge with a merge commit, delete the branch and return to `develop`.

Next: WIN-003N needs the owner's manual release evidence (keyboard, window
controls, About, Narrator, mixed DPI, clean machine); WIN-003O waits on it.
Other eligible tasks: MAC-003E/F (macOS), LNX-003H (Linux, owner).

## WIN-003M code-ready (2026-12-14)

Resumed with the owner's confirmation of exclusive idle desktop input.
`develop` remains `268d46f`; the task branch is
`feat/win-003m-scroll-pacing`. All thirty final runs (five/profile/input)
passed with the stricter consumer validator at `8d73e7e`. The full native
checker passed Debug, Release and installed-artifact tests, smokes,
association/restoration, and all-profile success/negative probes. There are
47 passing Python tests. Exact distributions, identity, reproduction and
limits are in [the evidence](docs/Windows-Release-Evidence.md#win-003m-results).

Independent review exposed the actual DWM ABI defect: packed structure size
is 292, not 320. The latter returns `MILERR_MISMATCHED_SIZE` (0x88980090),
which the old probe misclassified as unavailable. Native and Python guards
now reject that error. All final runs returned S_OK. DWM deltas are sparse
(1 composition and refresh per run) and do not establish physical pacing.
The resumed batch had no failed attempts/discarded outliers. 5 MiB has ten
callback intervals over 33.3 ms (max 37.4 ms); no target is waived.

Next: after common checks, commit/push evidence and state, open the PR into
`develop`, and wait for Grok across reviews, inline and conversation comments
(including the owner's confirmed Grok heading). No Grok review has been used.
Locate the exact PR with `gh pr view feat/win-003m-scroll-pacing` once opened.
Request another only for significant fixes and respect the three-review cap.
After approval and passing CI, resume WIN-003M, record a closeout commit,
wait for its CI, merge with a merge commit, delete the task branches and
return to clean current `develop`. WIN-003N is next and needs owner manual
release evidence; WIN-003O waits on it. The earlier partial handoff below is
historical. No platform switch is needed to finish the current review/merge.

## WIN-003M partial: scroll frame-pacing proxy

Updated: 2026-12-03 (America/Denver). Previous PRs #123–125 are merged;
`develop` was clean/current at `268d46f`, with green CI. State revision 1128
had no recovery work and selected WIN-003M. Work is on
`feat/win-003m-scroll-pacing`; no PR has been opened.

Implementation commit `4acddaa` adds native page/wheel input probes, verified
6,000-DIP movement, rendering intervals, row churn, optional desktop-wide DWM
statistics, Python aggregation and negative probes. It passed
`apps/windows/tools/check.py` in full (Debug/Release/installed artifact;
22 core, 24 document and 28 render tests in each package, smokes, association,
restoration and all-profile success/negative probes), 46 Python tests and
`tools/check.py common`. SDK 10.0.403 is in `.build/dotnet`; use the
`.build/feasibility-venv/Scripts/python.exe` Python. Direct publish also needs
vswhere's VS Installer directory on PATH.

Five-run page series for all three profiles are preserved in
[the evidence document](docs/Windows-Release-Evidence.md#win-003m-results).
Local raw rows, diagnostic logs and thread stacks live in ignored
`build/windows/win003m/`. Wheel trials initially passed, but batches failed:
offset zero after 1,215 inputs / 20 s, later watchdog exits, then a
pointer-movement rejection. A later diagnostic stack showed UIA provider/cache
work on the UI thread after computer-use inspection. The helper JS session
was reset afterward. These failures are not timing samples and are disclosed
in the evidence. Stale pointer hover was hypothesized, not proven.

Later probe hardening adds a post-layout hover nudge, pointer position checks
and received-wheel diagnostics. Python tests and format verification pass;
the final native rerun and full wheel series remain unrun. Input-driven work
is held pending the owner's answer to whether the desktop is in use. Do not
open a PR until all acceptance checks pass. No release target is waived.

Resume with a fresh context after input availability is clarified. Inspect
state and this branch, resume WIN-003M through the state helper, then rebuild
and run the full native checker. Collect five wheel runs/profile after warmup
without desktop interference; the ignored `.agents/requests/measure_win003m_wheel.py`
driver prints captured native failures and saves per-run JSON. If the desktop
is idle and failures persist, inspect received-wheel counts, pointer position,
foreground state and UIA thread stacks; fix the probe before repeating checks.
Update evidence identities for the final binary. Follow the normal PR,
all-channel Grok review, three-review cap, closeout CI, merge commit and clean
`develop` workflow. WIN-003N remains owner manual work; a platform switch does
not replace this unfinished valid Windows task.

## WIN-003K closeout (PR #124)

Updated: 2026-12-03 (America/Denver). PR #123 was confirmed merged and
`develop` was clean at `46fc2dc`. WIN-003K is implemented on
`feat/win-003k-restored-session-relaunch` in
[PR #124](https://github.com/awesomejt/markdown/pull/124). It is complete under
D-029: [Grok review 1](https://github.com/awesomejt/markdown/pull/124#pullrequestreview-6179616171)
at `6b3cfc5` reported 0 blockers, 0 concerns and 1 nit. The nit, an untested
in-node fallback branch, is addressed at `da8979d` with a property test over
every byte offset of the split text nodes. No finding is deferred. CI on
`da8979d` is green.

Results are in
[Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md#win-003k-results).
Restored sessions are within 400 ms on both 1 MiB profiles at both positions
(max 340.82 ms). Prose 5 MiB misses at 763.80 / 730.84 ms medians (start /
deep), and `external-launch` misses it too, so no prefetch change is opened.
The measurement exposed a defect, now fixed: `RenderPlan.PositionAtSourceOffset`
mapped offsets inside a text node split across fragments to the node's first
fragment. Raw rows are in the ignored `build/windows/win003k/`.

Host notes: a direct `dotnet publish` needs `.build/dotnet` and
`%ProgramFiles(x86)%\Microsoft Visual Studio\Installer` (vswhere) on PATH.
`Copy-Item` keeps a file's old timestamp, so an incremental publish may skip a
restored source file; touch it first.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
the authoritative state. Confirm that PR #124 merged and that `develop` is
clean. On Windows, execute **WIN-003L** (whole-window retained memory, per
[the scope](docs/Windows-Release-Evidence.md#win-003l--whole-window-memory-scope)),
then WIN-003M. WIN-003N needs the owner. Keep SDK 10.0.403 on PATH and the
full-profile Debug GC guards. Follow the normal workflow: atomic commits, a
PR, all-channel Grok review, the three-review cap, a closeout commit with CI,
a merge commit, branch deletion and a clean `develop`. Do not waive D-016,
and do not merge `main`.

## WIN-003J closeout (PR #123)

Updated: 2026-12-03 (America/Denver). PR #122 was confirmed merged and
`develop` was clean at `8f8de47`. WIN-003J is implemented on
`feat/win-003j-application-cold-launch` in
[PR #123](https://github.com/awesomejt/markdown/pull/123). It is complete under
D-029: [Grok review 1](https://github.com/awesomejt/markdown/pull/123#pullrequestreview-6177794483)
at `20ce04d` reported 0 blockers, 1 concern and 0 nits. The concern was that
cold runs were gated only on non-zero faults. It is fixed at `6d890b1`, where
a cold run must fault more than ten times the warm maximum, and at least
100. No finding is deferred. CI on `6d890b1` is green.

Results and the eviction proof are in
[Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md#win-003j-results).
Application-cold `external-launch` cold medians are 502.55 ms for prose
1 MiB and 479.48 ms for long lines, both within 700 ms. Prose 5 MiB misses
at 688.06 / 698.82 / 729.59 ms. `window-launch` misses prose 5 MiB at about
984 ms. Every cold run read 40–44 MiB from storage. `meets_target` stays null,
and no target is waived. Raw rows are in the ignored `build/windows/win003j/`.

Host notes: the full native check needs `.build/feasibility-venv` Python
(the system Python has no `yaml`) and SDK 10.0.403 from `.build/dotnet`
first on PATH. Run `tools/check.py common` from PowerShell, where `npm` is
on PATH; Git Bash does not have it.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
the authoritative state. Confirm that PR #123 merged and that `develop` is
clean. On Windows, execute **WIN-003K** (restored-session relaunch, per
[the scope](docs/Windows-Release-Evidence.md#win-003k--restored-session-relaunch-scope)),
then WIN-003L and M. WIN-003N needs the owner. Keep SDK 10.0.403 on PATH and
the full-profile Debug GC guards. Follow the normal workflow: atomic commits,
a PR, all-channel Grok review, the three-review cap, a closeout commit with
CI, a merge commit, branch deletion and a clean `develop`. Do not waive
D-016, and do not merge `main`.

## WIN-003 release-evidence split

Updated: 2026-12-03 (America/Denver). PR #121 was confirmed merged
(`f2e9bc4`), and `develop` was clean and current. No stale pass or orphaned
working task existed. WIN-003 was eligible, and its description requires a
split before any implementation. Following the Linux split (PR #110, D-033),
this unreviewed housekeeping branch `patch/win-003-release-evidence-split`
adds [Windows-Release-Evidence.md](docs/Windows-Release-Evidence.md). It
holds the gap register, the scope of each phase and the owner checklist. It
also creates WIN-003J to WIN-003O through `tools/project_state.py`, with
edges `J/K/L/M/N → O → WIN-003`, and updates TODO.md. It changes no behavior
and waives no target.

Host limits found: the shell is not elevated, so it has no standby-list
purge. Windows Sandbox is absent, and turning it on needs elevation. Three
2560 × 1440 displays are attached, and their scale factors are the owner's
to set.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
the authoritative state. Confirm that the split PR merged and that `develop`
is clean. On Windows, execute **WIN-003J** (application-cold launch, using
the unprivileged eviction proof in
[the scope](docs/Windows-Release-Evidence.md#win-003j--cold-launch-scope)),
then WIN-003K, L and M. WIN-003N needs the owner. Keep SDK 10.0.403 on PATH
and keep the full-profile Debug GC guards. Follow the normal workflow:
atomic commits, a PR, all-channel Grok review, the three-review cap, a
closeout commit with CI, a merge commit, branch deletion and a clean
`develop`. Do not waive D-016, and do not merge `main`.

## WIN-003H closeout (PR #121)

Updated: 2026-12-03 (America/Denver). PRs #119 and #120 are confirmed merged;
`develop` was clean/current at `655a466`. WIN-003H is implemented on
`fix/win-003h-intra-row-position`, validated code head `29edcd7`, in
[PR #121](https://github.com/awesomejt/markdown/pull/121). WIN-003H is complete
under D-029. [Grok review 1](https://github.com/awesomejt/markdown/pull/121#pullrequestreview-6176372886)
of `7f791af` reports 0 blockers, 0 concerns and 3 nits, approving under D-029.
All three nits are fixed at `29edcd7` and their threads resolved. The empty
review records created by our inline replies are receipts, not additional
Grok reviews. One actual review is used; no re-review was requested for nits.

Bounded visual row fractions supplement core anchors, with exact-anchor/text
fingerprint checks, stable native geometry, end clamping and cancellation.
Restoration v3 reads v1/v2; malformed optional offsets retain anchor fallback.
[Evidence](docs/Windows-Launch-Investigation.md#win-003h-retain-the-position-within-a-row)
records Debug/Release 22 core, 24 document, 27 render tests, nine smokes,
installed artifact, all-profile positive/negative probes, association, both
normal/tall two-process relaunch pairs and common checks. Final Debug repeats
units, three smokes and both relaunch pairs after the stable-success guard.
Independent review findings were fixed before opening the PR.
The complete native/common suites pass again after the three nits, including
direct-manipulation cancellation and assertions that wait for the timer.
Original-head [CI 47178851002](https://github.com/awesomejt/markdown/actions/runs/47178851002)
is green; [CI 47180514996](https://github.com/awesomejt/markdown/actions/runs/47180514996)
is green for `29edcd7`, including Windows native, all three core hosts and
required `complete`. State revision 1102 records the approved closeout with
no live pass, stale lease or orphaned working task. The closeout commit's CI
gates the standard merge commit and task-branch deletion.

### Next-task prompt

Use a fresh context for **WIN-003**, Windows release-evidence reconciliation.
Read the required repository documents and authoritative state; confirm
PR #121 merged and `develop` is clean/current. WIN-003 must split its remaining
performance, cold-launch, whole-window-memory, Narrator, physical display and
clean-machine evidence into focused phases before implementation. Preserve
all unwaived gates and record owner/host limitations. Keep SDK 10.0.403 on
PATH and the full-profile Debug GC guards. Follow normal validation, all-channel
Grok review (including owner-posted headings), three-review cap, closeout CI,
merge commit, branch deletion and clean-`develop` workflow. No platform switch
is needed yet; Windows work remains eligible. Do not merge `main`.

## WIN-003I closeout (PR #119)

Updated: 2026-12-03 (America/Denver). PR #119 now carries WIN-003G (Native
AOT advisory, below) and WIN-003I by owner direction. TOOL-004
([PR #120](https://github.com/awesomejt/markdown/pull/120), merge `ada32ee`,
D-038) was merged into `develop` first and then into this branch. Its state
closeout is on this branch because project state here was ahead of `develop`.

WIN-003I cause: a watcher or activation `RefreshExternal` cancelled an
active Reload/Open before asking the core. If the core had already accepted
the cancelled load's content, it answered `Unchanged`/`Pending`, and the
loader republished its previous document (or none) as finished. A superseding
refresh now always reloads with `copyUnchanged` (`4fc3371`). The new
`external_refresh_during_plan_preparation_publishes_current_content` test
failed 4/4 on the old loader. Smoke steps 4/5/6/8 report loader state and
compare content and generation order (`f8db185`). See
[the investigation](docs/Windows-Launch-Investigation.md#win-003i-stale-load-smoke-failures).

Validation: local Debug/Release/installed native checks, 20 extra Debug
smokes and common checks pass. [Workflow 47063989091](https://github.com/awesomejt/markdown/actions/runs/47063989091)
on `7582d8a` is fully green, and `windows-native` passed three consecutive
times (jobs 144106292280, 144112690695, 144116593092). The Grok review of
`7582d8a` found 0 blockers. Its concern (PR description/approval scope) is
addressed; its nit is deferred in TODO.md. The owner re-approved the merge.
The implementation pass lease expired while waiting for that answer and was
recovered; a closeout pass records completion at state revision 1096.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
authoritative project-state inspection. Confirm PR #119 merged and `develop`
is current and clean. On Windows, execute **WIN-003H** (exact intra-row
reading-position retention), then WIN-003. Keep SDK 10.0.403 on PATH and
preserve the full-profile Debug GC guards. Follow the normal workflow:
focused, atomic commits (D-038), PR review, closeout and merge commit. Do
not waive D-016 or other release gaps, and do not merge `main`. No platform
switch is needed.

## WIN-003G closeout (PR #119)

Updated: 2026-12-02 (America/Denver). Branch
`fix/win-003g-native-aot-advisory` from clean `develop` at `4d29743`;
PRs #117 and #118 are confirmed merged. No stale pass required recovery.
The advisory remediation is in [PR #119](https://github.com/awesomejt/markdown/pull/119)
at code head `2c5debf`; full hosted CI is green after two consecutive
passing Windows native reruns. The owner explicitly answered **Approve merge
and closeout**, approving that code plus the required state/docs closeout
and CI under the supplied owner-posted review. This is PR-specific direct
owner approval, not a Grok/D-029 approval or standing workflow change.

SDK 10.0.403 replaces 10.0.402, with the exact pin moved from the Windows
project to root `global.json` so artifact metadata and project publish agree.
CI installs that file. The lock and license policy resolve all three
compiler/linker packages at 10.0.14. No warning suppression or runtime
reachability exemption is used. Independent security/configuration review
found no actionable defect. See
[assessment and validation](docs/Windows-Launch-Investigation.md#win-003g-native-aot-brotli-advisory).

Local `python apps/windows/tools/check.py` passes Debug/Release 22 core,
23 document and 25 render tests, nine smokes across builds/artifact,
associations, actual-viewport relaunch and all full-profile positive/negative
probes, including Debug 5 MiB GC guards. Installed artifact, zero-handle core
probe and uninstall pass. `python tools/check.py all`, final common checks,
locked restore and NuGet vulnerable-package scan pass. Ignored logs are in
`build/windows/win003g/`. Historical measurement identities are unchanged.

The first hosted Windows attempt failed unchanged Debug smoke step 8 with
an unknown predicate. Ten extra local Debug smokes and two full hosted Windows
reruns passed; each hosted pass contains nine smokes and full-profile guards.
[CI run 47042558507](https://github.com/awesomejt/markdown/actions/runs/47042558507)
is green, including all three hosts and `complete`. WIN-003I now tracks
privacy-safe smoke predicate diagnostics after WIN-003H, before WIN-003.

The [owner-posted review](https://github.com/awesomejt/markdown/pull/119#issuecomment-7368928233)
conditionally approves once Windows CI is understood and green. Its requests
for repeated hosted passes, other SDK consumers, state idempotency and README
wrapping are addressed. The exact first failure cause remains unknown and is
retained as a limitation. The review has no configured Grok heading; no formal
Grok review or inline thread has arrived. One `/grok review` trigger was sent;
zero actual Grok reviews are counted. The owner's explicit task-chat approval
resolves the approval wait while retaining the unknown first-failure predicate
as a documented follow-up, without a release waiver.

On this host, prepend `$PWD/.build/dotnet` to PowerShell `PATH` for SDK
10.0.403; it was installed locally, and system `dotnet` is still 10.0.402.
Closeout pass 200 records completed WIN-003G with no live lease or orphaned
working task. This single state/docs closeout follows approved code `2c5debf`;
its required CI gates the authorized merge/delete and return to clean `develop`.
The PR records the eventual closeout CI and merge identities.

## WIN-003F closeout (PR #118)

Updated: 2026-12-02 (America/Denver). WIN-003F is complete by direct owner
approval. [PR #118](https://github.com/awesomejt/markdown/pull/118) delivers the
reading-position and restoration fixes. The owner supplied
[Claude's review](https://github.com/awesomejt/markdown/pull/118#issuecomment-7362354271)
of `3ad555f` while Grok's quota was exhausted: no high/critical findings, two
medium items to assess. Both are addressed in `f087b5f`. After final code CI
passed, the owner explicitly answered **Approve merge and closeout**, approving
that head under the Claude substitute review plus its required state closeout
and CI. This is PR-specific owner approval; zero Grok reviews were received,
and no D-029 Grok approval or standing workflow change is claimed.

Follow-up changes choose the nearest visible fragment boundary (with viewport
filtering and deterministic ties) to avoid large snaps from nearly clipped
tall rows, add pure geometry unit coverage, and retry transient detached
visual exceptions in the smoke. The exact saved-anchor assertion remains.
Exact intra-row retention is WIN-003H before release acceptance; compiler
advisory remediation remains WIN-003G. Chain: WIN-003F -> WIN-003G ->
WIN-003H -> WIN-003. No release gap is waived.

Original `3ad555f` local native/all checks and hosted CI run 46957383447
passed, including nine hosted clipping smokes. Final follow-up native checks
passed Debug/Release 22 core, 23 document and 25 render tests, nine smokes across
builds/artifact, actual relaunch viewport proof and full-profile probes.
Fifteen additional Debug and fifteen Release relaunch pairs passed. All/common
checks passed. Review also uncovered and fixed hidden-reader layout during
restoration and repeated same-scale row rebinding. Independent inspection
reports no actionable defect.

Final source [CI run 47027516901](https://github.com/awesomejt/markdown/actions/runs/47027516901)
is green, including Windows core, native and complete. Hosted logs confirm
nine clipping smokes, three independent relaunch checks and three render-suite
passes at 25 tests. The usage interruption expired pass 195; it was recovered
before validated pass 196. Closeout pass 197 records completed state with no
live lease or orphaned working task. This state/docs closeout accompanies
the authorized merge after its required CI; the PR records the merge identity.

### Next-task prompt

Use a fresh context. Read required repository documents, Git status and
authoritative project-state inspection. Confirm PR #118 merged and `develop`
is current and clean. On Windows, execute **WIN-003G**: assess/remediate the
ILCompiler 10.0.13 Brotli advisory with official evidence and locked package
compatibility, retaining the full-profile Debug preinitialization/GC regression
guards. Then WIN-003H (exact intra-row retention), then WIN-003. Do not waive
D-016 or merge main. Valid Windows work remains; no platform switch is needed.

## WIN-003E closeout (PR #117)

Updated: 2026-12-02 (America/Denver). WIN-003E is closed under D-029.
[PR #117](https://github.com/awesomejt/markdown/pull/117) resolves the Debug
Native AOT window stall. Grok
[review 1](https://github.com/awesomejt/markdown/pull/117#pullrequestreview-6146306172)
at `4e6d2ae` had 0 blockers, 0 concerns and 2 nits: name the regression
guard in the csproj comment (fixed at `86dc969`) and record the finished pass
(this closeout). One of three reviews was used.
[Reviewed-head CI](https://github.com/awesomejt/markdown/actions/runs/46831446476)
passed, including `windows-native`.

Cause: `cdb` stacks of a stalled Debug prose 1 MiB window show a GC
self-deadlock. A `markdown-core` allocation triggers a GC; its
reference-tracker callout constructs `FindReferenceTargetsCallback.Instance`,
whose lazy class constructor allocates and waits for the GC its own thread
runs. The UI and watchdog threads wait on that GC. Release compiles with
`-O`, which implies `--preinitstatics`, so it has no such check. The csproj
now passes `--preinitstatics` when `Optimize` is not `true`, and the 64 KiB
Debug slice workaround is gone. See the
[evidence](docs/Windows-Launch-Investigation.md#win-003e-debug-window-stall).
Upstream: this is a dotnet/runtime Native AOT bug that the option hides;
filing an issue is left to the owner.

Validation: `python apps/windows/tools/check.py` passed (Debug/Release 22
core, 23 document, 24 render tests; full-profile window probes in Debug,
Release and the installed artifact), 3 more Debug rounds (63 launches) and a
5-round Release stress run (105 launches), 20 reporter tests,
`python tools/check.py common` and `dotnet format`.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
authoritative `python tools/project_state.py --file project.yaml inspect`.
Confirm PR #117 merged and `develop` is current and clean. On Windows,
execute **WIN-003F**: find why hosted `windows-native` Release or installed
smoke occasionally reports the external-edit top line at fragment 224 versus
222 (PRs #115 and #116), and fix the cause or the smoke's settle criteria
with evidence. Then WIN-003. Do not waive D-016 or merge `main`. **Valid
Windows work remains; no platform switch is needed.**

## WIN-003D closeout (PR #116)

Updated: 2026-12-02 (America/Denver). WIN-003D is closed under D-029.
[PR #116](https://github.com/awesomejt/markdown/pull/116) attributes Windows
startup before file loading and starts the launch document's load before
WinUI starts. Grok
[review 1](https://github.com/awesomejt/markdown/pull/116#pullrequestreview-6145661917)
at `2d295ed` had 0 blockers, 0 concerns and 1 nit: an activation after
`OnLaunched` could still cancel the startup load. It was fixed at `60f8142`
(the guard stays until the load settles), and the native check re-passed.
This was a nit, so no second review was requested; one of three reviews was
used. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46823734766)
passes. The reviewed-head `windows-native` run failed in Release smoke with
the same external-edit top-line drift seen at WIN-003C (224 versus 222,
stable through the settle loop). Smoke doesn't use the new path. It is now
**WIN-003F** (after WIN-003E, before WIN-003).

Attribution: trace marks now carry UI-thread and process TSC cycles. Window
construction (~54 ms) is UI-thread CPU. Activation to root `Loaded`
(~141 ms) is WinUI first-window bring-up: the UI thread uses ~22 ms CPU,
the process ~185 ms, and an empty-`Grid` window keeps the gap. Production
external input already loaded during that wait; the `window-launch` proxy
(open on `Loaded`) charged it to every load. The new `external-launch`
probes measure the production path. Paired five-run medians (ms), baseline
→ candidate: prose 1 MiB 352.41 → 321.75, 5 MiB 715.81 → 611.87, long
lines 302.78 → 288.02. The `window-launch` proxy is unchanged. Prose 5 MiB
still misses D-016 400 ms (not waived). Which probe is the warm-launch
release evidence is for WIN-003 with the owner. See the
[evidence](docs/Windows-Launch-Investigation.md#win-003d-startup-before-file-loading).

Validation: `python apps/windows/tools/check.py` passed at `bdb0deb` and
`60f8142` (Debug/Release 22 core, 23 document, 24 render tests, window
probes including `external-launch`, installed artifact), 22 reporter tests,
`python tools/check.py common` (Node from `~/.nvm/versions/node/v24.11.0/bin`
must be on the Git Bash `PATH`) and `dotnet format`.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
authoritative `python tools/project_state.py --file project.yaml inspect`.
Confirm PR #116 merged and `develop` is current and clean. On Windows,
execute **WIN-003E**: capture thread stacks for the Debug Native AOT window
stall (≥ ~512 KiB load, or the probe exception at 256 KiB). This needs
cdb/WinDbg or dotnet-dump on the host. If no debugger can be installed, ask
the owner before starting. Then WIN-003F (hosted smoke top-line drift) and
WIN-003. Do not waive D-016 or merge `main`. **Valid Windows work remains;
no platform switch is needed.**

## WIN-003C closeout (PR #115)

Updated: 2026-12-02 (America/Denver). WIN-003C is closed under D-029.
[PR #115](https://github.com/awesomejt/markdown/pull/115) reduces Windows
render-plan construction cost. Grok
[review 1](https://github.com/awesomejt/markdown/pull/115#pullrequestreview-6145114984)
at `27f93dc` had 0 blockers, 0 concerns and 0 nits; one of three reviews was
used. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46815131982)
passes. Its first `windows-native` attempt failed once in the installed-app
smoke step 12 (external-edit top line at fragment 224 versus 222, outside
the ±1 settle tolerance). Debug and Release smokes passed in the same job,
and the re-run passed. Plan digests are unchanged, so this is recorded as a
hosted-runner layout timing flake. Watch for a recurrence.

Attribution used a new fresh-process `--measure plan` mode, because kernel
sampling (WPR/xperf) needs elevation that the agent shell lacks. GC pauses
were 80–90 ms of the ~186 ms baseline 5 MiB build. Five allocation changes
in `RenderPlan.cs` remove garbage and ~121k live objects. Exact-size
`RenderRun[]` per fragment is essential: without it, a gen2 collection moves
into the UI thread's `InstallPlan`. Plan digests are identical to the
baseline on 43 documents.

Paired five-run medians (ms), baseline → candidate: 5 MiB window plan stage
214.27 → 141.09, warm window launch 906.44 → 821.25; prose 1 MiB launch
414.79 → 406.39; long lines unchanged (~317). Both prose profiles still miss
D-016 400 ms (not waived). See the
[evidence](docs/Windows-Launch-Investigation.md#win-003c-render-plan-construction-cost).
About 44 ms of GC promotion remains on 5 MiB. Reducing it further would
change the run representation the reader, find and selection use; there is
no task for that yet.

Validation: `python apps/windows/tools/check.py` passed after both
implementation commits (Debug/Release 22 core, 22 document, 24 render tests,
verified window probes, installed artifact), 18 reporter tests,
`python tools/check.py common` and `dotnet format`.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
authoritative `python tools/project_state.py --file project.yaml inspect`.
Confirm PR #115 merged and `develop` is current and clean. On Windows,
execute **WIN-003D**: attribute the ~240 ms from spawn to root `Loaded`
(~140 ms after activation) with the WIN-003A trace and WIN-003B verified
probes, assess safe load overlap or a bounded construction fix, and verify
external-input, association and restoration behavior. Then WIN-003E (Debug
stall; needs cdb/WinDbg or dotnet-dump on the host) and WIN-003. Do not waive
D-016 or merge `main`. **Valid Windows work remains; no platform switch is
needed.**

## WIN-003B closeout (PR #114)

Updated: 2026-12-01 (America/Denver). WIN-003B is closed under D-029.
Codex started the pass and implementation (`277e19f`) and stopped when its
session allowance ran out. Claude (`claude-windows`) recovered the expired
lease and finished the task.
[PR #114](https://github.com/awesomejt/markdown/pull/114) makes the Windows
window probes verify realized viewport text, independently computed visible
ranges, off-screen end/start/middle jump targets on all three profiles, and
failing wrong-target/timeout negative probes. It also fixes the probe's
first-launch scroll-viewer lookup. Grok
[review 1](https://github.com/awesomejt/markdown/pull/114#pullrequestreview-6143984966)
at `55757a0` had 0 blockers, 1 concern (probe overhead charged to timings)
and 1 nit (echoed `observed_index`). Both were fixed at `28d29eb` and
re-measured, and evidence was updated at `0130f4e`. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46799351086)
passes, including `windows-native`. These were non-serious
fixes, so no second review was requested; one of three reviews was used.

Release five-run medians (ms): launch 416.30 / 904.14 / 324.85 (prose
1 MiB / 5 MiB / long lines), so both prose profiles still miss D-016 400 ms
(not waived). Verified jumps are 31.6–33.4 ms, at the probe's
two-render-turn floor. See the
[evidence](docs/Windows-Launch-Investigation.md#win-003b-verified-viewport-and-off-screen-jump-evidence).

New **WIN-003E** (after WIN-003D, before WIN-003): the Debug Native AOT
package stalls with idle CPU, including its watchdog thread, when a window
loads ≥ ~512 KiB or throws the probe exception at 256 KiB. Release is
unaffected in repeated runs. No native debugger (cdb/WinDbg) or
dotnet-dump/dotnet-stack is installed on this host; WIN-003E needs one.
Until then `apps/windows/tools/check.py` probes 64 KiB Debug slices.

Validation: `python apps/windows/tools/check.py` passed twice (before and
after review fixes) in Debug, Release and installed-artifact forms;
reporter unit tests (15) and `python tools/check.py common` passed. Node is
at `~/.nvm/versions/node/v24.11.0/bin`, which Git Bash's PATH lacks; add it
for the markdownlint step of `tools/check.py common`.

### Next-task prompt

Use a fresh context. Read the required repository documents, Git status and
authoritative `python tools/project_state.py --file project.yaml inspect`.
Confirm PR #114 merged and `develop` is current and clean. On Windows,
execute **WIN-003C**: profile the 5 MiB render-plan construction interval
(WIN-003A median 208.54 ms), reduce a bounded contributor, and keep
semantic/source, selection, image, cancellation and publication contracts.
Record paired five-run plan and real-window spreads with the WIN-003B
verified probes. Shared-core changes need a separate task. Then WIN-003D
(startup), WIN-003E (Debug stall) and WIN-003. Do not waive D-016 or merge
`main`. **Valid Windows work remains; no platform switch is needed.**

## WIN-003A closeout (PR #113)

Updated: 2026-12-01 (America/Denver). WIN-003A is closed under D-029.
[PR #113](https://github.com/awesomejt/markdown/pull/113) adds opt-in native
Windows launch tracing and records the
[Windows investigation](docs/Windows-Launch-Investigation.md).
Grok [review 1](https://github.com/awesomejt/markdown/pull/113#pullrequestreview-6143261531)
at `2f73361` has 0 blockers, 0 concerns and 2 nits. Both are fixed at
`bc723b9` (duplicate-mark rejection and explicit missing-field errors), with
both threads resolved. No additional review was requested for these minor
fixes under workflow step 7. One of three Grok reviews was used; empty
inline-reply review records are not additional Grok reviews.
[Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46788229139)
passes, including Windows native/core and required `complete`. No live pass
remains; closeout-head CI gates the merge.

On Ryzen 9 5950X / Windows 11 Pro build 26300, five-run warm-launch proxy
medians are 401.22 ms (prose 1 MiB), 886.27 ms (prose 5 MiB) and 300.34 ms
(long lines). Both prose profiles still miss D-016 400 ms. The 5 MiB core
callback is 345.42 ms median (nested parse 272.41, encode 48.68, copy 22.82);
platform render-plan construction is 208.54 ms. Root Loaded arrives around
235 ms from spawn, before loading begins. These are elapsed intervals, not
CPU attribution; no target is waived. The old jump probe lacks target
visibility assertions. Full spreads, source/binary/fixture identities and
presentation limits are in the evidence document.

Validation passed: `python apps/windows/tools/check.py` before and after nit
fixes (Debug/Release 22 core, 22 document, 23 render tests each, trace probes,
smokes, association, restoration and installed artifact/zero handles);
`python tools/check.py all`; six reporter tests; 15 additional exactly-once
trace probes; common/link/Markdown/whitespace checks. Independent read-only
trace and evidence reviews found no material defect.

### Next-task prompt

Use a fresh context for the independent WIN-003B implementation. Read the
required repository documents, Git status and authoritative
`python tools/project_state.py --file project.yaml inspect`. Confirm PR #113
merged and `develop` is current and clean; recover stale state first.
On Windows, execute **WIN-003B**: verify realized viewport text and actual
off-screen end/start/middle jump targets on all three profiles, including
long lines; add wrong-target and timeout probes and correct target reporting.
Do not confuse pipeline/frame proxies with presentation acceptance. Record
five-run native spreads. Then WIN-003C profiles/reduces plan construction,
and WIN-003D investigates startup delay; all precede WIN-003.

Validate unit/integration/native checks before the PR. Wait for Grok across
reviews, inline and conversation comments, including owner-posted reviews
with the confirmed heading. Address findings; request another review only
for significant fixes, with at most three reviews. After approval and green
CI, record one closeout commit, wait for its CI, merge into `develop`, delete
task branches and return to clean current `develop`. Do not merge `main` or
waive D-016. **Valid Windows work remains; no platform switch is needed.**
Cold launch, retained memory, real Narrator, mixed DPI/pacing and clean-machine
SmartScreen evidence remain open before WIN-003 / DESK-002.

## CORE-008 closeout (PR #112)

Updated: 2026-12-01 (America/Denver). CORE-008 is closed under D-029.
[PR #112](https://github.com/awesomejt/markdown/pull/112) profiles the shared
core 5 MiB session and anchor index on x86-64 Linux with Callgrind (no
`perf` on this host). Model validation's dense-ID result is kept, private and
never serialized, on both validated `Document` types. The anchor index
resolves dense `n{i}` IDs arithmetically instead of building a 461k-entry
`HashMap<String, usize>`, and `Builder::add` writes IDs without `format!`.
Model output, goldens, anchor format, fingerprints and the C ABI are unchanged.
Grok [review 1](https://github.com/awesomejt/markdown/pull/112#pullrequestreview-6141965491)
at `67bb1cf` has 0 blockers, 0 concerns and 0 nits; one of three reviews was
used. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46768122736) passes. No live pass remains; closeout-head
CI gates the merge.

Paired five-run medians, prose 5 MiB: first index build 138.00 → 29.81 ms,
`core-probe` parse 262.75 → 251.50 ms, `window-relaunch` 729.79 → 646.82 ms,
`window-launch` 636.54 → 626.63 ms (within noise). D-016 400 ms is still
missed and not waived; `core_callback` (~287–290 ms) remains the largest
interval with no single bounded contributor. Native SHA-256 is SHA-NI
(~2.7 ms). See the
[CORE-008 evidence](docs/Linux-Launch-Investigation.md#core-008-shared-core-anchor-index-and-node-ids).

### Next-task prompt

No agent-executable Linux task remains. LNX-003H (owner manual checklist:
keyboard, window controls, About, live portal pickers, real Orca, CAP-14
mixed-scale displays, optional `drop_caches` series) needs the owner at the
KDE Plasma Wayland desktop. LNX-003I and LNX-003 wait on it. Either the owner
runs LNX-003H on Linux, or switch to macOS for MAC-003E (owner `sudo purge`
cold launch) or MAC-003F (owner manual checks). WIN-003A needs Windows.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1. After
`apps/linux/tools/check.py`, rebuild with `cargo build -p markdown-linux
--release` (no `MARKDOWN_PACKAGED_RUNPATH`) before `measure.py`: the artifact
build leaves its packaged binary at the output path.

## LNX-003G closeout (PR #111)

Updated: 2026-12-01 (America/Denver). LNX-003G is closed under D-029.
[PR #111](https://github.com/awesomejt/markdown/pull/111) adds
`measure.py --cold` for `window-launch` and `window-launch-trace`. It needs
no root: it evicts the app's observed files and a widened set (siblings plus
GTK/GLib/icon/MIME/XKB/theme/fontconfig data, GPU and font caches, module
directories) with `posix_fadvise(DONTNEED)` before each run. Every window
launch row reports the child's major faults and block reads.
Grok [review 1](https://github.com/awesomejt/markdown/pull/111#pullrequestreview-6141126107)
raised 1 concern (the poll misses read-and-close files) and 2 nits, all fixed
at `391cdb3`. Grok [review 2](https://github.com/awesomejt/markdown/pull/111#pullrequestreview-6141198721)
has 0 blockers and 0 concerns; its nit (PR description) is fixed. Two of
three reviews were used. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46758546465)
passes. No live pass remains; closeout-head CI gates the merge.

Application-cold at executable `072abcac…` (min / median / max ms): prose
1 MiB 476.00 / 497.20 / 505.21 and long lines 528.26 / 536.51 / 558.65 are
within 700 ms; prose 5 MiB 775.02 / 791.77 / 820.86 misses, mainly because
of warm `core_callback` (~295 ms) and plan (~67 ms) cost. One exploratory
1,318.1 ms first-eviction sample is unexplained and kept for LNX-003I. See
[evidence](docs/Linux-Release-Evidence.md#lnx-003g-results). D-016 is not
waived.

### Next-task prompt

Read repository instructions, MEMORY.md, HANDOFF.md, Git status and
authoritative `python3 tools/project_state.py --file project.yaml inspect`.
Confirm PR #111 merged and `develop` is current and clean; recover stale
state first. On Linux, execute **CORE-008**: profile the shared core 5 MiB
session (`core-probe single`, app `core_callback` ~295 ms) and the lazy
snapshot anchor index (~137 ms on relaunch) on x86-64, reduce the measured
dominant contributor without changing model output, goldens, anchor format
or the C ABI, and record five-run before/after spreads. CORE-007 enabled the
sha2 `asm` feature only on Apple targets; measure before assuming the Linux
SHA-256 path matters. Validate (core tests, goldens, conformance, Linux
native checks) before the PR; all-host CI must pass. Follow the Grok review
loop within three reviews, then closeout commit, closeout CI, merge, delete
branches, return to clean `develop`. LNX-003H needs the owner at the
desktop; LNX-003I waits on G, H and CORE-008. Report when no valid Linux
task remains. Do not merge `main` or waive unproven budgets.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1. After
`apps/linux/tools/check.py`, rebuild release without
`MARKDOWN_PACKAGED_RUNPATH` before running `measure.py`.

## LNX-003 release evidence split

Updated: 2026-12-01 (America/Denver). The LNX-003 aggregate is split into
focused phases on a `patch/` branch (docs and state only, D-033), mirroring the
MAC-003 split. [Linux-Release-Evidence.md](docs/Linux-Release-Evidence.md)
holds the gap register, the application-cold procedure and the owner
checklist. New tasks and edges in `project.yaml`:

- **LNX-003G**: application-cold launch, agent-run without root
  (`posix_fadvise(DONTNEED)` on the app's file set, major faults and block
  reads as evidence of the treatment).
- **CORE-008**: shared core 5 MiB session (`core_callback` ~295 ms) and lazy
  anchor index (~137 ms) on x86-64 Linux.
- **LNX-003H**: owner checklist (keyboard, window controls, About, portals,
  Orca, CAP-14, optional `drop_caches` series).
- **LNX-003I**: residual disposition, including whether the `after-paint`
  proxy is acceptable D-012 evidence.
- `LNX-003G → LNX-003I`, `LNX-003H → LNX-003I`, `CORE-008 → LNX-003I`,
  `LNX-003I → LNX-003`.

Next on Linux: LNX-003G, then CORE-008. LNX-003H needs the owner. No D-016
target is waived.

## LNX-003F closeout (PR #109)

Updated: 2026-12-01 (America/Denver). LNX-003F is closed under D-029.
[PR #109](https://github.com/awesomejt/markdown/pull/109) adds a relaunch
probe (`relaunch-prepare`, `window-relaunch[-trace]`, `measure.py
window-relaunch[-trace]`). It also builds the anchor index on a scoped worker
thread, alongside the render plan, for loads that restore a saved position.
Grok [review 1](https://github.com/awesomejt/markdown/pull/109#pullrequestreview-6140812532)
at `2d6b3f8` has 0 blockers, 0 concerns and 1 nit, which is deferred to
TODO.md. One of three reviews was used.
[Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46753479424)
passes. No live pass remains; closeout-head CI gates the merge.

Five counterbalanced pairs at 5 MiB: relaunch median 777.34 → 729.45 ms. The
GTK-thread restore went from 149.89 to 24.63 ms; `plan_finished` went from
65.87 to 136.73 ms while it waits for the index. Plain launch is unchanged
(637.36 / 637.72 ms). Every run restored the saved top fragment and selection
at first paint. D-016 is not waived. See
[evidence](docs/Linux-Launch-Investigation.md#lnx-003f-relaunch-anchor-index-off-the-gtk-thread).

LNX-003B–F are complete, so the **LNX-003** aggregate is the only remaining
Linux task. Its description requires splitting into focused phases before
implementation, as MAC-003 was split (PR #103). The remaining gaps are:

- cold launch evidence;
- manual, compositor and screen-reader release checks;
- residual D-016 disposition. The largest contributors are shared core work:
  `core_callback` (~295 ms) and the lazy anchor index (~137 ms on relaunch).

A docs/state split is valid Linux work; the cold and manual phases may need
owner actions (cache eviction with `sudo`, manual checks).

### Next-task prompt

Read repository instructions, MEMORY.md, HANDOFF.md, Git status and authoritative
`python3 tools/project_state.py --file project.yaml inspect`. Confirm the
LNX-003F PR merged and `develop` is current and clean; recover stale state
first. On Linux, split the LNX-003 aggregate into focused phases (cold launch,
manual/compositor/accessibility checks, residual D-016 disposition, and any
shared-core follow-up as a separate CORE task), mirroring the MAC-003 split.
Then execute the first dependency-ready Linux phase that needs no owner
action. Follow the pass lifecycle and native validation; validate before
creating a PR. Wait for Grok across all review channels, including reviews
posted by the owner with the confirmed Grok heading. Address findings, and
request another review only for significant fixes, within the three-review
cap. After approval and passing CI, record one closeout commit, wait for its
CI, merge into `develop`, delete task branches and return to clean current
`develop`. Report when no valid Linux tasks remain and a platform switch is
needed. Do not merge `main` or waive unproven budgets.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1.

## LNX-003E closeout (PR #108)

Updated: 2026-12-01 (America/Denver). LNX-003E is closed under D-029.
[PR #108](https://github.com/awesomejt/markdown/pull/108) was measured at
implementation `c443db6`. Grok [review 1](https://github.com/awesomejt/markdown/pull/108#pullrequestreview-6140337256)
raised 2 concerns and 1 nit, all fixed at `83d2531`: multi-window index builds
and timing-dependent trace validation. Grok [review 2](https://github.com/awesomejt/markdown/pull/108#pullrequestreview-6140407326)
has 0 blockers and 0 concerns; its nit is fixed at `5cc8816`. Two of three
reviews were used. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46748717649)
passes, including Linux native and required `complete`. No live pass remains;
closeout-head CI gates the merge into `develop`.

Profiling attributes about 97% of the LNX-003C 130 ms pre-frame restoration
capture to the first `anchor_at` on a fresh snapshot. That call lazily builds
the shared core's block index. The load-time save now waits for a
blocking-pool thread to build the index, then saves on the GTK thread only if
the window still shows that document. The launch trace rejects restoration
capture before the frame. Five counterbalanced pairs against `3308675`
(same core) give untraced 5 MiB launch medians of 763.64 → 636.21 ms. The
deferred GTK-thread capture now takes 0.17–0.30 ms, after the frame. D-016 is
not waived. All native, artifact and common checks pass; see
[evidence](docs/Linux-Launch-Investigation.md#lnx-003e-restoration-capture-off-the-first-frame).

Created **LNX-003F** (LNX-003E → LNX-003F → LNX-003): relaunch with a saved
position still resolves anchors on the GTK thread before the frame, which
builds the same index. This is established by code inspection only.

### Next-task prompt

Read repository instructions, MEMORY.md, HANDOFF.md, Git status and authoritative
`python3 tools/project_state.py --file project.yaml inspect`. Confirm the
LNX-003E PR merged and `develop` is current and clean; recover stale state
first. Execute LNX-003F on Linux, one dependency-ready task at a time. Follow
the pass lifecycle and native validation; validate before creating a PR. Wait
for Grok across all review channels (reviews, inline and conversation
comments), including reviews posted by the owner with the confirmed Grok
heading. Address findings; request another review only for significant fixes,
respecting the three-review cap. After approval and passing CI, record one
closeout commit, wait for its CI, merge into `develop`, delete task branches
and return to clean current `develop`. Evaluate context before continuing;
otherwise provide a fresh-task prompt carrying these instructions. Report when
no valid Linux tasks remain and a platform switch is needed. Do not merge
`main` or waive unproven budgets.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1. Rebuild the
development release after artifact verification, before running `measure.py`.

## LNX-003D closeout (PR #107)

Updated: 2026-12-01 (America/Denver). LNX-003D is closed under D-029;
[PR #107](https://github.com/awesomejt/markdown/pull/107) reduces long-line
Pango shaping work and adds verified off-screen navigation measurements.
Grok [review 1](https://github.com/awesomejt/markdown/pull/107#pullrequestreview-6139542128)
at `37cd6ce6c394de2bf9c0ac9a053b51f087a954b5` has 0 blockers, 0 concerns and
1 nit. The nit is fixed at `74f494c7be234c6752311256201d2a5f9c8dcb79`
(diagnostic wording only), with the affected native smoke rerun and thread
resolved. No further review was requested. Only one actual Grok review was
used; the empty review record created by our reply is not another Grok review.
[Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46738355282)
passes, including Linux native, core and required `complete`. No live pass
remains; closeout-head CI gates merge into `develop` under the delivery
workflow.

[Evidence and reproduction](docs/Linux-Launch-Investigation.md#lnx-003d-long-line-layout-and-navigation)
cover native debug/release tests, format/Clippy/dependencies, GTK smoke,
association/restoration, relocated/prefix-installed artifact, common checks,
five counterbalanced control/candidate pairs, valid distant long-line jumps,
negative/timeout probes and explicit limited AT-SPI control/candidate inspection.
Measured implementation: `c5a0c55`; candidate executable SHA-256
`ad843716ab4c9d1aaa2e9bf75edc73ec34f45bdc2cafcc0a74bb4c32b14ff6c2`.
The later assertion-message change does not alter reader behavior; these
measurements retain their original source and binary identity.

Controlled long-line launch: 389.04 / 394.50 / 409.12 ms (control median 408.70).
Derived off-screen frame proxy: 143.15 / 143.98 / 147.12 ms (control median
165.22); a separate candidate series includes 150.62 ms. Native Unicode text,
wrapping, selection and roles pass. Both AT-SPI builds retain missing document
role and rejected remote focus/selection under D-035; no new Orca evidence.
No D-016 waiver, presentation compliance or cold-launch result is claimed.

Next on Linux: **LNX-003E**, profiling and reducing synchronous pre-frame
restoration position capture measured by LNX-003C (PR #106, merged at
`d92a826`). Prefer a fresh context for that independent native investigation.
No platform switch is needed while LNX-003E remains valid. Afterwards,
reconcile LNX-003 release evidence and report any owner/host limitation rather
than waiving budgets or inventing evidence.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1. Do not transfer
caches between hosts. Artifact verification leaves a package-layout RUNPATH;
rebuild the development release before running `measure.py`.

### Superseded next-task prompt (LNX-003D)

Read repository instructions, MEMORY.md, HANDOFF.md, Git status and authoritative
`python3 tools/project_state.py --file project.yaml inspect`. Confirm PR #107
merged and `develop` is current and clean; recover stale state first. Execute
LNX-003E on Linux, one dependency-ready task at a time. Follow the pass lifecycle
and native validation; validate before creating a PR. Wait for Grok across all
review channels (reviews, inline and conversation comments), including reviews posted
by the owner with the confirmed Grok heading. Address findings; request
another review only for significant fixes, respecting the three-review cap.
After approval and passing CI, record one closeout commit, wait for its CI,
merge into `develop`, delete task branches and return to clean current
`develop`. Evaluate context before continuing; otherwise provide a fresh-task
prompt carrying these instructions. Report when no valid Linux tasks remain
and a platform switch is needed. Do not merge `main` or waive unproven budgets.

## MAC-003 split closeout (PR #103)

Updated: 2026-11-26 (America/Denver). PR #103 merged under D-029; MAC-003
pass finished **blocked** pending MAC-003E/F/G.

- Evidence: [docs/macOS-Release-Evidence.md](docs/macOS-Release-Evidence.md)
- Join: MAC-003E ∥ MAC-003F → MAC-003G → MAC-003
- Eligible now: **MAC-003E** (cold launch; owner `sudo purge`) and
  **MAC-003F** (owner manual checklist)
- Warm baseline at `5823b1d` still misses D-016 400 ms; cold unmeasured
- `LNX-003A` needs Linux; `WIN-003A` host-blocked until Windows

## Owner actions

1. **MAC-003E:** after release rebuild,

   ```sh
   .build/feas004-venv/bin/python apps/macos/tools/measure.py launch \
     --configuration release --runs 5 --cold
   ```

   Paste the three JSON lines into the evidence doc (admin password for
   `sudo purge`).

2. **MAC-003F:** run the manual checklist in the evidence doc (About,
   VoiceOver properties / 5 MiB end line, real `/Applications` install,
   quarantine/second Mac when available).

## Resume here

```sh
python3 tools/project_state.py --file project.yaml inspect
```

On Linux, select LNX-003E after confirming PR #107 is merged,
`develop` is current and clean, and authoritative state has no recovery work.
On Mac, MAC-003E/F still require the owner actions above.
