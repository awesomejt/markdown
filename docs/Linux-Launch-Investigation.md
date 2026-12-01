# Linux release performance investigation (LNX-003A)

On the named Linux baseline, the current release still misses the D-016 warm
launch target for 5 MiB prose and 1 MiB long lines according to the GTK
frame proxy. The long-line outline activation is also slow, but does not
measure an off-screen jump. The 1 MiB prose warm-launch proxy and both prose jump proxies fall within their
targets in these five-run samples; they do not prove content presentation. No target is waived; cold launch remains unmeasured.

## Host and build

Measured 2026-12-01 on the AMD Ryzen 9 5950X x86-64, CachyOS kernel
7.3.6-3-cachyos, KDE Plasma 6.8.3 on Wayland, GTK 4.24.2, GLib 2.90.2,
Pango 1.58.2, Python 3.14.10, and Rust 1.99.1. The release source is
`d1c04d93e374d6490efe8cb5941cb4fad50ed11e` (after CORE-007); the release
`markdown-linux` SHA-256 is
`e6963db90b8d6f9f25aeaa233ba8e2b5c75e1f8a302b028e787bd51fe9f99b52`,
and packaged `libmarkdown_ffi.so` is
`95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`.
The stock system Rust was newer; the pinned toolchain was installed under the
ignored `build/` directory for this build. The GTK and desktop versions differ
slightly from LNX-002F, so comparisons with those earlier results are not a
controlled estimate of any individual change.

Fixtures were regenerated with `tools/generate_performance_fixtures.py`:
`prose-1mib` SHA-256 `2f28d767468ec3980c286fbf983c732a00601717b9f7343a92ff0e4f4056581e`,
`prose-5mib` `43086da373aa098b0a03817236f52c82d7b5383d7564ee41098e75c58246c715`,
and `long-lines-1mib` `457e4d3a4cc3e1c5afb07d2bc36afae173bb19839a7047450536459318b6cf77`.
The long-line fixture is 1,048,576 bytes with nine newline bytes.

## Five-run results

Each cell is minimum / median / maximum in milliseconds. `window-launch` warms
once, then measures process spawn to the GTK `after-paint` callback after source
publication. `jump-frame` opens a fresh process per run and measures activation
of the last outline entry through the next `after-paint`. Neither callback verifies
that document content or the jump target was realized and shown, and GTK
`after-paint` does not establish compositor presentation. These are timing proxies,
not proof of the D-012 presentation boundary. The long-line fixture has only
one heading at byte zero, so its activation is not an off-screen jump and
cannot establish the D-016 jump result. The warm cache is
not flushed; these are not cold-launch results. The harness reports min, median
and max, and all runs count against the target.

| Fixture | Warm window launch | First jump frame | D-016 result |
| --- | --- | --- | --- |
| Prose 1 MiB | 351.95 / 355.52 / 369.80 | 26.12 / 26.76 / 28.16 | Both proxy values within target (400 / 150 ms) |
| Prose 5 MiB | 731.25 / 750.26 / 756.48 | 24.88 / 25.69 / 27.27 | Launch proxy exceeds 400 ms; jump proxy within 150 ms |
| Long lines 1 MiB | 409.11 / 432.68 / 466.76 | 163.61 / 167.35 / 172.11 | Launch proxy exceeds 400 ms; jump is not off-screen |

