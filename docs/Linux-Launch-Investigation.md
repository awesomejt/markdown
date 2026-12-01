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
