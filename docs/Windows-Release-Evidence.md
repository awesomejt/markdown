# Windows release evidence (WIN-003)

This document tracks the Windows performance, cold launch, memory,
accessibility, display and installation gaps that
[WIN-002](Windows-MVP-Acceptance.md#owner-approved-aggregate-boundary)
carried, unwaived, into DESK-002 through WIN-003. No numeric target is waived
here. WIN-003A to WIN-003I investigated and reduced the warm launch,
render-plan, startup and reading-position paths. They also fixed the Debug
stall, the smoke failures and the Native AOT advisory. Their detail stays in
[Windows-Launch-Investigation.md](Windows-Launch-Investigation.md). The
remaining work is split into focused delivery phases, following the
[macOS](macOS-Release-Evidence.md) and [Linux](Linux-Release-Evidence.md)
splits.

## Delivery split

| Phase | Scope | Status |
| --- | --- | --- |
| WIN-003A | Warm launch and jump investigation | Done (PR #113) |
| WIN-003B | Verified viewport and off-screen jump evidence | Done (PR #114) |
| WIN-003C | Render-plan construction cost | Done (PR #115) |
| WIN-003D | Startup before file loading; production external-input path | Done (PR #116) |
| WIN-003E | Debug Native AOT window stall | Done (PR #117) |
| WIN-003F | External-edit top-line drift | Done (PR #118) |
| WIN-003G | Native AOT Brotli advisory | Done (PR #119) |
| WIN-003I | Stale-load smoke failures | Done (PR #119) |
| WIN-003H | Intra-row reading position | Done (PR #121) |
| WIN-003J | Application-cold launch measurement (D-016 700 ms) | Done ([results](#win-003j-results)) |
| WIN-003K | Warm relaunch of a restored session (D-016 400 ms) | Done ([results](#win-003k-results)) |
| WIN-003L | Whole-window retained memory across repeated sessions | Done ([results](#win-003l-results)) |
| WIN-003M | Scroll frame-pacing proxy | Done ([results](#win-003m-results)) |
| WIN-003N | Owner manual, display and checklist evidence (D-039 deferrals) | Done ([results](#win-003n--owner-manual-release-checklist)) |
| WIN-003O | Residual D-016, memory, presentation and display disposition | Done ([evidence and owner decisions](#win-003o--residual-disposition-inputs)) |
| WIN-003 | Aggregate Windows MVP evidence | Done ([closeout](#win-003-aggregate-closeout)) |

Joins: `WIN-003J`, `WIN-003K`, `WIN-003L`, `WIN-003M` and `WIN-003N` each lead
to `WIN-003O`, and `WIN-003O → WIN-003`. The existing `WIN-003H → WIN-003`
edge remains. J to N do not depend on each other. J, K, L and M run on this
host without owner action. N needs the owner at the desktop, and some of its
rows need a second machine.

Host limits on 2026-12-03: the agent shell is not elevated, so it cannot
empty the system standby list. Windows Sandbox is not installed, and turning
it on needs elevation. Three 2560 × 1440 displays are attached; whether their
scale factors differ is not recorded, and the owner controls those settings.

## Gap register

The host is the AMD Ryzen 9 5950X, Windows 11 Pro build 26300, NVIDIA GeForce
RTX 4080. Three-value timings give min / median / max in ms. Launch times
run from process spawn through WinUI layout, two
`CompositionTarget.Rendering` turns and `DwmFlush`. Launch probes verify
fragment 0 viewport text and restoration probes verify the saved top
fragment. Physical display latency remains unmeasured.

Fresh-launch rows use the dedicated batch. In the restored-session batch,
separate fresh `external-launch` runs on the same binary also verified
viewport text. Across both batches the prose medians ranged from
312.21 to 361.25 ms (1 MiB) and 644.53 to 745.87 ms (5 MiB). The 5 MiB
fresh maximum was 763.86 ms across all series. Use both batches when
comparing later measurements. [Both sets of spreads](#win-003o-restored-session-rebaseline).

| Gap | Target / expectation | Current evidence | Owner |
| --- | --- | --- | --- |
| Warm launch, prose 1 MiB | D-016 ≤ 400 ms | `external-launch` 305.75 / 312.21 / 326.63, within; diagnostic `window-launch` 387.29 / 396.79 / 408.25, misses ([WIN-003O](#win-003o-warm-launch-rebaseline)) | Within on primary probe (D-040) |
| Warm launch, prose 5 MiB | D-016 ≤ 400 ms | `external-launch` 628.09 / 644.53 / 650.22; `window-launch` 811.38 / 829.50 / 851.87; both miss (WIN-003O) | DESK-003K (D-040) |
| Warm launch, long lines 1 MiB | D-016 ≤ 400 ms | `external-launch` 285.13 / 287.80 / 291.19; `window-launch` 296.48 / 302.54 / 307.32; both within (WIN-003O) | Within on primary probe (D-040) |
| Which probe is warm-launch release evidence | Owner decision | `external-launch` follows the production input path; `window-launch` opens from root `Loaded` | `external-launch` primary (D-040) |
| Warm relaunch of a restored session | D-016 ≤ 400 ms | [WIN-003O repeat](#win-003o-restored-session-rebaseline): all long-line runs within 400 ms, two of 20 prose 1 MiB runs over (403.66 and 420.18 ms), all prose 5 MiB runs over (max 1,100.08 ms) | DESK-003K (5 MiB and intermittent 1 MiB misses, D-040) |
| Verified off-screen jumps | D-016 ≤ 150 ms | ≤ 33.37 ms on all profiles, end/start/middle verified ([WIN-003B](Windows-Launch-Investigation.md#win-003b-verified-viewport-and-off-screen-jump-evidence)) | Within on accepted proxy (D-040); physical timing in DESK-003L |
| Cold launch | D-016 ≤ 700 ms, ≥ 5 runs, explicit cache treatment | Application-cold `external-launch` (WIN-003J): prose 1 MiB 494.50 / 502.55 / 504.47 and long lines 458.03 / 479.48 / 482.28, within; prose 5 MiB 688.06 / 698.82 / 729.59, misses (2 of 5 over). `window-launch` misses prose 5 MiB at 969.83 / 983.86 / 1,020.62. System-wide cold was unmeasured and `meets_target` is null | DESK-003K (5 MiB application-cold miss, D-040) |
| Whole-window retained memory | Repeated-session acceptance (D-016 has no numeric memory budget) | [WIN-003O repeat](#win-003o-retained-memory-repeat): all closed windows, readers and loaders collected; zero core handles at idle. Private bytes peak at 121.52 / 173.60 / 98.00 MiB (prose 1 MiB / prose 5 MiB / long lines). Prose 1 MiB still grows at 71.24 KiB per document cycle late in the 160-cycle series, above the 64 KiB/cycle DESK-003M evaluation threshold. GC heap grows about 2 KiB and kernel handles about 2 per closed window | Residue accepted for MVP (D-041); DESK-003M |
| Scroll frame pacing | Requirements metric | 30 verified proxy runs: medians near 16.7 ms; 5 MiB has 9 intervals over 33.3 ms, maximum 37.31 ms. DWM timing succeeds but sparse counters do not establish physical pacing ([WIN-003M](#win-003m-results)) | Proxy accepted for MVP (D-040); physical pacing in DESK-003L |
| Presentation boundary (D-012) | First presented frame of content | Frame proxy with verified viewport text | Proxy accepted for MVP (D-040); physical timing in DESK-003L |
| Shared core 5 MiB cost | Largest measured contributor | About 358 ms of core work and 143 ms of plan construction after the read (WIN-003C/D) | DESK-003K |
| Full Narrator pass | Headings, paragraphs, tables, task lists, properties expander | UIA structure and automated smoke checks only; manual Narrator pass deferred to post-MVP by owner decision (D-039) | Deferred (D-039) |
| Physical keyboard, window controls, About | Manual release check | Verified 2026-12-14 on installed `6aea45a-dirty`: window controls, About, Open/Reload/Select All/Copy/Sidebar/Recents/Find Next-Prev pass; Dark theme (`DESK-003E`), Settings DPI clipping (`DESK-003C`), `Ctrl++`/`Ctrl+-` + stray `Ctrl+O` tooltip (`DESK-003F`), Find focus theft + Escape deselect (`DESK-003J`), sidebar selection sync (`DESK-003D`) and NAS/UNC rejection (`DESK-003B`) logged post-MVP | Done (`DESK-003B`–`J`) |
| Mixed-DPI monitor moves | CAP-14 named-host evidence | Verified 2026-12-14 at 100% vs 150%: transitions cleanly between monitors and snaps to destination scale | Done ([WIN-003N](#win-003n--owner-manual-release-checklist)) |
| Clean second machine and SmartScreen | Downloaded ZIP with Mark of the Web, install, launch, uninstall | Installed-artifact checks on development host only; clean second-machine / Sandbox check deferred to pre-release/post-MVP by owner decision (D-039) | Deferred (D-039) |
| System-wide cold cache (optional) | Owner admin standby-list purge series | Owner skipped the optional series in WIN-003N. The WIN-003J application-cold series covers the app files and fixture | [WIN-003N](#win-003n--owner-manual-release-checklist) |

## WIN-003J — Cold launch scope

D-016 cold launch needs explicit cache treatment. Emptying the system standby
list needs `SeProfileSingleProcessPrivilege`, which the agent shell does not
hold. WIN-003J therefore measures an **application-cold** launch that an
unprivileged process can produce, and records what it covers:

1. Use the production `external-launch` path, and also `window-launch`, across
   all three D-016 profiles. Five runs per profile, with no warm-up before a
   cold series. Keep every sample.
2. Build the app's file set: the executable, the bundled core DLL, the
   Windows App SDK and runtime files in the build directory, and the fixture.
   Evict them before each run with an unprivileged method, then show that it
   worked. Examples are a non-cached open of each file, or copying the
   build to a fresh directory for every run. Show it with per-run hard page
   faults and process read bytes (`GetProcessIoCounters`) beside a warm series
   of the same build.
3. If no unprivileged treatment forces storage reads, record that, and
   leave the measurement to the optional owner series in WIN-003N. Do not
   report a warm series as cold.

Shared system DLLs that other processes map stay resident, as they would
for a real launch on a running desktop. Name that limit with the results.
This is not a post-boot or system-wide cold result. Leave `meets_target`
null while the boundary is still a proxy.

### WIN-003J results

Measured 2026-12-03 on the gap-register host: AMD Ryzen 9 5950X, 64 GiB RAM,
NVIDIA GeForce RTX 4080, Windows 11 Pro build 26300, with the build and
fixtures on a Sabrent Rocket 4.0 2 TB NVMe SSD (NTFS). SDK 10.0.403, Windows
App SDK 2.5.1, pinned Rust 1.99.1. The Release Native AOT build that
`apps/windows/tools/check.py` published from `286760c` (the README edit was
uncommitted) has `Markdown.Windows.exe` SHA-256
`a054018a075c1e335add8db36cef4d22d9da5e8487e22aab8f787a8f50c2a40b` and
`markdown_ffi.dll`
`9634bc22a8b31ab64cbecd4bacb1ae43d2a3da4f47245bf8a33a63084f505099`. Fixture
SHA-256: prose 1 MiB
`2f28d767468ec3980c286fbf983c732a00601717b9f7343a92ff0e4f4056581e`, prose 5 MiB
`43086da373aa098b0a03817236f52c82d7b5383d7564ee41098e75c58246c715`, long lines
`457e4d3a4cc3e1c5afb07d2bc36afae173bb19839a7047450536459318b6cf77`.

```sh
python apps/windows/tools/measure.py external-launch --cache cold --runs 5
python apps/windows/tools/measure.py window-launch --cache cold --runs 5
```

**Cache treatment.** Before each cold run the tool evicts all 301 files in the
build directory (176 MiB) and the fixture. It opens each file for write
access without writing, which purges an unmapped image section, then opens it
non-cached, which purges the data section. A prototype on the same host
showed that either open alone leaves the launch warm: the non-cached open
alone read about 610 pages, the write-access open alone added no time, and
together they read about 10,300 pages and added about 180 ms. No cold series
had a warm-up. After it, the same build ran one warm-up and five warm runs.

Every run showed fragment 0 text in the viewport. Cells are min / median /
max ms from process spawn to the frame proxy; no sample was removed.

| Probe | Profile | Warm (400 ms) | Application-cold (700 ms) | Cold proxy within 700 ms |
| --- | --- | --- | --- | --- |
| `external-launch` | Prose 1 MiB | 312.00 / 316.78 / 332.84 | 494.50 / 502.55 / 504.47 | yes |
| `external-launch` | Prose 5 MiB | 582.22 / 617.53 / 626.15 | 688.06 / 698.82 / 729.59 | no |
| `external-launch` | Long lines 1 MiB | 291.06 / 293.48 / 305.29 | 458.03 / 479.48 / 482.28 | yes |
| `window-launch` | Prose 1 MiB | 382.18 / 397.41 / 400.73 | 558.24 / 568.21 / 576.05 | yes |
| `window-launch` | Prose 5 MiB | 785.07 / 808.94 / 820.76 | 969.83 / 983.86 / 1,020.62 | no |
| `window-launch` | Long lines 1 MiB | 310.18 / 311.21 / 314.29 | 462.08 / 473.71 / 481.52 | yes |

Cold samples in run order, `external-launch`: prose 1 MiB 494.50, 504.47,
495.68, 503.18, 502.55; prose 5 MiB 701.47, 698.28, 688.06, 729.59, 698.82;
long lines 474.30, 481.06, 482.28, 479.48, 458.03. `window-launch`: prose
1 MiB 560.74, 572.12, 558.24, 568.21, 576.05; prose 5 MiB 983.86, 1,020.62,
988.80, 969.83, 978.28; long lines 473.71, 479.12, 462.08, 471.82, 481.52.
An earlier series on the same source, before the native check republished
the build, agreed within about 25 ms per median. Its prose 5 MiB
`external-launch` cold samples were 685.59, 704.00, 688.05, 721.88 and
732.27 ms.

**The treatment took effect.** Every cold run had 1,685–1,718 process hard
faults at the presented viewport, and the system read 10,243–11,370 pages
(about 40–44 MiB) in 1,921–1,982 paging reads. Every warm run had at most 4
hard faults and 16 system page reads. After review, the tool refuses any cold
run whose hard faults do not exceed ten times the warm maximum, and at least
100. A rerun of `external-launch` prose 1 MiB under that rule had a floor of
140; its cold runs had 1,552–1,695 faults, with a median of 492.74 ms. Process read bytes were identical
cold and warm (2,392,954 for the 1 MiB profiles, 6,587,258 for prose 5 MiB),
because the counter includes reads served from the cache. They are recorded,
but they do not tell cold from warm.

**Reading.** Cold adds about 160–190 ms to every profile and probe, which is
the storage cost of the app's own file set. The production `external-launch`
path keeps both 1 MiB profiles within 700 ms with about 200 ms of headroom.
Prose 5 MiB sits at the target: median 698.82 ms, with two of five runs
over it. As in its warm miss, most of that comes from core and plan work on
the 5 MiB document (WIN-003C/D), which WIN-003O dispositions. `window-launch`
opens only after root `Loaded`, so it misses prose 5 MiB by about 280 ms.

**Limits.** Shared system DLLs that other processes map, such as the WinUI
and DirectX system components, stay resident, as on a running desktop. This
is not a post-boot or system-wide cold-cache result; that is the optional
elevated series in WIN-003N. The frame boundary is the in-process proxy, so
`meets_target` stays null. No D-016 target is waived.

## WIN-003K — Restored-session relaunch scope

Add a measurement mode that launches the app with isolated restoration
state containing a saved document and reading position. Time it to the first
frame that shows the restored top fragment's verified text, without a
document argument. Cover all three profiles, with the position near the
start and deep in the document. Report the time against 400 ms, with five
runs and their spread, plus the same stage marks as `external-launch-trace`.
If the restored session misses where `external-launch` passes, scope how to
read restoration state before WinUI starts, as a separate change.

### WIN-003K results

Measured 2026-12-03 on the WIN-003J host and software stack. The Release
Native AOT build that `apps/windows/tools/check.py` published from `fdc9e6c`
(the README edit was uncommitted) has `Markdown.Windows.exe` SHA-256
`46f9ca8de7528a1f5794ac9ebabedc63be62ac38340cb912fccdccd6a8514d36`;
`markdown_ffi.dll` and the fixtures are unchanged from WIN-003J.

```sh
python apps/windows/tools/measure.py restore-launch --runs 5
python apps/windows/tools/measure.py restore-launch-trace --runs 5
```

For each profile and position, `restore-seed` opened the document and
scrolled the target fragment to the top: about 1% into the document (start)
or 90% (deep). It checked that fragment was the first visible row, then saved
the session. Each measured process started with a copy of that isolated
restoration file and no document argument. It was timed to the first frame
whose first visible row was the saved fragment, with verified text. Every
series had one warm-up. A warm `external-launch` series of the same build
followed each one. Cells are min / median / max ms from process spawn to the
frame proxy; no sample was removed.

| Profile | Position (top fragment / fragments) | `restore-launch` | `external-launch` | Restore within 400 ms |
| --- | --- | --- | --- | --- |
| Prose 1 MiB | Start (242 / 24,272) | 321.45 / 323.84 / 336.81 | 300.06 / 302.08 / 315.60 | yes |
| Prose 1 MiB | Deep (21,844 / 24,272) | 322.01 / 327.79 / 340.82 | 301.43 / 316.12 / 319.88 | yes |
| Prose 5 MiB | Start (1,213 / 121,362) | 762.07 / 763.80 / 798.74 | 603.66 / 605.34 / 618.69 | no |
| Prose 5 MiB | Deep (109,225 / 121,362) | 712.40 / 730.84 / 746.01 | 585.62 / 595.00 / 604.72 | no |
| Long lines 1 MiB | Start (20 / 2,049) | 304.99 / 306.62 / 312.15 | 288.34 / 292.22 / 293.65 | yes |
| Long lines 1 MiB | Deep (1,844 / 2,049) | 291.48 / 304.26 / 310.03 | 285.91 / 290.54 / 293.48 | yes |

The `restore-launch-trace` series agreed: medians 324.79 / 327.95 ms for
prose 1 MiB, 750.43 / 749.81 for prose 5 MiB, and 298.19 / 295.55 for long
lines (start / deep). Median stage marks from process spawn:

| Profile, start | Window activated | Restore open | Read done | Core callback | Plan done | Root `Loaded` | Install done |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Prose 1 MiB | 103.41 | 105.12 | 122.21 | 193.09 | 211.53 | 244.54 | 291.06 |
| Prose 5 MiB | 103.98 | 105.59 | 135.14 | 482.83 | 625.86 | 249.84 | 690.51 |
| Long lines 1 MiB | 103.00 | 104.73 | 123.95 | 130.51 | 137.38 | 246.82 | 273.40 |

Deep positions had the same stages within about 20 ms.

**Reading.** A restored session opens its document in `OnLaunched` after the
first window is activated, at about 105 ms. `external-launch` starts reading
right after core validation (WIN-003D). At 1 MiB the plan is ready before
root `Loaded` either way, so restoration costs only 5–25 ms and both 1 MiB
profiles stay within 400 ms at both positions. On prose 5 MiB, parsing and
plan construction (about 520 ms after the open) set the time, so the later
start adds about 135–160 ms. Both paths miss 400 ms there. The scope's
condition, a restored-session miss where `external-launch` passes, did not
occur, so no prefetch change is opened. Reading restoration state before
WinUI starts could recover at most that 135–160 ms on prose 5 MiB, which
would still miss by about 200 ms, as `external-launch` does. WIN-003O takes
that miss with the warm-launch one.

**Defect found and fixed.** The first long-lines runs never presented the
saved row: a session saved at fragment 1844 restored at 1793, and one saved
at 20 restored at 1. The core anchor kept the exact intra-paragraph offset.
`RenderPlan.PositionAtSourceOffset`, however, returned the first fragment
holding any part of the text node and clamped the offset into it. The
fixture's 128 KiB source lines are each one text node split across 256
fragments, so restored sessions, selections and positions kept across a
refresh jumped back to the start of the source line. The mapping now picks
the piece that holds the offset. A render test round-trips every piece
through offsets and exact anchors, and fails on the old mapping.

**Limits.** These are warm launches through the in-process frame proxy, so
`meets_target` stays null. One window with one document was restored; a
restored folder workspace or several windows are not timed. No D-016 target
is waived. Raw rows are in the ignored `build/windows/win003k/`.

## WIN-003L — Whole-window memory scope

In one real app process, open, reload and close each profile repeatedly:
at least 20 cycles, plus New Window/Close cycles. After a forced collection
at each idle point, sample private bytes, working set, the GC heap, handle
count, GDI/USER object counts and live core handles. Report the baseline,
the per-cycle growth slope and the final retained value. A leak is growth
that keeps rising after the first few cycles. Fix the leak or record it as
a finding. Propose a numeric retained-memory budget for the owner to decide
in WIN-003O. Do not adopt one silently.

### WIN-003L results

Measured 2026-12-03 on the WIN-003J host and software stack. The Release
Native AOT build published from this branch has `Markdown.Windows.exe`
SHA-256 `2ea8391bfc6dbb8e4869eaa852e6a7f2c6ee55a0175db9bcdb8b1dffaf52b47e`;
`markdown_ffi.dll` and the fixtures are unchanged from WIN-003J.

```sh
python apps/windows/tools/measure.py window-memory --count 30
python apps/windows/tools/measure.py window-memory --count 80 --profile prose-1mib
python apps/windows/tools/measure.py window-memory --count 80 --profile prose-5mib
```

One app process per profile. The launch window stays empty as an anchor.
Each **document cycle** opens a new window and gives it a fresh capability,
as File > Open does. It waits for the profile's first fragment to be
presented with matching text, then reloads it. An unchanged reload publishes
a copied snapshot at the same generation, with a rebuilt plan; the reader
keeps its rows for that generation. The cycle then waits for the loader's
replaced document and plan and the presented first fragment, and closes the
window. Each **window cycle** opens and closes an empty New Window. The
window cycles follow all the document cycles in the same process.

The idle point after each cycle is three presented frames, then three
rounds of a blocking, compacting gen-2 collection, pending finalizers and
one presented frame. At each idle point the probe samples private bytes,
working set, the GC heap (`GC.GetTotalMemory`) and committed GC memory,
kernel handles, GDI and USER objects, and live core sessions, jobs and
snapshots. Weak references show whether the closed `ReaderWindow`, its
`ReaderControl` and its `DocumentLoader` were collected. A row is rejected
in any of these cases: a closed window survives, a core handle is live at
idle, a window other than the anchor remains, or a cycle did not open and
reload. The slope is the least-squares growth per cycle after five warm-up
cycles. The limits are 64 KiB (private bytes), 8 KiB (GC heap), 0.5
(handles) and 0.25 (GDI, USER) per cycle. A metric is growing when both the
post-warm-up slope and the second-half slope exceed its limit. It is a step
when only the post-warm-up slope does, as a one-time rise to a new level
does.

**Defect found and fixed.** The first runs retained every closed window,
whether it had held a document or not. They also kept its document, render
plan, rows and core-session wrappers. On prose 1 MiB, 20 document cycles
took private bytes from 102.6 to 192.7 MiB and the GC heap from 1.2 to
6.4 MiB, with about 8 more handles per cycle. Cycle time doubled (480 to 938 ms).
Twenty empty-window cycles then added 14.2 MiB of private bytes and
3.9 MiB of GC heap (raw rows: `pre-fix-prose-1mib-20.json`).

The cause was reference cycles across the WinRT boundary. Neither
`DispatcherQueueTimer` nor `Window` takes part in XAML reference tracking.
Their native side holds each event delegate's COM wrapper strongly, so a
handler that captures its owner roots that owner for good. Isolation
showed it:

- A bare `Window` and one with a menu bar and keyboard accelerators were
  collected.
- The same window with a `Closed` or `Activated` handler that captured it
  was not.
- A `ReaderControl` that was constructed and never shown was not collected,
  because of its two timers.

Fixed as follows:

- `ReaderControl`'s auto-scroll and position-restore timers and
  `WorkspaceSearchPanel`'s debounce timer now come from `WeakTimer`. Its
  Tick handler holds the owner weakly and stops the timer once the owner is
  gone.
- `ReaderWindow`'s `Activated` and `Closed` handlers, the app's per-window
  `Closed` handler and `RecentItemsWindow`'s `Closed` handler capture
  nothing and take the window from the sender.
- The shared file-loading thread and the core worker now run each queued
  item in a separate, non-inlined frame. Before, the file loop kept the
  finished job in a loop local while it waited for the next one;
  unoptimized code reports that local as live. The core worker's consuming
  enumerator held its current item across the wait in every build. Either
  kept the last document window reachable until the next load. Only the
  Debug build showed it, in every document cycle.
- `check.py` now runs a three-cycle `window-memory` probe in every profile,
  in Debug and Release, and fails if any closed window, reader or loader
  survives.

**Results after the fix**, 30 cycles of each kind. Private bytes are
baseline / after warm-up / final (max), in MiB. Slopes are whole
post-warm-up / second half, in KiB per cycle. The GC heap and handles are
baseline / final, with the slope per cycle. GDI / USER are final values
(baseline 16 / 41–42).

| Profile | Cycles | Private bytes | Private slope | GC heap | Handles | GDI / USER |
| --- | --- | --- | --- | --- | --- | --- |
| Prose 1 MiB | Document | 89.2 / 111.5 / 113.0 (113.1) | 121 / 307 | 875 / 1,044 KiB, 2.3 | 971 / 1,156, 1.91 | 16 / 45 |
| Prose 1 MiB | Window | 89.2 / 113.3 / 113.3 (113.4) | 2 / 0 | 875 / 1,086 KiB, 1.5 | 971 / 1,208, 1.78 | 16 / 46 |
| Prose 5 MiB | Document | 88.4 / 118.8 / 125.7 (127.6) | 323 / 626 | 878 / 1,032 KiB, 2.0 | 973 / 1,157, 2.10 | 16 / 45 |
| Prose 5 MiB | Window | 88.4 / 129.1 / 129.1 (129.1) | 0 / 1 | 878 / 1,075 KiB, 1.4 | 973 / 1,207, 1.89 | 16 / 46 |
| Long lines 1 MiB | Document | 88.6 / 97.5 / 98.2 (98.3) | 27 / 43 | 878 / 1,007 KiB, 2.1 | 971 / 1,106, 2.05 | 16 / 45 |
| Long lines 1 MiB | Window | 88.6 / 98.3 / 98.3 (98.4) | 0 / −1 | 878 / 1,062 KiB, 2.2 | 971 / 1,164, 1.91 | 16 / 46 |

Every closed window, reader and loader was collected in every cycle. No core
session, job or snapshot was live at any idle point. Median document-cycle
time stayed flat: 449 ms (prose 1 MiB), 1,051 ms (prose 5 MiB) and 366 ms
(long lines).

Thirty cycles put prose private bytes over the limit, so both prose
profiles were rerun for 80 cycles:

| Profile | Cycles | Private bytes | Private slope | GC heap | Handles |
| --- | --- | --- | --- | --- | --- |
| Prose 1 MiB | Document | 89.0 / 107.7 / 112.3 (123.5) | 52 / 73 | 884 / 1,146 KiB, 2.1 | 971 / 1,261, 2.05 |
| Prose 1 MiB | Window | 89.0 / 113.0 / 113.1 (113.1) | 1 / 1 | 884 / 1,257 KiB, 1.4 | 971 / 1,408, 1.92 |
| Prose 5 MiB | Document | 89.2 / 116.4 / 173.4 (173.5) | 913 / 305 | 875 / 1,145 KiB, 2.2 | 971 / 1,251, 2.01 |
| Prose 5 MiB | Window | 89.2 / 173.4 / 173.3 (173.4) | 0 / 0 | 875 / 1,256 KiB, 1.4 | 971 / 1,394, 1.93 |

**Verdict.**

- Private bytes level off; they do not keep rising at the 30-cycle rate.
  Prose 1 MiB averages 112.2, 112.9 and 114.5 MiB over cycles 6–30, 31–55
  and 56–80. It had one 123.5 MiB sample, and the 80-cycle verdict is not
  growing. The last third still rose about 1.6 MiB. Whether that settles is
  left to a longer series in WIN-003O.
- Prose 5 MiB moves in steps. At idle the process held either about 125 or
  about 171 MiB until cycle 46, then about 170–173.5 MiB. After 80 document
  cycles it stayed at 173.3–173.4 MiB through 80 window cycles. The roughly
  45 MiB step is native memory: the GC heap stayed near 1 MiB and no core
  handle was live. It looks like allocator high-water memory from the 5 MiB
  parse and plan, not a retained document. It is not attributed further.
- Two small counts do rise in every series, after warm-up and through 80
  cycles. They are recorded as findings, not fixed:
  - **GC heap: about 1.4–2.3 KiB per closed window**, with or without a
    document. That is about 2 MiB per thousand windows. A `ReaderControl`
    constructed and dropped 20 times without a window left about 2.6 KiB
    each, so part of it is per-control. Its source is not found. The cause
    could be WinRT interop bookkeeping or a smaller app root. It is below the
    8 KiB tolerance.
  - **Kernel handles: about 2 per closed window**, with or without a
    document. Twenty bare WinUI `Window`s with only a `Grid` left 61
    handles (about 3 each), so this is WinUI's own close path. `ReaderWindow`
    adds about 0.1, and `ReaderControl` and `DocumentLoader` add none.
- GDI and USER objects stay flat.

**Proposed budget for WIN-003O.** This is not adopted; the owner decides in
WIN-003O.

1. Every closed window, reader and loader is collected, and no core handle
   is live at idle. `check.py` already enforces this.
2. After at least 20 document cycles, idle private bytes stay at most
   128 MiB for the 1 MiB profiles and at most 192 MiB for prose 5 MiB. That
   is about 10–15% over the observed levels of about 115 and 174 MiB.
3. Private-bytes slope at most 64 KiB per cycle over the second half of an
   80-cycle series.
4. GC heap growth at most 8 KiB per closed window.
5. GDI and USER objects flat.
6. Kernel handles: either accept WinUI's measured close residue of about
   3 per window, or track it upstream. The owner decides.

**Limits.** Each cycle uses one window and one document. Folder workspaces,
find, images and the settings and recent-items windows are not cycled; the
recent-items fix is by the same pattern, but it is not measured. Working
set and committed GC memory are reported without a verdict. Raw rows are in
the ignored `build/windows/win003l/`.

## WIN-003M — Scroll frame-pacing scope

In the real window, scroll each profile continuously through a fixed
distance, using page and smooth-wheel input. Record the interval between
`CompositionTarget.Rendering` turns and DWM frame statistics where they are
available. Report frame-time percentiles, the number of frames over 16.7 ms
and 33.3 ms, and realized row churn. This is a compositor-side proxy;
physical pacing and mixed-DPI behavior stay in WIN-003N.

## WIN-003M results

Measured 2026-12-14 on the gap-register host (AMD Ryzen 9 5950X, 64 GiB RAM,
Windows 11 Pro build 26300, RTX 4080 driver 32.0.16.1088). WMI reports 60 Hz.
Release Native AOT uses SDK 10.0.403 / AOT 10.0.14. Measurement code is
`6b47bb4` (on the CORE-009 `serde_json` 1.0.157 core); the executable SHA-256 is
`8b56615568df4e15835b2d4c84a839bba909d3909d75cd84e14f00b75c25df51`. The checked
development package records `6aea45a-dirty`: the uncommitted change was exactly
the `6b47bb4` pointer-routing fix, and the identity above is the executable
used for all thirty runs.

Reproduce after `apps/windows/tools/check.py`, using the repository Python
and SDK on PATH:

```powershell
python apps/windows/tools/measure.py scroll-page --runs 5
python apps/windows/tools/measure.py scroll-wheel --runs 5
```

Each profile/input series has one unreported warmup and five retained runs in
fresh processes, with isolated preferences/recents/restoration and warm
filesystem caches. The owner kept the desktop idle for exclusive input.
The probe focuses the document and moves the pointer over its viewport with
absolute virtual-desktop `SendInput` moves (a small post-layout nudge, then the
center). It waits up to 2 s for WinUI to deliver a `PointerMoved` inside the
viewport and requires `WindowFromPoint` at that point to resolve to the probe
window before timing; cursor coordinates alone do not prove input routing. It temporarily joins
the foreground input queue for activation, then detaches before sampling.
Losing foreground or moving the pointer fails the probe. Page Down uses a
200 ms cadence; wheel input uses -15 units every 16 ms. These are requested
cadences on the UI dispatcher, so delayed dispatch remains part of the workload.

Sampling stops after a rendering callback observes at least 6,000 DIPs of
native viewport movement; page/animation overshoot is retained. QPC intervals
between `CompositionTarget.Rendering` callbacks measure UI callback pacing,
including pauses between page inputs. Sampled offsets must cover the reported
distance and remain monotonic within 0.5 DIP. Final visible text is checked
after a 400 ms settle and compositor flush. All thirty runs passed. WinUI received
827-829 wheel events per run: 14 runs received every injection and one 5 MiB
run received 827 of 828. Page input is verified by movement and final text.
The validator requires at least 90% wheel delivery. Page reports
now emit `null` for the uninstrumented received-wheel counter; the original
retained page rows contain 0 for that wheel-only counter, not evidence of
undelivered Page Down input. Requested cadences are approximate: system timer
resolution and dispatcher work can stretch `Task.Delay`. These post-review
changes do not alter the measured input/timing path. A stalled-scroll negative probe must exit 1
without a success row.

The row peak is sampled at rendering callbacks; binding/recycle counts include
the final settle. These are churn diagnostics, not exact allocation counts or
a bound on every transient native object. Raw numeric rows and summaries are
retained locally in ignored `build/windows/win003m/route-dec14/`; the
superseded `8d73e7e` series remains in `resume-dec14/`.

### DWM ABI correction and limits

The earlier 2026-12-03 data is superseded. Independent review found the probe
used the unpacked 320-byte size for the packed `DWM_TIMING_INFO`. Both installed
SDK headers (10.0.26100.0 and 10.0.28000.0, `um/dwmapi.h`, `pshpack1.h`)
define a 292-byte structure. A direct runtime check returned `S_OK` for 292
and `MILERR_MISMATCHED_SIZE` (`0x88980090`) for 320. The earlier claim that
DWM statistics were unavailable was a measurement defect, not a host limitation.
The probe now derives `cbSize` from its corrected layout and fails on size or
argument errors. Python rejects those errors, inconsistent success status,
missing wheel delivery and invalid/zero successful DWM counter deltas.

Every retained run returned `S_OK`, roughly 60 Hz, and deltas of 1 for both
`cFrame` and `cRefresh`. These sparse DWM query results do not corroborate the
hundreds of UI callbacks as physical frames. `DwmGetCompositionTimingInfo(NULL)`
is reported as composition-wide timing; it cannot prove per-window presented
or dropped frames. See Microsoft's
[function contract](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/nf-dwmapi-dwmgetcompositiontiminginfo)
and [timing structure](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ns-dwmapi-dwm_timing_info).

### Final distributions

Pooled callback intervals across the five runs (ms). Threshold counts are
callback gaps, not dropped physical frames. No scroll budget or D-016 target
is waived. Physical pacing and mixed-DPI evidence remain WIN-003N; the 5 MiB
gaps remain explicit residual evidence for WIN-003O.

| Input | Profile | p50 | p95 | p99 | Max | >16.7 | >33.3 | Intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| page | prose-1mib | 16.66 | 17.0 | 17.36 | 23.77 | 302 | 0 | 1021 |
| page | prose-5mib | 16.66 | 17.01 | 17.25 | 37.31 | 303 | 5 | 1015 |
| page | long-lines-1mib | 16.66 | 16.76 | 16.87 | 19.67 | 378 | 0 | 1621 |
| wheel | prose-1mib | 16.66 | 17.7 | 18.01 | 19.4 | 1864 | 0 | 4077 |
| wheel | prose-5mib | 16.67 | 17.67 | 18.08 | 35.67 | 1908 | 4 | 4074 |
| wheel | long-lines-1mib | 16.67 | 17.11 | 18.01 | 18.6 | 1813 | 0 | 4064 |

All five runs in order (ms):

| Input | Profile | Run | p50 | p95 | p99 | Max | >16.7 | >33.3 | Intervals | Moved DIPs | Peak rows | Bind / recycle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| page | prose-1mib | 1 | 16.66 | 17.0 | 22.41 | 23.77 | 58 | 0 | 205 | 6354.67 | 44 | 128 / 126 |
| page | prose-1mib | 2 | 16.66 | 17.03 | 17.18 | 17.38 | 56 | 0 | 204 | 6354.67 | 44 | 128 / 126 |
| page | prose-1mib | 3 | 16.66 | 16.99 | 17.42 | 18.27 | 66 | 0 | 204 | 6354.67 | 44 | 128 / 126 |
| page | prose-1mib | 4 | 16.66 | 16.98 | 17.2 | 17.52 | 58 | 0 | 204 | 6354.67 | 44 | 128 / 126 |
| page | prose-1mib | 5 | 16.67 | 16.99 | 17.15 | 17.67 | 64 | 0 | 204 | 6354.67 | 44 | 128 / 126 |
| page | prose-5mib | 1 | 16.66 | 17.03 | 17.24 | 33.93 | 59 | 1 | 203 | 6354.67 | 44 | 128 / 126 |
| page | prose-5mib | 2 | 16.66 | 16.96 | 17.1 | 37.31 | 63 | 1 | 203 | 6354.67 | 44 | 128 / 126 |
| page | prose-5mib | 3 | 16.66 | 16.96 | 17.15 | 34.93 | 65 | 1 | 203 | 6354.67 | 44 | 128 / 126 |
| page | prose-5mib | 4 | 16.66 | 17.01 | 17.2 | 34.51 | 61 | 1 | 203 | 6354.67 | 44 | 128 / 126 |
| page | prose-5mib | 5 | 16.66 | 17.04 | 17.32 | 37.08 | 55 | 1 | 203 | 6354.67 | 44 | 128 / 126 |
| page | long-lines-1mib | 1 | 16.66 | 16.75 | 16.81 | 17.63 | 76 | 0 | 324 | 6164 | 10 | 27 / 23 |
| page | long-lines-1mib | 2 | 16.66 | 16.75 | 16.84 | 17.2 | 64 | 0 | 324 | 6164 | 10 | 27 / 23 |
| page | long-lines-1mib | 3 | 16.67 | 16.75 | 16.83 | 17.03 | 83 | 0 | 324 | 6164 | 10 | 27 / 23 |
| page | long-lines-1mib | 4 | 16.67 | 16.78 | 18.36 | 19.67 | 81 | 0 | 325 | 6164 | 10 | 27 / 23 |
| page | long-lines-1mib | 5 | 16.66 | 16.76 | 16.83 | 17.08 | 74 | 0 | 324 | 6164 | 10 | 27 / 23 |
| wheel | prose-1mib | 1 | 16.66 | 17.77 | 18.05 | 18.37 | 346 | 0 | 815 | 6006.89 | 47 | 120 / 117 |
| wheel | prose-1mib | 2 | 16.67 | 17.69 | 18.01 | 19.4 | 369 | 0 | 815 | 6006.83 | 47 | 120 / 117 |
| wheel | prose-1mib | 3 | 16.67 | 17.69 | 18.0 | 18.4 | 364 | 0 | 816 | 6006.89 | 47 | 120 / 117 |
| wheel | prose-1mib | 4 | 16.66 | 17.68 | 18.04 | 18.96 | 389 | 0 | 815 | 6006.81 | 47 | 120 / 117 |
| wheel | prose-1mib | 5 | 16.67 | 17.66 | 17.96 | 19.25 | 396 | 0 | 816 | 6006.51 | 47 | 120 / 117 |
| wheel | prose-5mib | 1 | 16.67 | 17.65 | 18.11 | 34.59 | 387 | 1 | 815 | 6006.72 | 47 | 120 / 117 |
| wheel | prose-5mib | 2 | 16.67 | 17.64 | 17.99 | 35.67 | 387 | 1 | 813 | 6006.78 | 47 | 120 / 117 |
| wheel | prose-5mib | 3 | 16.68 | 17.68 | 18.08 | 33.26 | 383 | 0 | 815 | 6014.18 | 47 | 120 / 117 |
| wheel | prose-5mib | 4 | 16.66 | 17.68 | 18.07 | 34.14 | 368 | 1 | 814 | 6006.53 | 47 | 120 / 117 |
| wheel | prose-5mib | 5 | 16.67 | 17.65 | 18.24 | 34.72 | 383 | 1 | 817 | 6006.81 | 47 | 120 / 117 |
| wheel | long-lines-1mib | 1 | 16.66 | 17.09 | 18.03 | 18.4 | 354 | 0 | 814 | 6007.1 | 9 | 26 / 23 |
| wheel | long-lines-1mib | 2 | 16.66 | 17.15 | 17.96 | 18.48 | 358 | 0 | 815 | 6014.06 | 9 | 26 / 23 |
| wheel | long-lines-1mib | 3 | 16.67 | 17.13 | 18.0 | 18.41 | 366 | 0 | 812 | 6002.04 | 9 | 26 / 23 |
| wheel | long-lines-1mib | 4 | 16.67 | 17.11 | 18.04 | 18.6 | 368 | 0 | 812 | 6001.19 | 9 | 26 / 23 |
| wheel | long-lines-1mib | 5 | 16.68 | 17.1 | 18.0 | 18.48 | 367 | 0 | 811 | 6006.86 | 9 | 26 / 23 |

### Validation and earlier failed attempts

`apps/windows/tools/check.py` passed Debug, Release and the installed artifact:
22 core, 24 document and 28 render tests per package, smokes, association,
restoration, closed-window release, and full-profile success/negative probes.
`apps/windows/tools/test_measure.py` passes 48 tests, including delivered-wheel
and DWM error regressions. The checker ran on the `6b47bb4` tree with the
current validator, immediately before the thirty-run series.

Earlier attempts remain in `build/windows/win003m/`: zero movement after
1,215 injections, watchdog exits and pointer movement were observed before
exclusive desktop input was confirmed. A later diagnostic stack showed UIA
provider/cache work after computer-use inspection; it is not performance
evidence. Stale hover was hypothesized, not established as the sole cause.
The resumed idle-desktop batch had no failed attempts or discarded outliers.

After the CORE-009 rebase onto `fa8b999`, the native checker's Debug
`scroll-wheel` probe on prose 1 MiB failed: WinUI received 0 of 1,222 wheel
injections and the offset stayed at 0, although the window was foreground and
the cursor was over the viewport. `SetCursorPos` had updated cursor
coordinates without giving the fresh window a pointer hit target. `6b47bb4`
routes the pointer through the input stream and proves delivery as described
above. Three single wheel probes, the full native checker and the thirty-run
series then passed with the owner's confirmed idle desktop; no run failed or
was discarded. That failure is not a timing sample.
No user document content is retained in measurement reports.

## WIN-003N — Owner manual release checklist

Run on **2026-12-14** by the owner against the installed development artifact
(`Markdown-0.1.0-6aea45a6b843-dirty-windows-x64.zip`, installed via `install.ps1`
to `%LOCALAPPDATA%\MarkdownDev`) on the named host (AMD Ryzen 9 5950X, Windows
11 Pro build 26300, RTX 4080). Findings that need product changes are queued as
focused post-MVP tasks (`DESK-003B`–`DESK-003J`, `ADV-006`) per owner direction.

| # | Check | How | Result |
| --- | --- | --- | --- |
| 1 | Physical keyboard | Open, Reload, find, outline, text scale, theme, select all and copy shortcuts | **2026-12-14 (findings logged):** Open (`Ctrl+O`), Reload (`Ctrl+R`/menu), Sidebar (`Ctrl+B`/menu), Open Recent, Select All (`Ctrl+A`), partial/scroll Copy (`Ctrl+C`), Find Next/Prev, Find in Workspace, and `Ctrl+0` + menu Bigger/Smaller work. Findings queued post-MVP: Dark theme leaves white background/title bar (`DESK-003E`), Settings dialog clipped at 150% DPI (`DESK-003C`), `Ctrl++`/`Ctrl+-` shortcuts broken and stray `Ctrl+O` hover tooltip (`DESK-003F`), Find steals focus after first char and Escape does not deselect (`DESK-003J`), manual Open does not sync workspace sidebar selection (`DESK-003D`), and mapped NAS/UNC locations are rejected (`DESK-003B`). |
| 2 | Window controls | Minimize, maximize, snap, resize, close, New Window and a second instance | **2026-12-14 Pass:** Move, resize, minimize, maximize, Windows Snap, close, New Window (menu and shortcut), and launching a second instance work as expected. (Empty-window folder-open hint folded into `DESK-003D`.) |
| 3 | About appearance | Version, model/ABI/anchor versions, core package id and source commit; no filesystem paths | **2026-12-14 Pass:** Help → About dialog works as expected. |
| 4 | Narrator reading | With Narrator on, read headings by level, a paragraph, a table, a task list and the properties expander; note any pause on 5 MiB | **2026-12-14 Deferred (D-039):** Manual screen-reader pass deferred to post-MVP by owner decision; automated UIA checks remain active in CI. |
| 5 | Mixed-DPI moves (CAP-14) | Set one display to a different scale, move a 5 MiB document between displays, and scroll; note blur, relayout and smoothness | **2026-12-14 Pass (100% vs 150%):** Window holds its current size/scale until crossing onto the destination monitor and then snaps cleanly to the destination scale. |
| 6 | Clean second machine | Download the release ZIP with Mark of the Web on a machine (or Windows Sandbox) without the SDKs; run `install.ps1`, note SmartScreen and execution-policy prompts, launch, open a document, uninstall | **2026-12-14 Deferred (D-039):** Deferred to pre-release distribution / post-MVP by owner decision. |
| 7 | Optional system-wide cold series | From an elevated shell, empty the standby list before each of five runs per profile, using the WIN-003J procedure | **2026-12-14 Skipped (optional):** `WIN-003J` application-cold series retained. |

## WIN-003O — Residual disposition inputs

[D-040](../agents/Decisions.md#d-040--windows-mvp-presentation-evidence-and-5-mib-launch-deferral)
selects `external-launch` as primary, keeps `window-launch` diagnostic, and
keeps `restore-launch` as a separate startup path. The owner accepted the
presentation and scroll callback proxies for the Windows MVP. DESK-003L
tracks physical display and pacing measurements. DESK-003K tracks the
5 MiB fresh warm, restored warm and application-cold misses, plus the
intermittent 1 MiB restored-session misses, under the existing D-016
targets after DESK-002.

[D-041](../agents/Decisions.md#d-041--accept-measured-windows-repeated-window-residue-for-mvp)
accepts the measured retained-memory residue for Windows MVP and tracks it
in DESK-003M. The follow-up uses the previously proposed limits as evaluation
thresholds. D-016 has no numeric memory budget. The automated guard
requires each closed window, reader and loader to be collected, with zero
live core handles at idle.

### WIN-003O warm launch rebaseline

Measured 2026-12-14 on the same Ryzen 9 5950X / 64 GiB / Windows 11 Pro
build 26300 / RTX 4080 (driver 32.0.16.1088, WMI 60 Hz) / Sabrent Rocket
4.0 NVMe host as WIN-003M. The unsigned self-contained Release Native AOT
x64 build uses source `bafccdef3a6c`, SDK 10.0.403, Windows App SDK 2.5.1
and Rust 1.99.1. The source-dirty mark comes from the local pass record and
release evidence edits. Executable SHA-256
`688a3af4b292d14dc856fc76a760e8b5f6748578662c4e86db879f2fddb1b40d`.
Core DLL SHA-256
`b9de379bc2dfb7d4f0a0fa5af5f61cb428659604bef02d5ffe83e5b281b74b0d`.
The fixture SHA-256 values match [WIN-003J](#win-003j-results).

```powershell
python apps/windows/tools/check.py
python apps/windows/tools/measure.py external-launch --configuration Release --cache warm --runs 5
python apps/windows/tools/measure.py window-launch --configuration Release --cache warm --runs 5
```

Run serially on the same binary. The recorded series used `--profile` to
group the two modes by fixture and ran `window-launch` first for prose 5 MiB.
Each mode/profile used one planned warm-up and retained five fresh process
runs with warm filesystem caches, isolated settings, recents and restoration,
and verified fragment 0 viewport text. There were no failed or excluded
timed runs. The six summaries are in ignored `build/windows/win003o/`.

| Fixture | `external-launch` min / median / max (ms) | All ≤ 400 ms | `window-launch` min / median / max (ms) | All ≤ 400 ms |
| --- | ---: | --- | ---: | --- |
| Prose 1 MiB | 305.75 / 312.21 / 326.63 | Yes | 387.29 / 396.79 / 408.25 | No |
| Prose 5 MiB | 628.09 / 644.53 / 650.22 | No | 811.38 / 829.50 / 851.87 | No |
| Long lines 1 MiB | 285.13 / 287.80 / 291.19 | Yes | 296.48 / 302.54 / 307.32 | Yes |

The mode choice changes the 1 MiB prose verdict. Even the fastest 5 MiB
production-input run is 228.09 ms over the target. These are comparisons
against the Windows MVP frame-proxy boundary accepted in D-040.

### WIN-003O restored-session rebaseline

The same binary ran `restore-launch --configuration Release --runs 5` for
each fixture. For every profile and position, the probe created an isolated
restoration record, used one warm-up and retained five launches with warm
filesystem caches. It verified the saved top fragment was the first visible
row. A separate series compared fresh external launch. The 1 MiB prose
positions were each repeated once, deep then start, after the first pass
measured a miss at each position.

| Fixture | Position | Restored min / median / max (ms) | Fresh external min / median / max (ms) | Restored over 400 ms |
| --- | --- | ---: | ---: | ---: |
| Prose 1 MiB | Start | 357.37 / 387.97 / 403.66 | 317.30 / 349.51 / 355.23 | 1/5 |
| Prose 1 MiB | Deep | 378.87 / 387.87 / 420.18 | 327.05 / 344.85 / 384.18 | 1/5 |
| Prose 5 MiB | Start | 850.64 / 900.77 / 1,100.08 | 695.63 / 716.06 / 729.63 | 5/5 |
| Prose 5 MiB | Deep | 815.22 / 829.15 / 849.46 | 687.79 / 745.87 / 763.86 | 5/5 |
| Long lines 1 MiB | Start | 303.67 / 331.08 / 347.76 | 303.21 / 326.99 / 357.43 | 0/5 |
| Long lines 1 MiB | Deep | 257.52 / 298.57 / 304.72 | 272.95 / 300.05 / 306.86 | 0/5 |
| Prose 1 MiB (repeat) | Start | 373.83 / 382.23 / 393.55 | 349.66 / 361.25 / 364.00 | 0/5 |
| Prose 1 MiB (repeat) | Deep | 341.11 / 369.67 / 383.78 | 331.95 / 346.90 / 378.21 | 0/5 |

Both initial 1 MiB misses remain in the evidence. All 20 paired 1 MiB
fresh launches stayed within 400 ms. The 5 MiB fresh comparison series in
this batch ran slower than the earlier fresh rebaseline. Both batches are
retained and the cause of the difference was unverified. Raw samples and
verified top fragment indices are in ignored `build/windows/win003o/`.

### WIN-003O retained memory repeat

The same Release build ran one fresh process per fixture with an empty anchor
window. Each process ran open/reload/close document cycles, followed by New
Window/Close cycles without a document. All idle samples passed post-GC
collection and zero-live-core-handle assertions. The memory probe excludes the
first five cycles from its post-warm-up slope. It also fits the second half
of each series separately.

```powershell
python apps/windows/tools/measure.py window-memory --profile prose-1mib --count 160
python apps/windows/tools/measure.py window-memory --profile prose-5mib --count 160
python apps/windows/tools/measure.py window-memory --profile long-lines-1mib --count 80
```

Private-byte peaks are over all idle samples of that cycle type. Private-byte
slopes show post-warm-up / second half in KiB per cycle. GC heap and kernel
handle slopes use the post-warm-up samples. The raw samples and summaries
are retained in ignored `build/windows/win003o/`.

| Fixture | Cycle type | Cycles | Private peak (MiB) | Private slope (KiB/cycle) | GC heap (KiB/cycle) | Kernel handles/cycle |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Prose 1 MiB | Document | 160 | 121.52 | 95.23 / 71.24 | 2.07 | 1.96 |
| Prose 1 MiB | Empty window | 160 | 121.24 | 0.41 / 1.37 | 1.38 | 1.97 |
| Prose 5 MiB | Document | 160 | 173.39 | 352.91 / 31.43 | 2.12 | 2.24 |
| Prose 5 MiB | Empty window | 160 | 173.60 | 0.51 / 1.35 | 1.38 | 1.96 |
| Long lines 1 MiB | Document | 80 | 97.84 | 29.12 / 13.81 | 2.11 | 2.10 |
| Long lines 1 MiB | Empty window | 80 | 98.00 | 0.06 / 0.19 | 1.39 | 1.96 |

All observed peaks fit the proposed 128 MiB ceilings for the 1 MiB fixtures
and 192 MiB for prose 5 MiB. Prose 5 MiB stepped up in the first half and
its late slope fit the proposed 64 KiB/cycle limit. Prose 1 MiB exceeded that
limit even at 160 document cycles, so the earlier small drift persists.
The GC heap fit the proposed 8 KiB/cycle limit. GDI and USER slopes were
within 0.02 objects per cycle of zero. Kernel handles continued to grow
through both document and empty-window series, consistent with WIN-003L's
bare WinUI window control. Folder workspaces, search, images, Settings and
Recent Items were outside this repeat.

### WIN-003O report fingerprints

The following SHA-256 digests identify the retained host reports by filename.
The tables above record the release evidence in the repository.

| Report in `build/windows/win003o/` | SHA-256 |
| --- | --- |
| `external-launch-long-lines-1mib.json` | `d1f5debb1e00cb7d53587f8be60af11859d6b6548086a2f3e692c6ffaa180211` |
| `external-launch-prose-1mib.json` | `19b63444a6e5863cba288c5005ec5ee9d73a0c11908315ac8d77cefaf26e150f` |
| `external-launch-prose-5mib.json` | `f9e5b217c6ea0a6fda05aba3696ac606c12eca9a54e60ac0bd08615379e3bac4` |
| `restore-launch-long-lines-1mib-deep.json` | `04cce93c21401e3c617eb43c413f40d4a75b4e71a5ee0ad0ed351406fe7513a0` |
| `restore-launch-long-lines-1mib-start.json` | `faf6949d4e099c452a7289525a5479f5468898f922d006b7a11e48cda8142d8e` |
| `restore-launch-prose-1mib-deep.json` | `f3432203c5c430cc49afe1edc848fa0c82b5b17ad9d4c7c3b7367b1d82d713ec` |
| `restore-launch-prose-1mib-deep-repeat.json` | `5e2291fd04b9b61008c428bc7aeadc88ffc784a96a7659a2415f11e6a60b54cc` |
| `restore-launch-prose-1mib-start.json` | `de65798e199298284fed0bef303401da9b39c4c31d1b1bd0eff3c1e2bf588196` |
| `restore-launch-prose-1mib-start-repeat.json` | `c67fe13ec70e75ca738c2e7ce889c023f628021e867797bc49a057d0a9fe63c4` |
| `restore-launch-prose-5mib-deep.json` | `7e068927922d5364288694b3a139aac0ead48f60b9fede3b39a9477b929d2ad1` |
| `restore-launch-prose-5mib-start.json` | `3b2f2ae8990c7fdc1eb7f9e8d28edc212cb8fc22501c07361b13daccfe575737` |
| `window-launch-long-lines-1mib.json` | `5a72fb24692aa9818a840f01958bed17d6df49f85d9ac9591c69f6e26004f63a` |
| `window-launch-prose-1mib.json` | `16ba37576772531cd7a047688d4304b7d406e3e527c34ff4d685cc1ead5406df` |
| `window-launch-prose-5mib.json` | `a556cb88f4746fdef9380fdc268314c74c84b9dc1a5c5c99b13da91682a15110` |
| `window-memory-long-lines-1mib.json` | `ba15d6bade04e1ca5e1d26773b23d5bbb27af05db570e121c118aac9d24b6ce7` |
| `window-memory-prose-1mib.json` | `e2822466af73ba9373c62fb5b942570d2141c882401c123f9f9f435327779f4d` |
| `window-memory-prose-5mib.json` | `948321c81584729d7c299973d9b816aa0da13e556961d0504e92ea63d8600862` |

## WIN-003 aggregate closeout

WIN-003 closes on the named Windows host with the measurements and owner
dispositions above. D-039 covers the deferred manual screen-reader and
clean-machine checks. D-040 covers launch and pacing evidence, the retained
D-016 targets and deferred startup misses. D-041 covers the measured
repeated-window memory residue and follow-up thresholds. The local Debug,
Release and relocated installed-artifact suite passed at the measured
source commit. The [WIN-003O PR](https://github.com/awesomejt/markdown/pull/129)
records the evidence validation, review and closeout.

DESK-002 still requires MAC-003 and LNX-003. The Windows follow-ups
DESK-003K/L/M are gated by DESK-002.
