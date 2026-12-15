# Linux release evidence (LNX-003)

Tracks unwaived Linux performance, cold launch, presentation, accessibility,
display and manual release gaps carried from
[LNX-002](Linux-MVP-Acceptance.md#what-remains-open) into DESK-002 through
LNX-003. No numeric target is waived here. LNX-003A–F and CORE-008
investigated and reduced the warm launch, long-line and relaunch paths; their detail stays in
[Linux-Launch-Investigation.md](Linux-Launch-Investigation.md). The remaining
work is split into focused delivery phases, mirroring the macOS split in
[macOS-Release-Evidence.md](macOS-Release-Evidence.md).

## Delivery split

| Phase | Scope | Status |
| --- | --- | --- |
| LNX-003A | Warm launch and jump investigation | Done (PR #104) |
| LNX-003B | D-016 profile and proxy reporting | Done (PR #105) |
| LNX-003C | 5 MiB load-to-present attribution | Done (PR #106) |
| LNX-003D | Long-line layout and verified off-screen jump | Done (PR #107) |
| LNX-003E | Restoration capture off the first frame | Done (PR #108) |
| LNX-003F | Relaunch anchor index off the GTK thread | Done (PR #109) |
| LNX-003G | Application-cold launch measurement (D-016 700 ms) | Done (PR #111) |
| CORE-008 | Shared core 5 MiB session and anchor index cost | Done (PR #112) |
| **LNX-003H** | **Owner manual, screen-reader and display checklist** | Pending (owner) |
| **LNX-003I** | **Residual D-016, presentation and display disposition** | Pending |
| LNX-003 | Aggregate closeout when G–I clear or are owner-decided | Waiting on I |

Joins: `LNX-003G → LNX-003I`, `LNX-003H → LNX-003I`, `CORE-008 → LNX-003I`,
and `LNX-003I → LNX-003`. The existing `LNX-003D → LNX-003` and
`LNX-003F → LNX-003` edges remain. G, H and CORE-008 do not depend on each
other. G and CORE-008 run on this host without owner action; H needs the
owner at the desktop.

## Gap register

Values are min / median / max in ms from the latest five-run series on the
named host (AMD Ryzen 9 5950X, CachyOS, KDE Plasma 6.8 Wayland, GTK 4.24).
Every launch value is a GTK `after-paint` proxy, not compositor presentation.

| Gap | Target / expectation | Current evidence | Owner |
| --- | --- | --- | --- |
| Warm launch, prose 1 MiB | D-016 ≤ 400 ms | 351.95 / 355.52 / 369.80 (LNX-003A); proxy within | LNX-003I (presentation only) |
| Warm launch, prose 5 MiB | D-016 ≤ 400 ms | 606.77 / 626.63 / 627.30 ([CORE-008](Linux-Launch-Investigation.md#core-008-shared-core-anchor-index-and-node-ids)); misses | LNX-003I |
| Warm relaunch with saved position, prose 5 MiB | D-016 ≤ 400 ms | 637.00 / 646.82 / 654.20 (CORE-008); misses | LNX-003I |
| Warm launch, long lines 1 MiB | D-016 ≤ 400 ms | 394.01 / 398.71 / 415.73 traced (LNX-003G warm series); two runs over | LNX-003I |
| Verified off-screen long-line jump | D-016 ≤ 150 ms | 143.26 / 146.22 / 150.62 (LNX-003D); one run over | LNX-003I |
| Prose outline jumps | D-016 ≤ 150 ms | ≤ 28.16 ms (LNX-003A); target movement not verified for prose | LNX-003I |
| Application-cold launch | D-016 ≤ 700 ms, ≥ 5 runs, explicit cache treatment | Prose 1 MiB 505.21 and long lines 558.65 max, within; prose 5 MiB 775.02 / 791.77 / 820.86, misses; one unexplained 1,318.1 ms first-eviction sample ([LNX-003G](#lnx-003g-results)); not re-measured after CORE-008 | LNX-003I |
| Compositor presentation boundary (D-012) | First presented frame of content | `after-paint` proxy with mapped-text checks only | LNX-003I |
| Shared core session and anchor index | Largest measured contributors | Anchor index 138 → 30 ms, off the relaunch critical path; `core_callback` ~287–290 ms remains the largest interval, spread across validation, text and allocation (CORE-008) | LNX-003I |
| Physical keyboard, window controls, About appearance | Manual release check | Agent smokes only | LNX-003H |
| Live desktop portal file and folder pickers | Manual release check | Agent smokes only | LNX-003H |
| Real Orca session | Readable headings, paragraphs, tables, properties | AT-SPI tree checks only; manual Orca pass deferred to post-MVP by owner decision (D-039, extending D-035) | Deferred (D-039) |
| Mixed-scale displays and frame pacing (CAP-14) | Named-host evidence | Unmeasured | LNX-003H, then LNX-003I |
| System-wide cold cache (optional) | Owner `drop_caches` series | Not run; needs `sudo` | LNX-003H |

## LNX-003G — Cold launch scope

D-016 cold launch needs explicit cache treatment. A full system drop
(`echo 3 > /proc/sys/vm/drop_caches`) needs root, and the agent shell has no
passwordless `sudo`. LNX-003G therefore measures an **application-cold**
launch, which an unprivileged process can produce:

1. Observe the files the app uses: the executable, the packaged
   `libmarkdown_ffi.so`, the fixture, and every regular file that three warm
   launches map or hold open (`/proc/<pid>/maps` and `/proc/<pid>/fd`, polled
   every 2 ms).
2. Widen that set, because the poll misses files a launch opens, reads and
   closes quickly. Add every regular file beside an observed file, and
   everything under the GTK, GLib, icon, MIME, XKB, theme and fontconfig data
   directories, the user's fontconfig, GTK, Mesa and NVIDIA caches, and the
   GIO, GTK and gdk-pixbuf module directories. Evicting more than the launch
   needs only makes the result harsher.
3. Before each measured launch, apply `posix_fadvise(POSIX_FADV_DONTNEED)` to
   every file in the set. No warm-up run precedes a cold series.
4. Record per-run major page faults and block input operations from the
   child's resource usage, beside warm runs of the same build. These show
   whether the treatment actually forced storage reads.

Limits to record with the results: clean pages that other running processes
map (glibc, Mesa, fonts used by the desktop shell) stay resident, as they
would for a real launch on a running desktop. Files outside the widened set
that a launch reads and closes between polls stay warm. On this kernel, an
unprivileged user cannot read residency for system files it does not own
(`cachestat` and `mincore` refuse or pretend), so the fault and block counts
are the evidence. This series is not a post-boot or system-wide cold result;
the optional owner `drop_caches` series in LNX-003H covers that case.

Report spawn to `after-paint` with mapped viewport text checks
(`window-launch-trace`) for all three D-016 profiles against 700 ms. Keep every
sample; leave `meets_target` null because the boundary is still a proxy.

### LNX-003G results

Measured 2026-12-01 on the named host: AMD Ryzen 9 5950X, 62 GiB RAM, NVIDIA
GeForce RTX 4080 (open kernel module 620.73.04), Crucial MX500 SATA SSD (ext4),
CachyOS kernel 7.3.6-3-cachyos, KDE Plasma 6.8.3 Wayland, GTK 4.24.2,
GLib 2.90.2, Pango 1.58.2, Python 3.14.10, pinned Rust 1.99.1. The release
build of `develop` at `12e3ec8` has executable SHA-256
`072abcac033721ae8c37d425482b0d7eeea01939af0397e26a19d3b3a22def9a` (the
LNX-003F candidate) and `libmarkdown_ffi.so`
`95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`. Fixture
hashes match [LNX-003A](Linux-Launch-Investigation.md#host-and-build).

```sh
python3 apps/linux/tools/measure.py window-launch-trace --configuration release --runs 5
python3 apps/linux/tools/measure.py window-launch-trace --configuration release --runs 5 --cold
```

The warm series ran first, then the cold series with the widened set, each
across all three profiles. Every run showed mapped viewport text matching its
plan fragments. Cells are min / median / max spawn to `after-paint` in ms; no
sample was removed.

| Profile | Warm (400 ms) | Application-cold (700 ms) | Cold proxy within 700 ms |
| --- | --- | --- | --- |
| Prose 1 MiB | 334.30 / 340.59 / 349.16 | 476.00 / 497.20 / 505.21 | yes |
| Prose 5 MiB | 626.22 / 632.52 / 640.57 | 775.02 / 791.77 / 820.86 | no |
| Long lines 1 MiB | 394.01 / 398.71 / 415.73 | 528.26 / 536.51 / 558.65 | yes |

Cold samples in run order: prose 1 MiB 501.60, 480.77, 505.21, 497.20,
476.00; prose 5 MiB 820.86, 775.02, 791.77, 797.86, 782.36; long lines
558.65, 533.07, 536.51, 538.26, 528.26. Warm long-line samples were 415.73,
400.77, 394.01, 398.71 and 396.72, so two of five exceed 400 ms.

The cache treatment took effect. The observed set held 166–170 files
(467–472 MiB, mostly GPU driver libraries); the widened set held about 79,200
files (about 12 GiB). Eleven files per run could not be opened and were
counted as failures. Each cold run had 390–424 major faults and
85,952–101,568 block reads (about 42–50 MiB); every warm run had none.

**Observed-only comparison.** An earlier series on the same build evicted
only the observed set. It gave prose 1 MiB 458.33 / 481.72 / 511.26, prose
5 MiB 751.55 / 770.67 / 791.37 and long lines 515.56 / 525.65 / 547.23 ms,
with 389–392 major faults and 88,000–98,672 block reads. Widening the set
added about 5% more block reads, about 30 more major faults and 11–21 ms at
the median. The poll did miss some read-and-close files, as review 1
suspected, but no verdict changed.

Most of the cold penalty falls before the core starts. Cold minus warm
medians for prose 5 MiB, from the same-session series: `spawn_to_probe`
+44.7 ms (dynamic loading), `activated` +40.6 ms, `open_requested` +42.4 ms
(window construction), `read_finished` +11.6 ms (5 MiB fixture read) and
`core_callback` +7.9 ms. The 1 MiB profiles show the same three startup
intervals growing by 39–62 ms each. Prose 5 MiB misses 700 ms mainly because
of its warm cost: `core_callback` (294.77 ms warm median) and `plan_finished`
(66.86 ms), which CORE-008 and LNX-003I own.

**Unexplained outlier.** An exploratory prototype run before both series, on
the same build, recorded one cold prose 1 MiB launch at **1,318.1 ms**,
nearly three times the series and well over 700 ms. It was the first
eviction on this host; the prototype's two later cold runs took 463.4 and
459.0 ms. Neither series reproduced it, including the first widened
eviction. Its cause is not isolated. It may be a first-time cost that a
real first launch after boot or update also pays, so the 1 MiB "within
700 ms" results do not cover that case. LNX-003I must weigh it with the
optional system-wide series in LNX-003H. No D-016 target is waived.

## LNX-003H — Owner manual release checklist

Run against the release build or the relocated development artifact from
`apps/linux/tools/check.py`, on the named host, in a KDE Plasma Wayland
session. Record dated pass, fail or blocked notes. A finding that needs a
product change becomes a focused follow-up task.

| # | Check | How | Result |
| --- | --- | --- | --- |
| 1 | Physical keyboard | Open, outline, find, workspace and preferences shortcuts from the [manual shell check](../apps/linux/README.md#manual-shell-check) | _pending_ |
| 2 | Window controls | Minimize, maximize, resize, close and a second window | _pending_ |
| 3 | About appearance | Version, `model-v2 (ABI v1, anchor v1)`, core package id and source commit; no filesystem paths | _pending_ |
| 4 | Portal pickers | Open a file and a folder through the live desktop portal | _pending_ |
| 5 | Orca reading | With Orca running, read headings, a paragraph, a table and the Properties expander; note any 5 MiB pause | _deferred (D-039, 2026-12-14)_ |
| 6 | Mixed-scale display (CAP-14) | Move a 5 MiB document between monitors at different scales; note blur, relayout and scrolling smoothness | _pending_ (blocked if only one display) |
| 7 | Optional system-wide cold series | With `sudo`, drop caches before each of five `window-launch-trace` runs per profile, using the LNX-003G procedure | _optional_ |

## LNX-003I — Residual disposition inputs

After G, H and CORE-008 land, LNX-003I takes each still-open row in the gap
register to a focused successor task or an explicit owner decision in
`agents/Decisions.md`. That includes whether a GTK `after-paint` proxy with
mapped-text checks is acceptable evidence for D-012 presentation, or whether a
compositor presentation-time measurement is required. Rebaseline warm launch
on the same software stack before asking for a decision.

## Relationship to DESK-002

DESK-002 stays blocked on MAC-003, WIN-003 and LNX-003. Closing LNX-003 needs
G–I evidence or owner decisions, recorded here. It does not waive macOS or
Windows release evidence.
