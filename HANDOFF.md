# Agent Session and Platform Handoff

## LNX-003C closeout (PR #106)

Updated: 2026-12-01 (America/Denver). LNX-003C is closed under D-029;
[PR #106](https://github.com/awesomejt/markdown/pull/106) adds native launch
attribution, mapped text observation and rejection of incomplete/content-invalid
traces. Grok [review 2](https://github.com/awesomejt/markdown/pull/106#pullrequestreview-6138857590)
at `f0f94144603bbc7a0c8c977813dc47c069e98efe` is clean (0 blockers, concerns,
nits). Both findings from review 1 are fixed at `81d7fa2`; only two actual Grok
reviews were used. Empty review records created by our replies are not Grok
reviews. [Reviewed-head CI](https://github.com/awesomejt/markdown/actions/runs/46730859221)
passes, including Linux native and required `complete`. No live pass remains;
closeout-head CI gates merge into `develop` under the delivery workflow.

[Evidence and exact commands](docs/Linux-Launch-Investigation.md#lnx-003c-native-launch-attribution)
cover native debug/release tests, formatting/Clippy/dependencies, GTK smoke,
associations, restoration, relocated/prefix-installed artifact and common checks,
five counterbalanced control/trace pairs, and final five-run trace verification.
Validated code: `81d7fa2bdb8eb91ba42eb13cb196b793759e422c`; final executable
SHA-256 `f1fa591eaddc61e1023fadb8e190decb91d0d6b16e5e7eaf5f0e6e2cca7860d3`.
Final frame proxy 741.54 / 761.81 / 794.24 ms and restoration capture
129.06 / 130.26 / 131.24 ms retain the D-016 miss. Every final trace has 17
matching mapped viewport text rows. Geometry/text does not prove compositor
presentation. Cold launch, manual release and screen-reader checks remain open.

Next on Linux: **LNX-003D** (long-line launch/navigation); **LNX-003E** is also
ready to profile and reduce pre-frame restoration capture (C → E → LNX-003).
Use a fresh context for the next independent native investigation. No platform
switch is needed while these tasks remain valid. Do not infer release readiness
or waive a budget from this attribution task.

On this Linux host, use `RUSTUP_HOME=$PWD/build/lnx003a-rustup`,
`CARGO_HOME=$PWD/build/lnx003a-cargo`, and prepend
`$PWD/build/lnx003a-cargo/bin` to `PATH` for pinned Rust 1.99.1. Do not transfer
caches between hosts. Artifact verification leaves a package-layout RUNPATH;
rebuild the development release before running `measure.py`.

### Next-task prompt

Review the repository instructions, MEMORY.md, HANDOFF.md, Git status and
`python3 tools/project_state.py --file project.yaml inspect`. Confirm PR #106
merged and `develop` is current and clean; recover any stale state. Execute
LNX-003D on Linux (LNX-003E is independently ready), one task at a time. Follow
the pass lifecycle and native validation; create a PR only when validated.
Wait for Grok across reviews, inline and conversation comments, including
reviews posted by the owner using the confirmed Grok heading. Address findings;
request another review only for significant fixes, with at most three actual
Grok reviews. Once approved and CI passes, record one closeout commit on the
PR branch, wait for its required CI, merge into `develop`, delete the task
branches and return to clean current `develop`. Evaluate context before another
task; proceed when appropriate, otherwise provide a next-task prompt carrying
these instructions. Report when no valid Linux tasks remain and which platform
is needed. Do not merge `main` or waive unproven budgets.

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

On Linux, select LNX-003D (or LNX-003E) after confirming PR #106 is merged,
`develop` is current and clean, and authoritative state has no recovery work.
On Mac, MAC-003E/F still require the owner actions above.