The Linux `measure.py` currently emits `target_ms: null` for 5 MiB prose and
claims that fixture is outside the 400 ms target. That conflicts with the
owner-accepted [D-016](../agents/Decisions.md#d-016--initial-desktop-performance-targets),
which explicitly includes 5 MiB prose. The table applies D-016 directly; the
harness's timing values are used, not its target classification. Correct the
harness and its coverage in a focused follow-up before using its target flags
as acceptance evidence. The Rust in-process probe also applies an incorrect
1 MiB limit and labels pipeline timing against warm and cold budgets; it does
not measure process-to-presentation or a cold launch.

## Contributors and limits

A separate warm in-process `launch` probe measures file read, a blocking core
session including copied result and close, then render-plan construction; it
is not the GUI presentation path. Its five-run medians for 1 MiB prose, 5 MiB
prose and long lines were respectively **64.13, 340.33 and 8.32 ms**. The
5 MiB median consists of **284.79 ms** in the session portion and **52.79 ms**
in plan construction (independently summarized medians). Five separate
`core-probe single` runs on 5 MiB prose recorded core parse **234.80 / 237.24 /
238.44 ms**, encode **37.36 / 38.15 / 39.24 ms**, adapter copy **9.69 / 10.07 /
10.30 ms**, and blocking call **285.44 / 288.60 / 289.16 ms**. Core probe
reads the file before timing and excludes session close from its call. These
stage numbers show substantial core and plan costs, but cannot be subtracted
from the separate GUI samples to attribute the remaining presentation time:
the workloads and overlapping execution differ. CORE-007 and the changed host
software are both present, so the difference from LNX-002F is not attributed
to one cause.

For long lines, the same pipeline's **8.32 ms** median is much smaller than
the **167.35 ms** first jump median. Five debugger interruptions at staggered
times during separate `jump-frame` runs gave two main-thread stacks in
HarfBuzz shaping under Pango (`pango_shape_item`; one also included
`pango_layout_get_size`). Earlier interruptions caught graphics initialization.
These are sparse, intrusive stack samples, not a timed profile or proof of the
full delay's cause, but support investigating long-line text shaping/layout.
A Callgrind attempt did not complete in a useful interval on the Wayland
session and was stopped; no Callgrind timing is claimed.

Five in-process refreshes retained position in every run. Their 5 MiB spread
was **283.77 / 378.77 / 426.80 ms**; this is not an end-to-end frame metric.
The original LNX-002F measurements, the unmeasured cold launch and manual
release checks remain documented in [Linux MVP acceptance](Linux-MVP-Acceptance.md).

## Bounded follow-ups

1. Correct Linux measurement target classification for 5 MiB prose and add a
   regression check against the accepted D-016 profiles in both Python and Rust
   reporting. Preserve raw timing boundaries, distinguish pipeline proxies from
   presentation, and report all outliers.
2. Instrument the actual 5 MiB Linux load-to-present path with non-overlapping
   stage timings and assess whether the frame proxy actually displays content;
   optimize the measured dominant contributor in a separately scoped phase. Validate semantics and fresh end-to-end five-run spreads.
3. Investigate bounded long-line native text layout with measured before/after
   launch and outline-activation frames, plus a valid off-screen long-line jump,
   preserving selection, accessibility and text fidelity. Do not infer a fix solely from the sparse debugger samples.
4. Collect cold-launch and manual release evidence in the Linux release
   aggregate; cache eviction requiring elevated privilege needs owner action.

## Reproduce

```sh
python3 tools/generate_performance_fixtures.py
python3 apps/linux/tools/package_core.py --configuration release
cargo build --manifest-path apps/linux/Cargo.toml --workspace --locked --target-dir build/linux/target --release
python3 apps/linux/tools/measure.py window-launch --configuration release --runs 5
python3 apps/linux/tools/measure.py jump-frame --configuration release --runs 5
python3 apps/linux/tools/measure.py launch --configuration release --runs 5
python3 apps/linux/tools/measure.py refresh --configuration release --count 5
build/linux/target/release/core-probe single build/fixtures/performance/prose-5mib.md
```

Run the last command five times for the core spread. The release build and
measurements require the repository-pinned Rust toolchain and a native graphical
Wayland session. For the exploratory stack samples, launch the same release
binary under GDB with `--measure jump-frame` and the long-line fixture, interrupt
at staggered times, and inspect `thread apply all bt`; debugger scheduling can
change the sampled phase and cannot provide budget evidence.
