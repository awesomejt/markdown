# Linux release performance investigation (LNX-003A)

On the named Linux baseline, the current release still misses the D-016 warm
launch target for 5 MiB prose and 1 MiB long lines according to the GTK
frame proxy. The long-line outline activation is also slow, but does not
measure an off-screen jump. The 1 MiB prose warm-launch proxy and both prose jump proxies fall within their
targets in these five-run samples; they do not prove content presentation. No target is waived; cold launch remains unmeasured.

The remaining release gaps and their delivery phases (LNX-003G–I, CORE-008)
are tracked in [Linux-Release-Evidence.md](Linux-Release-Evidence.md).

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

The LNX-003A baseline harness incorrectly excluded 5 MiB prose and compared
in-process pipelines with launch budgets. LNX-003B corrects that reporting in
Python and Rust (see [output contract](../apps/linux/README.md#lnx-003b-measurement-reporting)).
All three D-016 profiles now appear in reporting; pipeline timing carries no
launch verdict, and frame proxies never assert presentation compliance. The
table above applies D-016 directly to the historical raw timing samples.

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

## LNX-003B validation

Validated 2026-12-01 on the same named Wayland host and tool versions listed
above, with the pinned Rust 1.99.1 toolchain. No launch target is waived.

- `python3 apps/linux/tools/test_measure.py`: three tests pass, covering all
  three profiles in pipeline, warm frame and outline-activation reporting,
  retained outliers, inclusive target comparisons and invalid run counts.
- `python3 apps/linux/tools/check.py`: passes formatting, Clippy, dependency
  checks, debug/release tests (26 host, 1 reporting, 20 rendering, 20 core
  consumer tests per configuration), native GTK smoke, associations,
  restoration and relocated/prefix-installed artifact verification.
- `python3 tools/check.py common`: passes fixture/schema/conformance checks,
  local links, Markdown lint and whitespace checks.
- After artifact verification, rebuild the development release with
  `cargo build --manifest-path apps/linux/Cargo.toml --workspace --locked
  --target-dir build/linux/target --release` (artifact verification leaves a
  binary linked for its packaged directory layout). Then run each of
  `launch`, `window-launch`, and `jump-frame` using the reproduction commands
  above with `--runs 5`. All nine profile/mode reports were decoded and checked:
  pipeline target/verdict null, frame target 400 ms for all profiles,
  jump reference 150 ms, long-line jump comparison null, and no presentation
  compliance verdict. Three direct Rust `--measure launch` reports also
  identify the accepted profiles and leave launch compliance null.

The native checks emit GTK theme/slider and unavailable accessibility-bus
warnings in this session; this task claims no new screen-reader evidence.
Cold launch, actual content presentation and valid off-screen long-line
navigation remain unmeasured here. LNX-003C and LNX-003D retain that work.

## LNX-003C native launch attribution

Measured 2026-12-01 on the same Ryzen 9 5950X / CachyOS KDE Wayland host,
with kernel 7.3.6-3-cachyos, GTK 4.24.2, GLib 2.90.2, Pango 1.58.2,
Python 3.14.10 and pinned Rust 1.99.1. Implementation source:
`60e1219dfec4a5db16cac0d15c5ab54f4e306c17`. After native artifact verification,
rebuild the development release before measuring (the artifact build changes
its RUNPATH). Executable SHA-256:
`61823665c0eec229f5995cdfcab696f96745c3b09c356e745c65b134e7fbd21d`; linked release core SHA-256:
`95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`; generated 5 MiB prose SHA-256:
`43086da373aa098b0a03817236f52c82d7b5383d7564ee41098e75c58246c715`.

The new opt-in `window-launch-trace` uses the actual capability, background
loader, resource-aware render plan and GTK reader path. Consecutive milestone
intervals partition its wall time; they are not summed worker/UI CPU costs.
In particular, GTK can process its initial frame while the core worker runs.
The core interval includes admission, input copying, parse/model, flat-view
encode, adapter copy and callback dispatch; this task does not separate them.
The plan interval includes callback preparation and resource-aware plan building.
There is no subtraction of the older independent pipeline probe.

Warm each mode once, then run five pairs on the same binary, reversing the
within-pair order on alternate pairs (control/trace, trace/control, and so on).
Do not evict caches or remove outliers. All cells below are min / median / max
in milliseconds.

| Launch boundary | Spread |
| --- | --- |
| Control spawn to after-paint | 761.69 / 784.13 / 829.25 |
| Traced spawn to after-paint | 772.43 / 799.73 / 810.59 |
| Paired trace minus control | -29.52 / 15.07 / 45.01 |

Control runs, in pair order: 765.57, 761.69, 784.13, 829.25, 787.81 ms.
Traced runs: 810.59, 776.76, 772.43, 799.73, 806.41 ms.
The paired difference includes scheduling, cache, graphics and other host noise;
five pairs do not isolate an exact instrumentation cost. Trace collection adds
an enabled check, clocks, a mutex and fixed milestone records. Both modes retain
disabled checks; this comparison does not quantify their cost against the
pre-instrumentation executable. Text/geometry observations and JSON formatting
happen after the timestamp and are excluded from the callback metric. Their
cost remains in the older `in_process_ms` field, which also includes shutdown;
use spawn-to-callback for the launch comparison. No latency improvement is claimed.

| Interval ending at | Meaning since prior milestone | Spread |
| --- | --- | --- |
| `spawn_to_probe` | Process runtime and ABI validation before probe start | 19.69 / 20.36 / 22.29 |
| `activated` | GTK startup and application activation | 67.53 / 68.48 / 71.23 |
| `open_requested` | Window, commands and native reader construction | 123.84 / 129.34 / 137.48 |
| `worker_read_started` | Capability/session setup and worker dispatch | 0.15 / 0.17 / 0.20 |
| `read_finished` | Bounded file read and revision capture | 1.36 / 1.74 / 2.05 |
| `core_callback` | Core submission through completed callback | 304.19 / 322.08 / 326.17 |
| `plan_finished` | Resource-aware render-plan preparation | 66.05 / 67.28 / 71.82 |
| `ui_polled` | Completion delivery and UI polling delay | 0.16 / 3.38 / 10.13 |
| `reader_install_started` | Publication, recovery UI and recents | 0.18 / 0.19 / 0.21 |
| `reader_install_finished` | GTK reader/model installation | 18.93 / 20.20 / 22.13 |
| `load_ui_finished` | Watcher/status and remaining load UI | 0.07 / 0.07 / 0.08 |
| `restoration_position_started` | Enter restoration position capture | 0.00 / 0.00 / 0.00 |
| `restoration_position_finished` | Reading-position capture including anchor generation | 134.10 / 136.05 / 140.32 |
| `load_handled` | Restoration state assembly and serialization/write | 0.14 / 0.16 / 0.17 |
| `frame_hooked` | Probe polling, source observation and hook setup | 1.10 / 1.21 / 1.32 |
| `after_paint` | Next GTK frame through after-paint | 23.12 / 24.13 / 24.84 |

Each run's stages, including the external prefix, reconcile with its total
(to the callback timestamp precision); independently summarized stage medians
need not sum to the median total. Missing or reordered milestones fail the
probe instead of emitting an apparently complete attribution.

The largest measured interval is the core pipeline; shared-core optimization
would need a separate shared phase. A substantial Linux-owned pre-frame stall
is isolated to `reader.save_position` during `save_all_restoration`, not the
restoration JSON write. This establishes the synchronous capture cost, not the
internal distribution between viewport lookup, source mapping and C-ABI anchor
generation. **LNX-003E** now profiles and reduces that capture cost, preserving
latest-generation anchors, selection, reload, external-edit and close/relaunch
restoration. The dependency is LNX-003C → LNX-003E → LNX-003; LNX-003D remains
independently ready. Even eliminating this interval alone would not establish
the 400 ms warm budget, given the remaining measured work. No target is waived.

### Frame-proxy assessment and remaining evidence

Every traced pair had 205 bound text rows and 17 mapped, positive-area labels
intersecting the reader scroll viewport; all those labels' plain text matched
their current-epoch plan fragments. A separate five-run harness invocation
passed the same assertions and stage-total reconciliation. This supports that
the callback follows text-row realization on this fixture. Geometry and label
text do not prove pixels reached the screen, account for occlusion, or establish
compositor presentation timing. No screenshot, GPU presentation feedback, new
screen-reader or rich-block fidelity evidence is claimed. `meets_target` stays
null; the proxy exceeds 400 ms in every final run. The 700 ms cold target,
manual release checks and real presentation evidence remain in LNX-003.

### LNX-003C reproduction and validation

Use the pinned Linux toolchain environment from HANDOFF.md. Passed:

- `python3 apps/linux/tools/test_measure.py`: four reporting tests, including
  raw trace samples, external-prefix reconciliation, retained outliers and
  null presentation verdicts.
- `python3 apps/linux/tools/check.py`: formatting, Clippy with warnings denied,
  dependency/license checks, debug/release tests (27 host, 1 reporting,
  20 rendering, 20 core consumer tests each), GTK smokes, associations,
  relaunch restoration, and relocated/prefix-installed artifact verification.
  The host suite includes missing/reordered trace milestone rejection.
  An initial format-check failure was fixed with `cargo fmt`; the full rerun
  passed. GTK emitted theme and unavailable accessibility-bus warnings.
- `python3 tools/check.py common`: fixtures, schemas, conformance, host/path
  regressions, local links, Markdown lint and whitespace pass.
- Rebuild after artifact verification:
  `cargo build --manifest-path apps/linux/Cargo.toml --workspace --locked --target-dir build/linux/target --release`.
- `python3 apps/linux/tools/measure.py window-launch-trace --profile prose-5mib --runs 5`:
  five native samples, visible matching text, complete stages, stage sums and
  null compliance verdict verified. The harness retains raw timing/count
  samples and executable/fixture hashes; no text or full private path is emitted.

For the alternating control experiment above, after the same release rebuild,
run this from the repository root. Each call starts a fresh process:

```python
import sys
import time
sys.path.insert(0, "apps/linux/tools")
import measure

binary = measure.app_binary("release")
doc = measure.profile_path("prose-5mib")
modes = ["window-launch", "window-launch-trace"]
for mode in modes:
    measure.run_measure(binary, mode, doc)  # one warm-up each
for pair in range(5):
    for mode in modes[::1 if pair % 2 == 0 else -1]:
        start = time.clock_gettime(time.CLOCK_MONOTONIC)
        row = measure.run_measure(binary, mode, doc)
        total = (row["after_paint_monotonic_s"] - start) * 1000
        stages = row.get("trace_stage_ms", {})
        if stages:
            stages["spawn_to_probe"] = total - sum(stages.values())
        print(mode, total, stages)  # timings only
```

### LNX-003C review fixes and revalidation

Grok [review 1](https://github.com/awesomejt/markdown/pull/106#pullrequestreview-6138780197)
at `a60836c` raised one concern and one nit. Both are fixed at
`81d7fa2`: Rust rejects a missing/empty/mismatched viewport observation before
successful output; Python also rejects the entire run before reporting any
spread if a sample fails verification. No failed sample is silently discarded.
The external `spawn_to_probe` prefix is now first in each sample and summary.
These changes occur after the callback timestamp; the preceding attribution
remains evidence at its stated source, rather than being relabeled as a new build.

Revalidation on the same host passed `python3 apps/linux/tools/test_measure.py`
(five tests, including bad-final-sample rejection and chronological stage order),
`python3 apps/linux/tools/check.py` (27 host, 2 reporting, 20 rendering and
20 consumer tests per configuration, plus native/artifact checks), and
`python3 tools/check.py common`. After the development release rebuild,
`python3 apps/linux/tools/measure.py window-launch-trace --profile prose-5mib --runs 5`
passed complete-stage, content and stage-total assertions. Final source
`81d7fa2` executable SHA-256:
`f1fa591eaddc61e1023fadb8e190decb91d0d6b16e5e7eaf5f0e6e2cca7860d3`;
the linked core and fixture hashes above are unchanged. Its frame spread is
741.54 / 761.81 / 794.24 ms; position capture is 129.06 / 130.26 / 131.24 ms.
All five runs retain 205 bound / 17 visible matching rows. These further
samples illustrate host variability and do not establish a speed improvement
or presentation compliance. Review 2 is requested for the significant failure
behavior change; no review is requested for the stage-order nit alone.

Grok [review 2](https://github.com/awesomejt/markdown/pull/106#pullrequestreview-6138857590)
reviewed `f0f94144603bbc7a0c8c977813dc47c069e98efe` with 0 blockers, 0 concerns
and 0 nits. Both earlier findings are addressed. [Reviewed-head CI](https://github.com/awesomejt/markdown/actions/runs/46730859221)
passed all selected checks, including Linux native and required `complete`.
This is D-029 approval for the task closeout; no further review is requested
for its state/documentation commit.

## LNX-003D long-line layout and navigation

Measured 2026-12-01 on the same Ryzen 9 5950X / CachyOS KDE Wayland host and
versions listed above. Implementation source: `c5a0c55`. No shared core, model,
fragment boundaries or D-016 target changed. The original long-line fixture
hash remains `457e4d3a4cc3e1c5afb07d2bc36afae173bb19839a7047450536459318b6cf77`;
the linked core remains `95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`.

### Measured cause and bounded change

The reader already limits fragments to 512 UTF-8 bytes and supplies 40-character
width hints. An isolated native sizing experiment constructed 205 Gtk.Labels,
each containing 512 `x` characters, with WordChar wrapping and those hints.
Timing horizontal `measure(-1)` and vertical `measure(680)` for five fresh sets
(excluding construction) gave 173.07 / 175.09 / 186.29 ms with default generated
hyphens, and 160.59 / 161.36 / 162.59 ms with Pango `insert-hyphens=false`.
This supports a sizing contributor, not an exact attribution of whole-app CPU
time. A separate `natural-wrap-mode=None` experiment gave no useful application
improvement and was reverted.

The production change disables Pango-generated hyphens on reader text labels.
WordChar wrapping, source characters, styles, source/selection offsets and
native heading/paragraph roles remain. This avoids discretionary-hyphen work
at character fallback breaks and removes generated hyphens from that visual
presentation. It does not remove source text or replace GTK text rendering.

### Five-run before/after comparison

The initial rebuild of merged PR #106 (`d92a826`) produced executable
`f1fa591eaddc61e1023fadb8e190decb91d0d6b16e5e7eaf5f0e6e2cca7860d3`.
Its fresh five-run original long-line launch spread was 416.03 / 422.24 /
431.06 ms; outline activation was 165.79 / 168.47 / 172.98 ms.

For the controlled comparison, both builds include the new probe. The control
explicitly enables Pango's default generated hyphens; the candidate disables
them. No other code differs. Control executable SHA-256:
`8707069034a753f1ee05e826f35bb9025b636194fc0c4bd2500f0ec3018195df`;
candidate: `ad843716ab4c9d1aaa2e9bf75edc73ec34f45bdc2cafcc0a74bb4c32b14ff6c2`.
Both use the same core and fixtures. Warm each build/mode once, then collect
five pairs, reversing within-pair order on alternate pairs. Caches are warm,
not evicted; no samples are removed. All spreads are min / median / max in ms.

| Workload / boundary | Default hyphens | Disabled hyphens | Paired candidate minus control |
| --- | --- | --- | --- |
| Original long lines / launch frame | 407.73 / 408.70 / 435.45 | 389.04 / 394.50 / 409.12 | -33.35 / -14.08 / -1.06 |
| Original long lines / outline activation frame | 167.81 / 169.18 / 172.47 | 148.08 / 148.89 / 150.83 | -24.39 / -20.32 / -16.98 |
| Derived long lines / verified off-screen frame | 162.36 / 165.22 / 180.77 | 143.15 / 143.98 / 147.12 | -33.64 / -22.07 / -17.75 |
| Prose 1 MiB / launch frame | 342.44 / 356.12 / 368.16 | 352.09 / 359.00 / 368.62 | -16.08 / 8.09 / 24.13 |
| Prose 5 MiB / launch frame | 745.11 / 762.22 / 777.50 | 737.11 / 759.66 / 768.15 | -33.19 / -14.09 / 15.50 |

Raw long-line samples, in pair order:

| Boundary / build | Five samples (ms) |
| --- | --- |
| Launch / control | 408.70, 408.58, 407.73, 422.39, 435.45 |
| Launch / candidate | 407.64, 394.50, 394.14, 389.04, 409.12 |
| Outline / control | 167.81, 171.77, 172.47, 169.18, 169.13 |
| Outline / candidate | 150.83, 148.89, 148.08, 148.86, 149.36 |
| Verified jump / control | 180.77, 166.88, 164.87, 162.36, 165.22 |
| Verified jump / candidate | 147.12, 143.98, 147.12, 143.79, 143.15 |

All five paired long-line samples improve in these measurements. Prose controls
show scheduling variability and do not support a general prose speedup claim.
The original long-line launch still exceeds 400 ms in some runs; its old
outline activation remains an invalid off-screen jump. No budget is waived.

### Verified off-screen workload and remaining evidence

`jump-verified` preserves the original fixture and appends two newlines,
`## Distant target`, two newlines, 131,071 `y` characters and a final newline.
The derived SHA-256 is
`045b3cdbe002b12bce19c1051b52102188fdb541b63126b497e80ae90973836e`.
It is a separate workload, not an accepted D-016 profile. Each process waits for
an initial after-paint with matching viewport text. It then observes that the
last heading (fragment 2049) and the first fragment of its long paragraph
(2050) are off-screen before activating that outline entry. Completion requires
both current-epoch labels mapped with positive-area viewport intersection and
text equal to their plan fragments. There is no use of a requested-position
hint as proof of visibility. The callback timestamp precedes inspection.
Missing realizations keep waiting; text mismatches fail; an independent timer
and callback check enforce a 15-second deadline. Selection must remain equal.

All controlled jump samples verify initial viewport text and both destination
labels. A separate five-run candidate harness report records 205 bound / 6
visible matching initial rows and gave 143.26 / 146.22 / 150.62 ms, retaining
the over-150 ms sample. The controlled
series alone therefore does not establish a universal 150 ms result. A final
five-run original `window-launch-trace` gave 392.72 / 393.62 / 402.54 ms with
matching viewport text and complete reconciled stages. These geometry/text
observations do not prove compositor presentation. Compliance verdicts remain
null. Cold launch and manual release evidence remain in LNX-003; restoration
capture optimization remains LNX-003E.

### Reproduction and validation

Use the pinned toolchain environment in HANDOFF.md. After artifact checks,
rebuild the development release, then run the four commands in the
[Linux README](../apps/linux/README.md#long-line-layout-and-verified-navigation-lnx-003d).
For a control, build the same source with the reader's sole
`AttrInt::new_insert_hyphens(false)` changed to `true`; copy that executable
beside the development binary before restoring `false` and rebuilding.
Keep both beside the same core package for the relative RUNPATH. For each mode,
warm both once, then run five alternating-order pairs through
`measure.run_measure(binary, mode, fixture)`. For launch, time external
`CLOCK_MONOTONIC` before the call and subtract it from
`after_paint_monotonic_s`; for the other modes use `jump_frame_ms` or
`jump_verified_ms`. Derive the jump fixture exactly as described above and
validate every row with `measure.verified_jump_sample`. Do not run compilation
or other GUI tests concurrently with timings.

Passed:

- `python3 apps/linux/tools/test_measure.py`: eight tests, including exact
  derivation/hash/sample retention, invalid final sample rejection and profile
  restrictions. Four Rust reporting tests cover fragmented long paragraphs and
  missing/off-screen/mismatched destination observations.
- `python3 apps/linux/tools/check.py`: format, Clippy with warnings denied,
  dependencies, debug/release suites (27 host, 4 reporting, 20 rendering,
  20 core consumer tests each), native GTK smokes, associations, restoration,
  relocated artifact and prefix install/uninstall. New native smoke verifies
  wrapped unbroken Unicode text, exact plan/native text, heading/paragraph
  roles, within-fragment and cross-fragment selection, full text/Markdown copy.
- Native negative probes: original fixture exits 1 with no success output
  (`requires two outline entries`); empty fixture exits 1 at 15.27 seconds
  (`timed out waiting for verified destination`).
- `python3 tools/check.py common`: fixture/schema/conformance, local links,
  Markdown lint and whitespace checks.

`python3 apps/linux/tools/probe_accessibility.py --long-lines` completed a private
AT-SPI inspection on control and candidate. Both expose four headings and four
paragraphs with exact text order and correct levels for the generated
400-character unbroken suffixes. Both lack a document role; remote focus and
selection operations are rejected; the distant heading is not exposed. These
existing limitations are retained explicitly under D-035, not counted as
passes or new screen-reader evidence. Native GTK selection checks above pass.
Orca continuous reading remains deferred to ADV-001. GTK theme/accessibility-bus
warnings remain in the native checks. Early validation caught and fixed an
incorrect long-paragraph fragment-size assumption, a Clippy type-complexity
warning, and a smoke assertion that incorrectly required a short final fragment
to wrap; final full checks pass.

### LNX-003D review disposition

Grok [review 1](https://github.com/awesomejt/markdown/pull/107#pullrequestreview-6139542128)
reviewed `37cd6ce6c394de2bf9c0ac9a053b51f087a954b5` with 0 blockers, 0 concerns
and 1 nit. The selection-smoke diagnostic overstated coverage of visual
hyphens: source-based selection cannot detect generated Pango hyphens. Commit
`74f494c` rewords it to assert exact Unicode source text, with formatting,
debug rebuild and isolated native GTK smoke passing. The thread is resolved.
No additional review was requested for this wording-only fix; one actual Grok
review was used. All findings are addressed, with no deferred finding.
The performance samples above retain implementation `c5a0c55` and its measured
binary identity. [Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46738355282)
passes at `74f494c`, including Linux native, core and required `complete`.
D-029 approves the task closeout. No further review is requested for its
state/documentation commit; that commit still requires passing CI before merge.

## LNX-003E restoration capture off the first frame

Measured 2026-12-01 on the same Ryzen 9 5950X / CachyOS KDE Wayland host with
kernel 7.3.6-3-cachyos, GTK 4.24.2, GLib 2.90.2, Pango 1.58.2 and pinned
Rust 1.99.1. Implementation source: `c443db6`. No shared core, model, plan
or D-016 target changed. Both binaries link the same release core
(`95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`), and the
5 MiB prose fixture remains
`43086da373aa098b0a03817236f52c82d7b5383d7564ee41098e75c58246c715`.
Control executable (`develop` at `3308675`) SHA-256:
`d343c487018bacdd769ade2647ab219a30ae7c569082f51d3096a12611a0e613`; candidate:
`45e8e2e73bef4e3b72f206fdca3974cf17f5786ad13b0a51d18849e250abfd19`.

### Profiled cause

Temporary, uncommitted timers inside `Reader::save_position` split the
LNX-003C `restoration_position_finished` interval over four traced 5 MiB
launches. The first `CoreDocument::anchor_at` call took 124.76–134.36 ms,
finding the first visible fragment took 3.48–4.16 ms, and plan source mapping
and a second `anchor_at` each rounded to 0.00 ms. The first anchor request on a
snapshot lazily builds the shared core's block index (`Snapshot::blocks`, an
id map and leaf fingerprints over the whole document); later requests reuse it.
So about 97% of the stall is one-time index construction, not viewport lookup,
source mapping, serialization or the restoration write.

### Bounded change

The load handler no longer captures the position synchronously. It schedules
the save: `gio::spawn_blocking` requests an anchor on the immutable snapshot,
which builds the index on a blocking-pool thread (the FFI contract permits
concurrent snapshot reads), and the save then runs on the GTK thread. It saves
only if the window still exists and its loader still holds that same document
(`Arc::ptr_eq`). A superseded load skips its save, because the newer load
schedules one; close, detach and shutdown still save synchronously. The capture
itself is unchanged, so anchors still carry the latest generation and include
any selection. The launch trace drops the restoration milestones from its
timed sequence. Capture inside load handling (before `load_handled`) now fails
validation; capture after it is accepted before or after the frame. A host unit
test covers those orders. The
documents GTK smoke checks that the deferred save records the loaded document
with a top anchor, and that after a reload is superseded by another open and
the saves settle, only the newer document is recorded.

### Five-run before/after comparison

Warm each binary and mode once, then run five pairs. Within each pair and mode,
the control/candidate order alternates. Restoration writes go to a scratch
`MARKDOWN_RESTORATION_PATH`. No cache eviction or outlier removal.
Cells are min / median / max in milliseconds.

| Spawn to after-paint | Control | Candidate |
| --- | --- | --- |
| `window-launch` | 758.75 / 763.64 / 774.18 | 622.77 / 636.21 / 649.68 |
| `window-launch-trace` | 746.30 / 759.74 / 771.84 | 624.07 / 633.04 / 661.84 |

Untraced control runs in pair order: 759.48, 758.75, 763.64, 770.52, 774.18 ms;
candidate: 629.24, 649.68, 622.77, 639.51, 636.21 ms.

| Trace interval | Control | Candidate |
| --- | --- | --- |
| `spawn_to_probe` | 20.00 / 20.65 / 20.85 | 19.63 / 20.70 / 21.51 |
| `activated` | 64.80 / 68.05 / 69.46 | 66.36 / 67.48 / 70.77 |
| `open_requested` | 121.49 / 127.72 / 128.12 | 119.73 / 125.09 / 157.42 |
| `worker_read_started` | 0.14 / 0.18 / 0.22 | 0.16 / 0.17 / 0.22 |
| `read_finished` | 1.24 / 1.40 / 1.97 | 1.66 / 1.80 / 1.96 |
| `core_callback` | 285.82 / 290.78 / 294.17 | 287.57 / 294.75 / 298.63 |
| `plan_finished` | 64.49 / 65.59 / 72.49 | 65.15 / 65.82 / 74.10 |
| `ui_polled` | 0.91 / 10.86 / 15.83 | 2.83 / 7.43 / 10.63 |
| `reader_install_started` | 0.20 / 0.21 / 0.21 | 0.19 / 0.21 / 0.22 |
| `reader_install_finished` | 19.05 / 19.54 / 21.00 | 17.98 / 19.16 / 19.54 |
| `load_ui_finished` | 0.06 / 0.06 / 0.09 | 0.06 / 0.06 / 0.06 |
| `restoration_position_started` | 0.00 / 0.00 / 0.00 | not before the frame |
| `restoration_position_finished` | 127.44 / 129.39 / 137.06 | not before the frame |
| `load_handled` | 0.06 / 0.07 / 0.07 | 0.00 / 0.00 / 0.00 |
| `frame_hooked` | 1.11 / 1.15 / 1.29 | 1.02 / 1.42 / 1.56 |
| `after_paint` | 23.98 / 24.75 / 24.97 | 26.35 / 27.19 / 29.68 |

Every traced run in both builds had 205 bound and 17 visible text rows matching
their plan fragments. The candidate's `after_paint` interval is about 2.4 ms
longer at the median. It plausibly reflects the concurrent index build
competing for CPU, but this run does not attribute it. In a separate five-run
check with temporary, uncommitted instrumentation, the probe stayed alive for
600 ms after the frame. The deferred save then ran after `after_paint` each
time, and its GTK-thread capture took 0.17–0.30 ms.

The 5 MiB warm frame proxy still exceeds the 400 ms D-016 target by about
236 ms at the median. The largest remaining interval is the shared core
pipeline (`core_callback`), followed by window construction and plan
preparation. No target is waived; no compositor-presentation, cold-launch or
new screen-reader evidence is claimed. `meets_target` stays null.

### Residual: relaunch anchor resolution

The same lazy index is also built on the GTK thread when a window is relaunched
with a saved reading position. `Reader::restore_position` calls
`resolve_anchor` synchronously in the load handler, so that index build happens
before the first frame. This is established by code inspection, but not
measured. Restoring before the frame avoids a visible jump, so it needs a design
choice rather than a simple deferral. **LNX-003F** tracks it; this task does not
change it.

### Reproduction and validation

Use the pinned Linux toolchain environment from HANDOFF.md. Passed:

- `python3 apps/linux/tools/check.py`: formatting, Clippy with warnings denied,
  dependency/license checks, debug/release tests (28 host, 4 reporting,
  20 rendering and 20 core consumer tests each), GTK smokes including the new
  deferred-save checks, associations, relaunch restoration (top line and
  selection) and relocated/prefix-installed artifact verification.
- `python3 apps/linux/tools/test_measure.py`: eight tests.
- `python3 tools/check.py common`: fixtures, schemas, conformance, host/path
  regressions, local links, Markdown lint and whitespace.
- Rebuild the development release after artifact verification:
  `cargo build --manifest-path apps/linux/Cargo.toml --workspace --locked --target-dir build/linux/target --release`.
  Build the control from a `3308675` worktree with
  `MARKDOWN_CORE_PACKAGE=$PWD/build/linux/core-package/release` and a separate
  target directory. Then alternate pairs as in the
  [LNX-003C snippet](#lnx-003c-reproduction-and-validation), with both binaries
  and both modes.

### LNX-003E review disposition

Grok [review 1](https://github.com/awesomejt/markdown/pull/108#pullrequestreview-6140337256)
reviewed `c2b2d278110dd92af24f6bb3cc6344acb8b4c264` with 0 blockers,
2 concerns and 1 nit. All three are addressed:

- **Multi-window capture (concern).** `save_all_restoration` captured every
  window. So one window's deferred save could build another window's pending
  anchor index on the GTK thread. Each window now records a pending marker
  (load serial plus any restored position) until its own deferred save runs.
  Non-blocking saves record that position instead of capturing; a newer load
  replaces the marker, and only the matching serial clears it. Closing the last
  window and shutdown still capture every window synchronously, because no
  deferred save follows them.
- **Timing-dependent trace (concern).** On small documents the deferred save
  can finish before `frame_hooked`, which falsely failed validation. Validation
  now checks the publication milestones with the restoration marks filtered
  out, and rejects those marks only before `load_handled`. Intervals are
  computed over the publication milestones, so any deferred capture time
  stays inside its enclosing interval. The host test covers absent capture,
  capture after handling before and after the frame, capture at exit, capture
  inside handling, and an extra milestone.
- **Superseded smoke (nit).** The reload is normally discarded before it
  installs, so the smoke checks the end state, not the deferred save's own
  skip. Its comment now says so. Forcing that race with a tiny fixture would be
  timing-dependent.

Revalidation passed: `python3 apps/linux/tools/check.py`, with the same test
counts, smokes, relaunch and artifact checks in both configurations. After a
release rebuild, three traced launches each of 5 MiB, 1 MiB and a three-line
document validated with matching viewport text and no capture in load
handling. A five-run `measure.py window-launch-trace --profile prose-5mib`
gave 626.64 / 631.94 / 634.99 ms (executable
`f145a5e08022e360d346690b7266795e41751c4e372a9073ce6ec0ca69657761`). This is a
consistency check, not a new before/after comparison. The comparison above
retains implementation `c443db6`. The multi-window fix changes behavior
significantly, so Grok review 2 is requested.

Grok [review 2](https://github.com/awesomejt/markdown/pull/108#pullrequestreview-6140407326)
reviewed `83d2531cf1e335233e69189b1fb11fb684f8b09e` with 0 blockers, 0 concerns
and 1 nit; both earlier concerns are confirmed addressed. The nit: a failed
window-state borrow would skip clearing the pending marker. Non-blocking saves
would then keep recording the restored position until the next load. The
clear now retries on idle instead of skipping, and the save runs after it.
`python3 apps/linux/tools/check.py` passed again in both configurations. Under
D-029 this review approves the merge. No further review is requested for this
nit-only fix; two of three reviews were used.

## LNX-003F relaunch anchor index off the GTK thread

Measured 2026-12-01 on the same Ryzen 9 5950X / CachyOS KDE Wayland host with
kernel 7.3.6-3-cachyos, GTK 4.24.2 and pinned Rust 1.99.1. No shared core,
model, plan or D-016 target changed. Both binaries link the same release core
(`95c95c95e835d2382d8355466ee3212f431d2446726356de7d567e5005303614`), and the
5 MiB prose fixture remains
`43086da373aa098b0a03817236f52c82d7b5383d7564ee41098e75c58246c715`.
The control is the probe-only commit `b53edf7` (executable
`97b9d8c08e8c45b08a3dbc0c13b261632fab665c1eaddd1a7ca185a33188d89f`); the
candidate adds the loader change (executable
`072abcac033721ae8c37d425482b0d7eeea01939af0397e26a19d3b3a22def9a`).

### Relaunch probe

`--measure relaunch-prepare` saves a top line in the middle of the document
(fragment 60681 of 121362) and a one-fragment selection. Then
`window-relaunch[-trace]` restores them through `open_restored_state`, the
real relaunch path. At the first after-paint, after its timestamp, the probe
checks the top visible fragment and the exact selection against the saved
anchors. `measure.py window-relaunch[-trace]` wraps both steps; see the
[Linux README](../apps/linux/README.md#lnx-003f-relaunch-with-a-saved-position).

The control confirms the LNX-003E inspection: the synchronous restore inside
`load_ui_finished` takes about 150 ms on the GTK thread before the first
frame, against 0.06 ms for a plain launch.

### Bounded change

When a load will restore a saved position, the loader builds the snapshot's
anchor index on a scoped thread while the worker builds the render plan. It
delivers the document only after both finish. These loads are an open with a
restored position (relaunch) and a reload or external refresh of a shown
document. The GTK thread then installs the document and restores the top line
and selection, as before, before the first frame, so nothing jumps after the
frame. Anchor resolution reuses the index. The index is a `OnceLock` on an
immutable snapshot, so the concurrent build is safe. Plain opens do not start
it, and the load-time restoration save still builds it after the frame
(LNX-003E). Loader tests cover which loads request the index and that the plan
and later anchors are unaffected.

### Five-run before/after comparison

Warm each binary and mode once, then run five pairs, alternating the order
within each pair. Restoration goes to a scratch `MARKDOWN_RESTORATION_PATH`.
No cache eviction or outlier removal. Cells are min / median / max in ms.

| Spawn to after-paint | Control | Candidate |
| --- | --- | --- |
| `window-relaunch` | 775.13 / 777.34 / 791.62 | 715.68 / 729.45 / 757.18 |
| `window-relaunch-trace` | 780.24 / 785.97 / 801.56 | 719.03 / 735.55 / 746.38 |
| `window-launch` (no restore) | 628.00 / 637.36 / 648.13 | 632.31 / 637.72 / 643.69 |

Untraced relaunch runs in pair order: control 785.71, 775.13, 777.34, 791.62,
776.31 ms; candidate 729.45, 726.16, 757.18, 736.40, 715.68 ms. The plain
launch row is a second series. The first gave medians of 628.26 and 641.99 ms,
but traced plain launches in that series were level (627.83 / 626.16 ms). The
plain-launch code path is unchanged, so the rerun treats the gap as noise.

| Relaunch trace interval | Control | Candidate |
| --- | --- | --- |
| `core_callback` | 296.08 / 301.17 / 313.60 | 292.29 / 295.91 / 305.81 |
| `plan_finished` | 65.41 / 65.87 / 67.93 | 135.72 / 136.73 / 142.32 |
| `ui_polled` | 3.66 / 5.15 / 15.55 | 1.09 / 4.68 / 15.16 |
| `reader_install_finished` | 17.90 / 18.95 / 20.09 | 18.99 / 19.79 / 20.70 |
| `load_ui_finished` | 148.11 / 149.89 / 153.73 | 22.55 / 24.63 / 25.09 |
| `after_paint` | 26.12 / 26.43 / 27.14 | 25.78 / 26.66 / 28.22 |

Every run in both builds showed fragment 60681 at the top with the saved
selection, and every traced run had 205 bound and 17 visible text rows
matching their plan fragments. The GTK-thread restore fell by about 125 ms. The
worker now waits for the index build, which takes longer than the plan, so the
net relaunch gain is about 48 ms at the untraced median.

### Remaining relaunch cost

Temporary, uncommitted timers in `Reader::restore_position` over three
candidate relaunches split the remaining ~24 ms. Resolving each warm anchor in
the core took 2.3–3.5 ms (three anchors), and the host's
`RenderPlan::position_at_source_offset` took 3.6–4.4 ms per call. That
function scans every fragment and run, and it ran three times. Scrolling took
about 2.2 ms and setting the selection 0.3 ms. Moving this work to the worker
would not shorten the frame: it would run after the index build, still on the
critical path. Possible follow-ups are an indexed position mapping on the
host, and a cheaper or earlier anchor index, which is a shared core change and
needs its own task. Relaunch at 5 MiB remains about 330 ms over the 400 ms
D-016 target, and plain launch about 238 ms over. No target is waived;
`meets_target` stays null. Cold, compositor and screen-reader evidence remain
in LNX-003.

The index build cannot be cancelled. A restoring load superseded while the
index builds still occupies the shared core worker for at most one index build
before its result is discarded. The worker is also busy about 70 ms longer for
every restoring 5 MiB load, which can delay another window's parse by that
much.

### LNX-003F review disposition

Grok [review 1](https://github.com/awesomejt/markdown/pull/109#pullrequestreview-6140812532)
reviewed `2d6b3f836a9b354b70708825e9a2c5560e34358a` with 0 blockers,
0 concerns and 1 nit. It found the concurrency sound (scoped join, spawn
failure fallback, flag reset on both open paths). The nit is deferred to
[TODO.md](../TODO.md#deferred-review-findings): reload and refresh treat a
shown document as a pending restore, even when `save_position` saves nothing.
That happens only for empty or near-empty documents. Under D-029 this review
approves the merge; one of three reviews was used.
[Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46753479424)
passes, including Linux native and the required `complete` job.

## CORE-008 shared core anchor index and node IDs

Measured 2026-12-01 on the same Ryzen 9 5950X / CachyOS KDE Wayland host
(kernel 7.3.6-3-cachyos, GTK 4.24.2, pinned Rust 1.99.1) with the frozen
`prose-5mib` fixture (`43086da3…`). The change is in the shared core only. The
semantic model, goldens, anchor wire format, fingerprints and the C ABI are
unchanged.

### Profiled contributors

There is no `perf` on this host, so attribution uses Valgrind Callgrind
(instruction counts, plus cache simulation for the index) over a scratch
harness that runs a `DocumentSession` parse and then the first `anchor_at`.
Wall-clock splits come from the same harness without Valgrind.

- **Anchor index, ~137 ms.** `BlockIndex::new` built a
  `HashMap<String, usize>` over every node ID: 461,177 string clones,
  SipHash insertions and allocations, of 401 M instructions in total. With
  that map removed, a second full scan to prove the IDs dense still cost
  about 20 ms in cache misses on the ID strings, although model validation
  had already made the same check during the parse.
- **Parse, ~245 ms in the harness (~263 ms in `core-probe`).** Validation is
  about 21% of the parse instructions, text and autolink work about 20%, and
  `format!("n{i}")` in `Builder::add` about 340 M instructions (~740 per
  node). Callgrind shows SHA-256 on sha2's soft path, but Valgrind hides
  SHA-NI from CPUID. Natively, sha2 0.10.9 hashes the 5 MiB source in
  2.69–4.23 ms (five runs) through SHA-NI, so the Apple-only `asm` feature
  is not needed here.

### Bounded change

- Model validation returns whether every node ID is the dense parser form
  `n{i}`. Both validated `Document` types (v1 and v2) keep that result in a
  private field. It is derived from the input, so it never changes equality,
  serialization or the wire form.
- The anchor index resolves dense IDs arithmetically with the existing
  `dense_id_index` helper and keeps the string map only for other validated
  ID layouts. Unit tests rename every ID of a parsed document to force the map
  path. They check that every source offset and every node gives the same
  anchor and resolution under both layouts, and that unknown, out-of-range
  and leading-zero IDs are rejected. A v2 parser document takes the dense
  path.
- `Builder::add` writes node IDs with a small digit writer and an exactly
  sized string instead of `format!`. A unit test checks that it matches
  `format!` from 0 to `usize::MAX`.

Rewriting the FNV-1a fingerprint loop was tried and reverted: the loop is
bound by multiply latency and did not change the index time.

### Five-run before/after comparison

The control is `develop` at `f1dadd5` (executable `072abcac…`, core
`95c95c95…`); the candidate executable is
`85cf611936aad3fb0f0470ca7265869718b15d436dbe8be5143fc0b7f11378bf`, with core
`f7e4ad673c9e1cf039d269f547fbc7383236af1a529ee007a9c2147890b5c46a`. The app
source is unchanged; the executables differ only in the embedded core package
identity. Each build and mode was warmed once, then five pairs were run with
the order swapped on alternate pairs. Caches are warm, not evicted, and no
samples are removed. Restoration goes to a scratch path per build. Cells are
min / median / max in ms.

| Workload | Control | Candidate |
| --- | --- | --- |
| Harness first anchor index build | 136.35 / 138.00 / 139.76 | 29.66 / 29.81 / 30.63 |
| `core-probe single` parse | 258.11 / 262.75 / 271.28 | 245.06 / 251.50 / 263.20 |
| `core-probe single` encode | 41.06 / 43.60 / 44.76 | 41.33 / 43.81 / 44.45 |
| `core-probe single` blocking call | 317.21 / 326.26 / 327.49 | 300.08 / 309.56 / 320.64 |
| `window-relaunch` | 711.13 / 729.79 / 734.59 | 637.00 / 646.82 / 654.20 |
| `window-relaunch-trace` | 710.02 / 729.13 / 739.11 | 646.58 / 669.91 / 673.04 |
| `window-launch` | 621.14 / 636.54 / 645.96 | 606.77 / 626.63 / 627.30 |
| `window-launch-trace` | 622.97 / 630.11 / 674.01 | 605.21 / 627.75 / 637.44 |

The harness rows are two separate five-run series, at `f1dadd5` and at the
candidate, not pairs. Every `core-probe` run published 461,177 nodes and
copied 50,086,584 bytes, and its peak RSS stayed at 245–247 MB, in both builds.

| Trace interval | Relaunch control | Relaunch candidate | Launch control | Launch candidate |
| --- | --- | --- | --- | --- |
| `core_callback` | 290.93 / 296.37 / 301.67 | 284.82 / 290.46 / 297.36 | 293.26 / 299.06 / 328.04 | 282.84 / 286.61 / 290.67 |
| `plan_finished` | 136.48 / 138.58 / 144.36 | 65.52 / 67.57 / 71.69 | 64.70 / 65.91 / 68.85 | 65.85 / 66.25 / 73.62 |
| `load_ui_finished` | 23.58 / 24.16 / 25.22 | 23.56 / 23.99 / 25.94 | 0.06 / 0.07 / 0.07 | 0.06 / 0.06 / 0.07 |

Every relaunch restored fragment 60681 with its selection, and every traced
run had visible text rows that matched the plan. On relaunch, the index
(now ~30 ms) finishes before the render plan (~66 ms), so the worker no
longer waits for it. `plan_finished` matches a plain launch, and the relaunch
median falls by about 83 ms. The same change removes the ~70 ms of extra
worker time per restoring load noted under LNX-003F. On launch, the node ID
writer saves about 11 ms of parse in `core-probe`. The app medians move by
less than the run-to-run spread, so this does not establish a launch gain.

Prose 5 MiB still misses D-016 400 ms: relaunch by about 247 ms and launch
by about 227 ms at the untraced medians. `core_callback` (~287–290 ms) is
still the largest interval. Parse validation, text and autolink handling and
allocation spread its cost, and none of them has a bounded fix like the ID
map. No target is waived; `meets_target` stays null. Cold launch was not
re-measured.

### Reproduction and validation

Use the pinned Linux toolchain from HANDOFF.md. Passed on the candidate:

- `python3 tools/check.py all`: formatting, Clippy with warnings denied,
  core debug, all-feature and release tests (including the new anchor and ID
  unit tests), goldens, fixtures, conformance, path regressions, links,
  Markdown lint and whitespace.
- `python3 apps/linux/tools/check.py`: Linux debug and release suites (30
  host, 4 reporting, 20 rendering and 20 core consumer tests each), GTK
  smokes, relaunch restoration and relocated, prefix-installed artifact
  verification.

For measurement, rebuild `markdown-linux` with `cargo build -p
markdown-linux --release` without `MARKDOWN_PACKAGED_RUNPATH`. `artifact.py`
leaves its packaged binary, with RUNPATH `$ORIGIN/../lib`, at the same output
path, and a later `--workspace` build does not replace it. Then:

```sh
for i in 1 2 3 4 5; do build/linux/target/release/core-probe single build/fixtures/performance/prose-5mib.md; done
python3 apps/linux/tools/measure.py window-relaunch-trace --configuration release --profile prose-5mib --runs 5
python3 apps/linux/tools/measure.py window-launch-trace --configuration release --profile prose-5mib --runs 5
```

For a paired control, copy a control build's `target/release/markdown-linux`
and `core-package/release/` into a scratch tree with the same relative layout,
so its development RUNPATH loads the control core.

### CORE-008 review disposition

Grok [review 1](https://github.com/awesomejt/markdown/pull/112#pullrequestreview-6141965491)
reviewed `67bb1cf54a49d431fb96497c0cca676ac1ec8365` with 0 blockers,
0 concerns and 0 nits. It checked that every validated constructor derives
the dense flag from validation, that neither `Document` deserializes around
it, and that the dense path bounds-checks and rejects leading zeros. Under
D-029 this review approves the merge; one of three reviews was used.
[Approved-head CI](https://github.com/awesomejt/markdown/actions/runs/46768122736) passes.
