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
| **WIN-003J** | **Application-cold launch measurement (D-016 700 ms)** | Pending |
| **WIN-003K** | **Warm relaunch of a restored session** | Pending |
| **WIN-003L** | **Whole-window retained memory across repeated sessions** | Pending |
| **WIN-003M** | **Scroll frame-pacing proxy** | Pending |
| **WIN-003N** | **Owner manual, Narrator, display and clean-machine checklist** | Pending (owner) |
| **WIN-003O** | **Residual D-016, memory, presentation and display disposition** | Pending |
| WIN-003 | Aggregate closeout when J to O clear or are owner-decided | Waiting on O |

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
RTX 4080. Each value is min / median / max in ms from the latest five-run
series. Every launch value is an in-process frame proxy: WinUI layout, two
`CompositionTarget.Rendering` turns and `DwmFlush`, with verified fragment 0
viewport text. It is not physical display latency.

| Gap | Target / expectation | Current evidence | Owner |
| --- | --- | --- | --- |
| Warm launch, prose 1 MiB | D-016 ≤ 400 ms | `external-launch` 303.04 / 321.75 / 324.97, within; `window-launch` 404.79 / 407.15 / 433.65, misses ([WIN-003D](Windows-Launch-Investigation.md#win-003d-startup-before-file-loading)) | WIN-003O (probe choice) |
| Warm launch, prose 5 MiB | D-016 ≤ 400 ms | `external-launch` 603.79 / 611.87 / 622.58; `window-launch` 816.38 / 821.33 / 833.47; both miss (WIN-003D) | WIN-003O |
| Warm launch, long lines 1 MiB | D-016 ≤ 400 ms | `external-launch` 284.58 / 288.02 / 296.76; `window-launch` 312.25 / 318.90 / 330.36; within (WIN-003D) | WIN-003O (confirm) |
| Which probe is warm-launch release evidence | Owner decision | `external-launch` follows the production input path; `window-launch` opens from root `Loaded` | WIN-003O (owner) |
| Warm relaunch of a restored session | D-016 ≤ 400 ms | Not measured. Restored sessions open after window construction and are not prefetched (WIN-003D). Smoke and relaunch checks verify position only | WIN-003K |
| Verified off-screen jumps | D-016 ≤ 150 ms | ≤ 33.37 ms on all profiles, end/start/middle verified ([WIN-003B](Windows-Launch-Investigation.md#win-003b-verified-viewport-and-off-screen-jump-evidence)) | WIN-003O (confirm) |
| Cold launch | D-016 ≤ 700 ms, ≥ 5 runs, explicit cache treatment | Not measured | WIN-003J, then WIN-003O |
| Whole-window retained memory | Repeated-session acceptance (D-016: no numeric budget yet) | In-process `repeated --count 20` only. Per-launch peak working set 165.2 / 391.1 / 118.5 MiB (WIN-003D). Not a whole-window or leak proof | WIN-003L, then WIN-003O |
| Scroll frame pacing | Requirements metric | Not measured | WIN-003M, then WIN-003O |
| Presentation boundary (D-012) | First presented frame of content | Frame proxy with verified viewport text | WIN-003O |
| Shared core 5 MiB cost | Largest measured contributor | About 358 ms of core work and 143 ms of plan construction after the read (WIN-003C/D) | WIN-003O |
| Full Narrator pass | Headings, paragraphs, tables, task lists, properties expander | UIA structure and automated smoke checks only | WIN-003N |
| Physical keyboard, window controls, About | Manual release check | Agent smokes only | WIN-003N |
| Mixed-DPI monitor moves | CAP-14 named-host evidence | Unmeasured | WIN-003N, then WIN-003O |
| Clean second machine and SmartScreen | Downloaded ZIP with Mark of the Web, install, launch, uninstall | Installed-artifact checks on the development host only | WIN-003N |
| System-wide cold cache (optional) | Owner admin standby-list purge series | Not run; needs elevation | WIN-003N |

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

## WIN-003K — Restored-session relaunch scope

Add a measurement mode that launches the app with isolated restoration
state containing a saved document and reading position. Time it to the first
frame that shows the restored top fragment's verified text, without a
document argument. Cover all three profiles, with the position near the
start and deep in the document. Report the time against 400 ms, with five
runs and their spread, plus the same stage marks as `external-launch-trace`.
If the restored session misses where `external-launch` passes, scope how to
read restoration state before WinUI starts, as a separate change.

## WIN-003L — Whole-window memory scope

In one real app process, open, reload and close each profile repeatedly:
at least 20 cycles, plus New Window/Close cycles. After a forced collection
at each idle point, sample private bytes, working set, the GC heap, handle
count, GDI/USER object counts and live core handles. Report the baseline,
the per-cycle growth slope and the final retained value. A leak is growth
that keeps rising after the first few cycles. Fix the leak or record it as
a finding. Propose a numeric retained-memory budget for the owner to decide
in WIN-003O. Do not adopt one silently.

## WIN-003M — Scroll frame-pacing scope

In the real window, scroll each profile continuously through a fixed
distance, using page and smooth-wheel input. Record the interval between
`CompositionTarget.Rendering` turns and DWM frame statistics where they are
available. Report frame-time percentiles, the number of frames over 16.7 ms
and 33.3 ms, and realized row churn. This is a compositor-side proxy;
physical pacing and mixed-DPI behavior stay in WIN-003N.

## WIN-003N — Owner manual release checklist

Run against the installed development artifact from
`apps/windows/tools/check.py` on the named host. Record dated pass, fail or
blocked notes. A finding that needs a product change becomes a focused
follow-up task.

| # | Check | How | Result |
| --- | --- | --- | --- |
| 1 | Physical keyboard | Open, Reload, find, outline, text scale, theme, select all and copy shortcuts | _pending_ |
| 2 | Window controls | Minimize, maximize, snap, resize, close, New Window and a second instance | _pending_ |
| 3 | About appearance | Version, model/ABI/anchor versions, core package id and source commit; no filesystem paths | _pending_ |
| 4 | Narrator reading | With Narrator on, read headings by level, a paragraph, a table, a task list and the properties expander; note any pause on 5 MiB | _pending_ |
| 5 | Mixed-DPI moves (CAP-14) | Set one display to a different scale, move a 5 MiB document between displays, and scroll; note blur, relayout and smoothness | _pending_ |
| 6 | Clean second machine | Download the release ZIP with Mark of the Web on a machine (or Windows Sandbox) without the SDKs; run `install.ps1`, note SmartScreen and execution-policy prompts, launch, open a document, uninstall | _pending_ (blocked without a second machine or Sandbox) |
| 7 | Optional system-wide cold series | From an elevated shell, empty the standby list before each of five runs per profile, using the WIN-003J procedure | _optional_ |

## WIN-003O — Residual disposition inputs

After J to N land, WIN-003O takes each open row of the gap register to a
focused follow-up task or an explicit owner decision in `agents/Decisions.md`.
That includes four decisions. First, which launch probe is the warm-launch
release evidence. Second, whether the frame proxy with verified viewport text
is acceptable evidence for D-012 presentation. Third, how to treat the prose
5 MiB warm miss and any cold miss. Fourth, the retained-memory budget. Before
asking for a decision, rebaseline warm launch on the same software stack.

## Relationship to DESK-002

DESK-002 stays blocked on MAC-003, WIN-003 and LNX-003. Closing WIN-003 needs
evidence from J to O or owner decisions, recorded here. It does not waive
macOS or Linux release evidence.
