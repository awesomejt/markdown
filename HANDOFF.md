# Agent Session and Platform Handoff

## LNX-003A investigation — review pending

Updated: 2026-12-01 (America/Denver). On `docs/lnx-003a-performance-investigation`,
LNX-003A is partial pending its PR review and CI. Native Wayland measurements,
proxy limitations, and follow-up scopes are in
[Linux-Launch-Investigation.md](docs/Linux-Launch-Investigation.md).
LNX-003B corrects measurement reporting, LNX-003C investigates presentation,
and LNX-003D addresses long-line layout. No budget is waived.

Resume by inspecting `project.yaml` and the branch PR; address Grok findings,
then follow the approved-PR closeout in `docs/Delivery-Workflow.md`. The named
Linux host is needed for subsequent work. macOS owner actions below remain open.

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
/Users/jason/projects/dev/markdown/.build/feas004-venv/bin/python \
  tools/project_state.py --file project.yaml inspect
```

Start `MAC-003E` or `MAC-003F` with `task_ref` set to that task key.
