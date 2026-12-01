# Agent Session and Platform Handoff

## LNX-003B reporting closeout (PR #105)

Updated: 2026-12-01 (America/Denver). LNX-003B is closed under D-029;
[PR #105](https://github.com/awesomejt/markdown/pull/105) corrects D-016
classification and distinguishes pipeline/frame proxies from presentation
compliance. Grok [reviewed](https://github.com/awesomejt/markdown/pull/105#pullrequestreview-6138196408)
`e574d79e6714028e1d77b580be577cafaa302fa6`: 0 blockers, 0 concerns, 2 nits.
Both nits are addressed at `789a3a7`, with headless gate-order and common
checks passing; step 7 requires no further review for those minor changes.
[Validation](docs/Linux-Launch-Investigation.md#lnx-003b-validation) includes
all-profile five-run native output checks and debug/release/native/artifact
checks. No live pass remains. Required closeout-head CI gates the merge into
`develop`.

Next on Linux: **LNX-003C**, instrument 5 MiB load/presentation and assess the
frame proxy; **LNX-003D** is independently ready for long-line layout.
A fresh context is recommended for the presentation investigation and its
native profiling evidence. Keep one task active. No platform switch is
needed until the ready Linux work and Linux aggregate evidence are exhausted
or blocked. No performance target is waived; cold/manual checks remain open.

On this Linux host, pinned Rust is available with `RUSTUP_HOME` set to
`$PWD/build/lnx003a-rustup`, `CARGO_HOME` to `$PWD/build/lnx003a-cargo`, and
`$PWD/build/lnx003a-cargo/bin` prepended to `PATH`. Do not copy these caches
between hosts. Artifact verification leaves the release binary linked for the
package layout; rebuild the development release before using `measure.py`.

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

On Linux, select LNX-003C (or LNX-003D) after confirming PR #105 is merged,
`develop` is current and clean, and authoritative state has no recovery work.
On Mac, MAC-003E/F still require the owner actions above.
