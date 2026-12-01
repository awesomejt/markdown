# Linux application

LNX-001A provides the native GTK 4 shell, written in Rust with gtk-rs: an
empty reader window with a menu bar, File → New Window/Close Window/Quit and
Help → About Markdown. Ctrl+N, Ctrl+W and Ctrl+Q are the standard
accelerators. The window shows a native, accessible "No document open" label
and uses the desktop's GTK theme.

The shell behaves like a normal GTK application, which differs from the macOS
shell in two places:

- Closing the last window ends the application. Linux desktops have no Dock
  that keeps a windowless app running.
- The application is single-instance through D-Bus, under the application ID
  `io.github.awesomejt.markdown` (the macOS bundle ID). Launching it again
  opens another window in the running process.

Since LNX-001B the app links the model-v2 core library through a UI-free Rust
adapter, `apps/linux/core` ([integration report](../../docs/Linux-Core-Integration.md)),
and refuses to start against an incompatible core. LNX-001C adds native Open…/Reload, local-file capabilities and background
loading through the core. LNX-001D presents the owned semantic model as native
virtualized GTK text with an outline, links and basic selection.
LNX-001D1 verified AT-SPI semantics and recorded D-035 MVP scope.
LNX-001E delivers native tables, task list markers, and folder-contained image resource policy.
LNX-001F delivers native document find with an interactive FindBar, match highlighting, case/word options, text scaling across 9 discrete steps (75%–250%, Ctrl++/Ctrl--/Ctrl+0), and theme switching (System, Light, Dark) with persistent preferences. The accepted baseline is
x86-64 KDE Plasma on Wayland (D-018); libadwaita is not used, and other
desktops and architectures are not claimed.

## Build and launch

Install Rust 1.99.1 (the root `rust-toolchain.toml`), the GTK 4 development
files (GTK 4.14 or newer: `gtk4` on Arch, `libgtk-4-dev` on Debian and Ubuntu)
and `pkg-config`.
The app is its own Cargo workspace with its own `Cargo.lock`. The root
workspace and its dependency policy cover only the portable core, and gtk-rs
is not a core dependency. The app does not depend on the core's Rust crates
either: it links the core's C ABI library from a staged package.

From the repository root, stage the core package for the configuration you
build, then build and launch:

```sh
python3 apps/linux/tools/package_core.py --configuration debug
cargo build --manifest-path apps/linux/Cargo.toml --workspace --locked --target-dir build/linux/target
build/linux/target/debug/markdown-linux
```

For an optimized build, stage with `--configuration release` and add
`--release`; the output is at `build/linux/target/release/`. A build refuses
a core package of the other configuration. Re-stage after changing core
sources. Build output and packages stay under the ignored `build/linux/`; the
binaries find `libmarkdown_ffi.so` through a `RUNPATH` relative to their own
directory, so keep the `build/linux/` layout together. This is a local
development binary, not a package: a source desktop-entry template supports
isolated association checks, but no icon, Flatpak or Arch package is supplied,
and nothing is installed or registered. The binary name
`markdown-linux` is a development name; packaging (LNX-001I and later) picks
the installed name.

## Checks

Run in a graphical session (Wayland or X11):

```sh
python3 apps/linux/tools/check.py
```

It generates the performance fixtures, stages the debug and release core
packages, then runs `cargo fmt --check`, Clippy with warnings denied over the
workspace, and the
[dependency/license policy](../../docs/Dependencies.md#linux-app-graph-lnx-001a)
for the Linux graph. Then, for debug and then release, it builds the
workspace with `--locked`, runs 14 document tests, 19 renderer tests and the
18 core consumer tests against the
matching core package (negotiation, typed errors, owned v2 values, parse
failures, copy budget, queued and running cancellation, bounded admission,
close, non-blocking `close_then` and drop, availability, repeated lifecycle,
anchors and external changes, snapshot release, and every corpus and
performance profile), re-verifies the package hash, runs each binary's two
smoke modes as child processes, isolated D-Bus desktop-entry association smoke,
and two-phase relaunch restoration verification (`--relaunch-check prepare` / `verify`):

- `--smoke-test` checks the application ID, one mapped, resizable window with
  a menu bar, the empty-state label (text, accessible role, mapped), every
  menu item and its accelerator against a list written separately from the
  app's own, New Window, Close Window with the closed window released, About
  (transient for the window, with the program name and version) and Quit
  with two windows open. It also exercises the native chooser fallback
  (programmatic selection and Cancel), Open, Reload after edits, missing-file
  recovery, rejection of a nonlocal URI, and responsive window creation/close
  while a large load is pending. The native reader check verifies heading/list/code
  text and escaping, a fragment link to a far heading, near/far outline activation,
  within-label selection bounds, bounded realized rows and recycling/reload cleanup.
  It never writes the clipboard or launches an external URI.
- `--smoke-test=last-window` closes the only window and expects the
  application to exit.
- The commands smoke also parses a heading off the main thread through the
  core adapter, checks the published model-v2 outline and the package
  configuration, and expects zero live native handles afterwards.

Last, it runs the release measurement probe once over the 1 MiB prose
profile; the [integration report](../../docs/Linux-Core-Integration.md#reproduce)
has the full measurement commands.

An isolated association check then launches the generated development desktop
entry with `gio launch`, delivering two files to an already-running primary
process on a private D-Bus session. It verifies startup delivery and all three
files' exact parsed bytes, including spaces, Unicode and a non-UTF-8 Linux
filename. The executable symlink includes spaces, dollar/backtick and quotation
characters; Exec is desktop-entry escaped without a shell. Temporary XDG
applications/config/cache directories and processes are cleaned up; no MIME
defaults or persistent registrations change. This proves delivery rather than
a system-default association or an installed package.

Each run must print its pass marker, then report that the GTK main loop ended,
and exit zero. A smoke run uses `NON_UNIQUE`, so it never hands its checks to
a reader already running on the desktop. Commands are activated as actions;
this proves the actions and the accelerators installed for them, not physical
key presses. Run the manual check below as well. These are scoped shell/reader
checks; screen-reader, whole-app startup and memory acceptance remain separate.

CI runs the path-filtered `linux-native` job on `ubuntu-24.04`, which installs
`libgtk-4-dev` (GTK 4.14) and runs the check under `dbus-run-session` and
`xvfb-run` with `GDK_BACKEND=x11`, because hosted runners have no display or
session bus. That proves the
build and smoke on GTK's X11 backend; Wayland and KDE evidence comes from the
named host below. A selected native job must succeed for `Checks / complete`;
only an unselected job may be skipped. Changes under `apps/linux/` select only
Linux host work; shared, tool and workflow changes select every host.

## Manual shell check

1. Launch the binary above and confirm the Markdown window and its menu bar
   appear, with no document loaded.
2. Press Ctrl+N for a second window and Ctrl+W to close it. Resize, maximize
   and minimize the remaining window with the window controls.
3. Open Help → About Markdown and close it. Launch the binary again from a
   terminal and confirm a second window opens in the running app.
4. Press Ctrl+Q. Relaunch, close the window with Ctrl+W and confirm the
   process exits.

Inspect the window, menu bar and empty-state label with an AT-SPI tool such as
Accerciser. Orca reading, heading navigation and large documents are later
native checks (LNX-001D1, LNX-001G). Do not change user accessibility settings
as part of this smoke.

## LNX-001A local evidence

Checked on 2026-10-31: AMD Ryzen 9 5950X (x86-64), CachyOS, kernel 7.3.0, KDE
Plasma 6.8.2 on Wayland (KWin 6.8.2), GTK 4.24.1, GLib 2.90.1, Pango 1.58.2,
gtk-rs (gtk4 0.11.5), Rust 1.99.1, Python 3.14.8.

- `python3 apps/linux/tools/check.py` passed: format, Clippy, the Linux
  license policy (65 packages) and both smoke modes in debug and release on
  the Wayland backend.
- Both smoke modes also passed on the X11 backend through Xwayland
  (`GDK_BACKEND=x11`), the backend CI uses.
- A deliberately wrong Close Window accelerator made the smoke fail with
  `accelerator for Close Window`.
- A live AT-SPI inspection of the release binary showed an application
  `markdown-linux` with a `frame` "Markdown" (active, showing), a `label`
  "No document open" and a `menu bar` with focusable `menu item`s File and
  Help.
- A second launch exited 0 and the first process then had two Markdown
  frames.

Physical key presses, the window controls, the About dialog's appearance and
Orca were not exercised in this pass; the manual check above covers them.

## LNX-001B local evidence

Checked on 2026-10-31 on the host above (CachyOS, kernel 7.3.0, KDE Plasma
6.8.2 Wayland, GTK 4.24.1, glibc 2.44, Rust 1.99.1, Python 3.14.8):

- `python3 apps/linux/tools/check.py` passed on Wayland, and under
  `GDK_BACKEND=x11 dbus-run-session -- xvfb-run -a` as CI runs it: package
  staging and audit (24 exports), format, Clippy, the license policy, 15
  consumer tests in debug and in release, both smoke modes with the core
  check in each configuration, and the release probe.
- A debug build pointed at the release package (`MARKDOWN_CORE_PACKAGE`)
  failed in the build script with a configuration mismatch.
- The release app's `RUNPATH` is `$ORIGIN`-relative only, and the packaged
  library contains no checkout or home path.
- Measurements, host limits and the dense 8 MiB peak are in the
  [integration report](../../docs/Linux-Core-Integration.md#measurements).

## Local files and loading (LNX-001C)

Open… (Ctrl+O) uses `GtkFileChooserNative`, which can use the desktop portal.
Cancel leaves the selected document unchanged. Open replaces the invoking
window's selection; association delivery opens one window per file, reusing
an active empty window for the first file. New Window remains empty. Reload
(Ctrl+R) is available after selection, including after a read failure. The
Markdown/text picker filter is a discovery hint: All files permits any
explicitly selected local regular UTF-8 file, including extensionless files or
other suffixes. Remote URIs, directories, devices and FIFOs are unsupported.
File arguments use Gio's OS-string API so non-UTF-8 Linux names remain exact.
The title shows only a sanitized, bounded basename; failure messages contain
no path or raw I/O diagnostic.

A capability grants one selected path and its symlink target, without sibling
or parent-directory access. Reload follows the selected path again, so atomic
saves and symlink retargeting select the current target. It does not pin an
inode. This unsandboxed development binary has ordinary process permissions;
the capability is an application boundary, with an explicit revocation token,
rather than OS sandbox enforcement. Grants are not persisted. Portal grant
revocation, physical removable-volume unplug and Flatpak persistence have not
been tested by this slice. Simulated ENODEV/ENXIO/ESTALE/ETIMEDOUT errors test
only unavailable-storage mapping. Real chmod-denied reads are tested when
running unprivileged; root cannot provide that evidence.

The host opens read-only/nonblocking with O_NOCTTY (verified Linux x86-64 flag
values), checks the opened descriptor is regular, then reads chunks with a
5 MiB source limit plus one sentinel byte. Actual bytes are bounded even if a
file grows after metadata was checked. UTF-8 and complexity errors come from
the core. Missing, denied, explicitly revoked and unavailable storage have
separate typed recovery messages; only current read-access failures update
core availability. A failed current load clears the retained model and shows
the error. Reload recovers once access returns.

One host dispatcher serializes reads and core-admission retries, without
waiting for parsing to finish. Each window keeps at most one pending metadata
request; replacement removes obsolete queued work. One original source buffer
and one submission clone may be retained before admission; two parses remain
the process-wide core limit. Busy retries wake on cancellation or every 50 ms,
with a 30-second admission deadline. Loaded models and queue metadata scale
with windows; these bounds are not a whole-app memory budget.

Every selection/reload/close advances a host request serial before cancelling
read/parse work. Publication and error handling check that serial, so a stale
read error cannot alter the replacement session's availability. Cancellation
handles callback-before-install and synchronous queued-cancel races. Close
and Quit remove queued work, cancel running requests and asynchronously release
sessions; GTK never waits for the core worker. Completion polling runs only
while a load is pending, and both window close and programmatic destruction
detach its state and cancel work. A failed replacement-session allocation
preserves the prior selection and Reload lineage. Large replaced/stale owned
results are disposed off the GTK thread.

Cancellation is cooperative between reads. A regular-file kernel read on a
stalled FUSE/network mount may block despite O_NONBLOCK, delaying dispatcher
reclamation and subsequent reads. UI publication is invalidated immediately;
there is no claim of a bounded disk-unplug or I/O interruption deadline. This
slice adds no watcher, restoration, recents, resource loader or renderer.

The automated picker smoke uses the GTK native fallback with per-child
`GDK_DEBUG=no-portals`; on older GTK without that flag it requires the normal
fallback (as on the hosted Xvfb session). It responds to the fallback dialog,
which forwards through the real native chooser response callback. Chooser
configuration uses temporary XDG directories and an in-memory settings backend.
Normal app launches retain the desktop's portal behavior. Physical Ctrl+O and
Ctrl+R, interactive portal selection/cancellation and real grant revocation
remain manual checks. The smoke's load-status label is a native accessible
label; document reading/heading navigation still require LNX-001D1 evidence.

To run only the isolated development association check after building:

```sh
python3 apps/linux/tools/check_association.py build/linux/target/debug/markdown-linux
```

Extend the manual shell check by opening an ordinary Markdown file through the
desktop picker, editing it in another app and pressing Ctrl+R, removing it and
confirming the recovery message, then restoring it and reloading. Try All files
with an extensionless UTF-8 file. Confirm headings, prose, lists and code are
readable; activate outline entries and a same-document link. Select text within
one fragment using pointer and keyboard and copy it manually if desired.

## LNX-001C local evidence

Checked on 2026-11-01 (America/Denver), x86-64 AMD Ryzen 9 5950X, CachyOS
kernel 7.3.0-4-cachyos, KDE Plasma/KWin 6.8.2 Wayland, GTK 4.24.1,
GLib 2.90.1, Pango 1.58.2, Rust 1.99.1, Python 3.14.8, unprivileged uid 1000:

- `python3 apps/linux/tools/check.py` passed on Wayland.
- `GDK_BACKEND=x11 dbus-run-session -- xvfb-run -a python3 apps/linux/tools/check.py`
  passed on X11. Each command stages/audits both core packages, checks format,
  Clippy and license policy, and runs 11 document tests plus 15 core consumer
  tests in both debug and release, both shell smoke modes in each configuration,
  isolated desktop-entry delivery in each configuration and the release probe.
- Document tests cover real denied reads, explicit capability revocation,
  missing-file recovery, FIFO/device rejection, bounded growth, invalid UTF-8,
  complexity limits, unchanged reloads, stale availability/results, a held-read
  replacement/close barrier, callback installation/cancellation races and an
  observed Busy retry before admission is released. Storage-error mapping uses
  injected errno values; no physical unplug or portal revocation is claimed.
- Chooser Cancel must dismiss the actual mapped fallback dialog before the smoke
  reopens it. The smoke checks native actions and installed accelerators; physical
  keys and interactive portal selection remain the manual checks above.
- A live AT-SPI inspection could not run: the existing accessibility bus refused
  connection, and isolated-bus retries could not expose the app because host
  service activation failed. GTK smoke role checks pass; no new AT-SPI or Orca
  result is claimed. LNX-001D1 must still prove the document accessibility gate.

Close during an actively running parse and admission-timeout reclamation have
no direct host-level barrier test in this slice. Existing core consumer tests
cover running cancellation; host tests cover held reads, stale publication,
queued cancellation and cancellation before handle installation. Whole-app
startup, rendering and memory acceptance remain later tasks.

The single host dispatcher also imposes cross-window delays: one stalled
FUSE/network read prevents reads for every other window, even for local files.
Waiting for a core admission slot can likewise delay the next window's read
for up to the 30-second retry deadline. GTK remains responsive, but those
windows stay at “Loading document…” until the dispatcher advances. Bounded
parallel reads or fair admission scheduling require LNX-001G measurements;
they are not implemented by this slice.

## Native reader (LNX-001D)

The reader uses a lazy `GtkListView` of bounded UTF-8 text fragments, with a
separate native outline. Each heading's first fragment has its native heading
role/level; continuations retain heading styling with paragraph roles. Body
labels also have paragraph roles. Ordinary soft line breaks flow as spaces;
explicit Markdown hard breaks remain newlines. Headings, prose, ordered/unordered lists, nested
items, emphasis/strong/strike, inline code and code blocks are presented from
owned model-v2 values. Code wraps in monospace. Outline entries use core titles,
levels and anchors; activation reveals and focuses the heading, including
unrealized distant rows. Scrolling reveals the row minimally, without promising
heading-at-top alignment. Images use readable alt text only; unsupported blocks
and raw HTML retain escaped source fallback. No HTML is executed or resources
loaded. NUL and XML-invalid controls become visible replacement characters.
Tables and richer extensions retain basic readable content; deeper presentation
belongs after the accessibility gate.

A native label supports pointer/keyboard selection and plain-text copy within
one fragment. Selection does not cross fragment seams and is reset when the row
is recycled or a document is reloaded/replaced. Full document/global selection
remains LNX-001G. Fragment seams can introduce early line breaks; every fragment
is conservatively limited to 512 UTF-8 bytes, within D-017's 1024-byte whitespace
and 512-byte unbreakable bounds. Width hints are 40 characters. There is no
whole-document `GtkTextView` or eager widget population.

Links use generated plan-epoch/fragment/intent tokens in escaped Pango markup.
The native handler always suppresses GTK's default activation. Only a core
same-document fragment or canonical external `http:`, `https:` or `mailto:`
target can activate. External targets launch through GTK's URI launcher with
the window parent. Relative/capability-requiring, denied and missing-anchor
links stay inert: selecting a file grants no folder or sibling-document access.
The automated checks do not launch a browser/mail client or access the network.

The pure plan is prepared on successful core-worker completion before the
serial-tagged result is sent to GTK. It checks shared cancellation at node,
allocation and fragment boundaries and before publication. Plan admission caps
accounted owned UTF-8/record payload at 128 MiB, conservatively charging temporary
runs, copied traversal indices and anchor-map entries as well. This is an
allocation-policy bound, not exact allocator RSS or a whole-app memory budget.
Budget exhaustion maps to the existing complexity message. Cyclic/deep invalid
models and out-of-range link indices fail without indexing panics. The core
worker serializes plan construction, so a large plan can delay other windows'
core work; scheduling/performance tuning remains LNX-001G. Large stale plans
and replaced models are released off the GTK thread.

Packaged-core renderer tests cover all eight corpus outlines, inline/list/code
semantics, escaped raw HTML, alt text, URI policy and stale/forged token rejection,
UTF-8/style/link clipping, injected budget exhaustion and cancellation. A held
completed-plan barrier tests replacement, reload and close before publication;
existing held-read and lifecycle tests remain in place. Native smoke selection
checks inspect bounds only and leave the user's clipboard untouched.

LNX-001D1 is still mandatory before deeper renderer work: native roles and
headless/native smoke navigation do not prove AT-SPI whole-document access,
Orca continuous reading across virtualized rows, or off-screen heading access.
No new Orca proof is claimed here. GTK 4.14 is the compatibility floor; local
checks on newer GTK do not replace CI evidence at that floor.

### LNX-001D local evidence

Checked on 2026-11-01 (America/Denver), AMD Ryzen 9 5950X x86-64,
CachyOS kernel 7.3.0-4-cachyos, KDE Plasma/KWin 6.8.2 Wayland, GTK 4.24.1,
Rust 1.99.1 and Python 3.14.8:

- `python3 apps/linux/tools/check.py` and
  `GDK_BACKEND=x11 dbus-run-session -- xvfb-run -a python3 apps/linux/tools/check.py`
  both passed with the final GTK `v4_14` feature configuration. Each runs
  12 document/loader, 5 renderer and 15 core consumer tests in debug and release,
  format, Clippy, Linux dependency policy, package audits, reader/shell/last-window
  and isolated association smokes, and the release probe.
- Native smoke checks distant outline/fragment navigation and focus, selectable
  text bounds, exactly one visible text label per row, recycling cleanup and
  document replacement. A synthetic 1,602-heading document stays below the
  smoke's 1,000-realized-row limit; an exact row count is not emitted. This
  proves lazy realization for that case, not a 5 MiB performance budget.
- Tests use packaged core parses for all eight corpus outlines, nested-only
  and empty list markers, escaped fallback/control characters, styled UTF-8
  fragments, link policy/tokens, plan budgets and cancellation. A completed-plan
  barrier proves replacement/reload/close suppression before publication.
- Live AT-SPI inspection remains unavailable: Registry activation reports a
  failed unit. Private-bus address discovery is not an application-tree proof;
  no unrelated apps were enumerated and no services or user accessibility
  settings were changed. LNX-001D1 still needs AT-SPI and owner-confirmed Orca.

No browser/mail client was launched and the user's clipboard was untouched.
Physical input, continuous/global selection, cold/warm content presentation,
scroll pacing, complete memory budgets and mixed scaling remain unmeasured.

After Grok review 1 (PR #52), both full native commands passed again in debug
and release with 12 document/loader, 8 renderer and 15 core tests per backend
and profile (140 test executions). New checks distinguish soft/hard breaks,
prove mixed-case source schemes become core canonical targets, and verify a
1,103-byte heading occupies three fragments with one semantic Heading role and
styled Paragraph continuations. Native fragment limits remain unchanged.
Plan disposal now reports thread-creation failure without panicking; resource
exhaustion was not fault-injected. Reload position preservation is recorded
for LNX-001H. These role checks do not replace the LNX-001D1 AT-SPI/Orca gate.

## Early document accessibility gate (LNX-001D1)

The [production accessibility inspection](../../docs/Linux-Accessibility-Gate.md)
verified native AT-SPI document and heading semantics: exposed headings report
`Role.HEADING` with attribute `level=1`, body fragments report `Role.PARAGRAPH`,
and exposed text strictly matches the model reading order.

Under owner decision **D-035**, MVP delivery prioritizes document presentation,
tables, task lists, and images, minimizing screen-reader troubleshooting. The
`LNX-001D1` early gate is satisfied for MVP on the proven native GTK semantics
and outline navigation, while off-screen Orca structural navigation (`H`) and
unbroken continuous reading (Say All) across virtualized rows are formally
documented and deferred to post-MVP (`ADV-001`). Deeper Linux renderer work
(`LNX-001E` and onward) is unblocked.

Run `python3 apps/linux/tools/probe_accessibility.py` after building the release
app to reproduce the AT-SPI inspection. It generates public text and uses a
private D-Bus session and temporary registry on the current display, without
changing desktop accessibility settings/services or launching Orca. Exit 0
means inspection completed; read the reported failures. Use `--configuration
debug` for debug, or `--prepare-only` for a persistent public owner-test fixture.

## Tables, task lists and images (LNX-001E)

- **Tables:** GFM tables render as one virtual row fragment per table row with
  tab-separated cells for native TSV clipboard copying. Cells use a monospace font,
  bold header styling, and alternate-row zebra striping with separator borders.
  Short rows are padded with tabs up to the table's column count. Images in table
  cells render their alt text into cell runs without leaking into subsequent paragraphs.
- **Task lists:** Task list items display read-only ☑ (`\u{2611}`) markers with
  accent styling for checked items and ☐ (`\u{2610}`) markers with muted styling
  for unchecked items.
- **Image resource policy:** Local image loading follows the core's v2 resource
  classification and URI policy:
  - Remote images (`MD_TARGET_DENIED` with `MD_DENIAL_REMOTE_RESOURCE` or external)
    and unsupported schemes (`data:`, fragment-only) are blocked.
  - Relative images beside the document are read via `DocumentResources` from the
    document's folder. Relative paths are normalized lexically and canonicalized;
    any path escaping the document folder (`..` or symlink escapes), absolute paths,
    or paths with null bytes are rejected (`OutsideFolder`).
  - Only regular files are opened; directories, FIFOs, and devices are rejected.
  - Image files are size-capped at 16 MiB.
  - Format validation rejects SVG / XML vectors as `UnsupportedType` (ADV-002).
  - Raster format inspection validates PNG, JPEG, GIF, BMP, and WebP headers, enforcing
    dimension bomb caps (32 MP = 32 × 1024 × 1024 pixels) and side caps (2048 px).
  - Per-document budgets enforce at most 128 distinct images and 128 MiB of decoded
    pixel memory. Identical image paths are deduplicated to a single read.
  - Succeeded images render via native `gtk::Picture` backed by `gdk::Texture` with
    per-reader texture caching.
  - Blocked or failed images show their alt text with italic status messages (e.g.
    `[alt (Remote images are blocked)]`, `[alt (Images outside the document’s folder are not shown)]`).
    Messages name no filesystem paths.
- **Validation:** Debug and release suites pass 13 renderer tests, 12 document/loader
  tests, and 15 core consumer tests per profile. The GTK native shell smoke (`--smoke-test`)
  verifies rendering of rich blocks (table rows with TSV, task list markers, and local
  image rendering through real `DocumentResources` while remote and escaping images are blocked).

## Find, text scaling and appearance (LNX-001F)

- **Document Find**: `md_snapshot_find` C ABI binding in `apps/linux/core/src/ffi.rs`,
  non-blocking worker find with `FindGate` cancellation, dynamic buffer sizing with retry on
  `MD_ERR_BUFFER_TOO_SMALL`, generation validation against `MD_ERR_SUPERSEDED`, and consumer
  tests in `apps/linux/core/tests/consumer.rs`.
- **Render match mapping**: `FindMatches`, `FindMatch`, `FindMatchRange`, `RenderPlan::map_matches`,
  and `Fragment::markup_with_highlights` mapping core node matches into virtualized fragment
  runs with Pango orange (`#ff7800`) active and yellow (`#f6d32d`) passive highlights across
  inline boundaries and soft/hard breaks.
- **FindBar widget**: GTK 4 `FindBar` widget (`apps/linux/src/find_bar.rs`) with search entry,
  next/prev navigation buttons, match status label, Match Case / Whole Words check buttons,
  close button, and keyboard shortcuts (`Ctrl+F`, `F3`, `Shift+F3`, Return/Shift+Return, and
  `stop-search` Escape dismissal).
- **Text scaling**: 9 discrete zoom steps (75% to 250%) with scroll position retention across
  scale changes via visible fragment anchoring, keyboard shortcuts (`Ctrl++`/`Ctrl+=`, `Ctrl+-`,
  `Ctrl+0`), and per-reader scoped CSS class isolation (`.reader-scale-{reader_id}`) with
  cleanup on reader drop.
- **Theme switching & preferences**: System, Light, and Dark themes with dynamic
  `gtk-interface-color-scheme` resetting/setting and `gtk-application-prefer-dark-theme` fallback.
  Atomic persistent JSON preferences store under `$XDG_CONFIG_HOME/markdown/preferences.json`
  with NaN safety and `GSETTINGS_BACKEND=memory` test isolation.

## Large documents, global selection and accessibility (LNX-001G)

- **Global selection model**: Document-level `DocumentPosition` and `DocumentSelection` spanning
  virtualized rows and fragment seams, with plain rendered text slicing (`text_between`) inserting
  paragraph/table separators, and Markdown source slicing (`source_between`) returning exact
  source bytes for whole-document selection, node spans for whole-block selections, and exact plain-text bytes for sub-fragment selections.
- **Selection presentation**: Dynamic Pango markup generation with GNOME/GTK blue accent highlight
  (`<span background="#3584e4" foreground="#ffffff">`) composing cleanly with active/passive
  find match highlights.
- **Gestures and keyboard selection**:
  - `GtkGestureDrag` with capture-phase propagation on `GtkListView`, Pango layout hit testing
    via `layout.xy_to_index`, and edge auto-scrolling during drag. Gesture sequence is claimed only
    once the 4 px drag threshold is crossed so plain link clicks pass through cleanly. Weak references
    prevent controller/timer closure cycles and ensure prompt memory release on window drop.
  - Keyboard navigation: Shift+arrows for character/fragment extension (starting from reading caret
    anchor when no selection exists), Shift+Ctrl+Home/End for document start/end extension, Escape
    to clear selection, Select All (`Ctrl+A`), and Copy (`Ctrl+C`).
- **Dual-format native clipboard**: Sets both `text/plain` rendered text and `text/markdown`
  UTF-8 source bytes via `gdk::ContentProvider::new_union` on the display clipboard.
- **Accessibility**: Preserved AT-SPI document/heading semantics, verified with
  `apps/linux/tools/probe_accessibility.py`.
- **Performance budgets**: Automated measurement tool `apps/linux/tools/measure.py` measuring
  `launch`, `interaction`, and `repeated` modes:
  - **In-process launch pipeline (not D-016 launch evidence)**:
    - Measures core read, parse, and render-plan build pipeline before window presentation.
    - `prose-1mib`: median pipeline 89.86 ms (parse 78.13 ms, plan 11.76 ms).
    - `long-lines-1mib`: median pipeline 9.20 ms (parse 5.94 ms, plan 2.79 ms).
    - `prose-5mib`: median pipeline 578.36 ms (parse 521.88 ms, plan 54.66 ms; included in D-016).
  - **Outline target fragment resolution**:
    - 0.01 ms median across 1 MiB prose, 5 MiB prose, and 1 MiB long lines.
    - Note: This measures outline heading target fragment resolution and text extraction; end-to-end off-screen scroll jumps and GTK layout will be measured with GTK frame clock hooks in MVP profile checks.
  - **Copy selection**:
    - 1 MiB prose: text/markdown extraction in 4.93 ms, clipboard write in 8.41 ms ($< 15\,\text{ms}$ total).
    - 5 MiB prose: text/markdown extraction in 24.49 ms, clipboard write in 10.65 ms.
    - Verified exact byte-identical readback against source Markdown.
  - **Repeated loads & memory reclamation**:
    - 10 repeated loads evaluated glibc allocator caching and `malloc_trim(0)`.
    - 1 MiB prose trimmed RSS is flat at $\sim 51.1\,\text{MiB}$ (untrimmed glibc cache $\sim 88.0\,\text{MiB}$).
    - 5 MiB prose trimmed RSS is flat at $\sim 153.4\,\text{MiB}$ (untrimmed glibc cache $\sim 266.4\,\text{MiB}$).

## External refresh, anchors and reading restoration (LNX-001H)

- **File monitoring and external refresh**:
  - `DocumentWatcher` monitors document files and parent directories via `gio::FileMonitor`,
    detecting external content modifications, renames, atomic replacements, and deletions.
  - Events are debounced by 100 ms to coalesce rapid write bursts.
  - Refresh preserves the on-screen rendered view and reading position until the new revision
    is parsed and built; deleted or inaccessible files retain the stale document rather than
    clearing the view.
- **Core anchors and external change disposition**:
  - FFI functions `md_snapshot_anchor_at`, `md_snapshot_anchor_for_node`, and
    `md_snapshot_resolve_anchor` in `apps/linux/core/src/ffi.rs`.
  - `CoreSnapshot` wrapper manages native snapshot handle lifetimes with worker-thread non-blocking
    asynchronous drop (`md_snapshot_release`).
  - `CoreSession::external_change` provides change disposition checking against document revision tokens.
- **Render plan bidirectional offset mapping**:
  - `RenderPlan::source_offset_at` maps document position (fragment and character offset) to
    underlying Markdown source byte offsets.
  - `RenderPlan::position_at_source_offset` maps source byte offsets back to fragment and character
    positions, handling atomic runs and fallbacks.
- **State and reading position restoration**:
  - `SavedPosition` stores top visible fragment and selection start/end as base64-encoded core anchors.
  - `WindowRestorationState` and `restoration::RestorationStore` persist window state (file path,
    anchors, text scale, outline visibility) to `$XDG_CONFIG_HOME/markdown/restoration.json`
    (or custom `MARKDOWN_RESTORATION_PATH`), with atomic write and in-memory test isolation.
- **Two-phase relaunch verification**:
  - Verified via `--relaunch-check prepare <file>` and `--relaunch-check verify <file>` in
    `apps/linux/src/relaunch.rs`, asserting exact document, top visible position, and active text
    selection restoration across process restarts.
- **Refresh performance measurements**:
  - `apps/linux/tools/measure.py refresh --count 5` measures 5 consecutive external modifications:
    - `prose-1mib`: median refresh 82.14 ms, `kept_place: true`, footprint $\sim 175.7\,\text{MiB}$.
    - `long-lines-1mib`: median refresh 6.28 ms, `kept_place: true`, footprint $\sim 42.6\,\text{MiB}$.
    - `prose-5mib`: median refresh 582.07 ms, `kept_place: true`, footprint $\sim 774.9\,\text{MiB}$.

## Development artifact and licenses (LNX-001I)

- **Artifact packaging (`apps/linux/tools/artifact.py`)**:
  - Stages an unsigned release tarball (`build/linux/artifacts/Markdown-<version>-<commit>-linux-x86_64.tar.gz`)
    plus a sibling `<name>.json` build metadata record.
  - Contains `bin/markdown-linux` (stripped, `$ORIGIN/../lib` `RUNPATH`),
    `lib/libmarkdown_ffi.so` (stripped, exact 24 `md_` C ABI exports),
    `share/applications/io.github.awesomejt.markdown.desktop`, `BuildInfo.json`, and
    `Licenses/`.
  - Built with `--remap-path-prefix` so no checkout, home, or `CARGO_HOME` path appears in the
    packaged files.
- **License inventory (`apps/linux/tools/licenses.py`)**:
  - Inventories all linked normal Rust dependencies across both `markdown-ffi` (`model-v2`) and
    `markdown-linux` (excluding proc-macro, build, and dev crates), validates SPDX expressions
    against the dependency policy, and writes `Licenses/LICENSE`,
    `Licenses/THIRD-PARTY-NOTICES.txt`, and `Licenses/inventory.json`.
- **Relocated verification**:
  - Extracts the tarball outside the checkout and verifies ELF64 x86-64 headers, 24 C ABI
    symbols, `$ORIGIN`-only `RUNPATH`, `ldd` resolution to the bundled `lib/libmarkdown_ffi.so`,
    zero leaked build-machine paths, `desktop-file-validate` (when installed), license notice
    completeness, `--smoke-test`, `--smoke-test=last-window`, `check_association.py`, and
    two-phase `--relaunch-check` against the relocated binary.
- **Skeleton acceptance**: Recorded in [Linux-Skeleton-Acceptance.md](../../docs/Linux-Skeleton-Acceptance.md).

## Folder capability, recents and access recovery (LNX-002A)

- **Folder capability (`FolderCapability` / `FolderError`)**:
  - `File > Open Folder…` (`Ctrl+Shift+O`) opens `GtkFileChooserNative` in folder-selection mode and
    validates an explicit `FolderCapability` (`apps/linux/src/document/access.rs`).
  - Folder grants scope sibling resources for in-folder documents (`contains_file`) and
    propagate revocation to folder-scoped `DocumentCapability` instances; explicitly opened
    outside-folder documents fall back to per-file capability while folder-level errors
    (`AccessRevoked`, `NotFound`, etc.) surface through the recovery bar.
  - Typed path-free `FolderError` variants distinguish `NotFound` (missing/moved),
    `PermissionDenied`, `AccessRevoked`, `VolumeUnavailable`, `NotDirectory`, `NonLocalFolder`,
    `OutsideFolder`, and `ReadFailed`.
- **Persistent recents (`apps/linux/src/recents.rs`)**:
  - Records recent files and workspace folders (capped at 10 each, deduplicated by exact path,
    including lossless hex encoding for non-UTF-8 Linux paths) with `grant_active` state in
    `$XDG_CONFIG_HOME/markdown/recents.json` (or `MARKDOWN_RECENTS_PATH`, with
    `MARKDOWN_RECENTS_IN_MEMORY` isolation for tests and smokes).
  - `File > Recent Items…` opens a transient dialog showing recent workspaces and files with live
    availability status (`Available`, `Missing or moved`, `Permission denied`, `Access revoked`,
    `Storage unavailable`) and `Open`, `Relocate…` / `Re-grant…`, `Remove`, and `Clear All`
    controls.
- **Inline access recovery (`RecoveryBar`)**:
  - When opening a file or folder fails with a recoverable error (`NotFound`, `PermissionDenied`,
    `AccessRevoked`, `VolumeUnavailable`), an inline recovery bar offers `Relocate…` or
    `Re-grant Access…`, updating the recents store (`relocate_entry`) and opening the recovered
    target.

## Native workspace browser and navigation (LNX-002B)

- **Adapter-owned enumeration and core path classification (`apps/linux/src/document/workspace.rs`, `apps/linux/core/src/workspace.rs`)**:
  - Opening a folder enumerates directory entries off the main thread (`gio::spawn_blocking`)
    under the active `FolderCapability` (bounded at 100,000 entries and 256 levels; symlinked
    directories are skipped to prevent loops or root escapes).
  - Each relative path is classified through the C ABI `md_workspace_classify_path`: invalid
    UTF-8, control/bidi, or malformed names are skipped (`skipped_invalid`), while valid names
    with invisible characters (`MD_PATH_INVISIBLE`) are kept and flagged visually and accessibly
    with a `⚠` indicator.
- **Virtualized GTK 4 browser and keyboard navigation (`apps/linux/src/workspace_browser.rs`)**:
  - Uses `gtk::ListView` + `gtk::SingleSelection` over `CountModel` so large folders (1,000+
    entries) materialize only visible viewport rows, with `AccessibleRole::TreeItem`,
    `AccessibleProperty::Level`, and `AccessibleState::Expanded`.
  - Keyboard navigation supports `Up`/`Down`/`Home`/`End`/`PageUp`/`PageDown`, `Right` (expand
    folder or move into first child), `Left` (collapse folder or jump to parent), `Return`
    (toggle folder or open file through `FolderCapability`), and `View > Workspace Sidebar`
    (`Ctrl+B`) to toggle visibility, alongside `All` (Markdown-only vs all files), `.*` (hidden
    entries), `↻` (refresh), and `×` (close workspace) controls.

## Native workspace search UI (LNX-002C)

- **Core C ABI bindings and wrappers (`apps/linux/core/src/ffi.rs`, `apps/linux/core/src/workspace.rs`, `apps/linux/core/src/runtime.rs`)**:
  - Declares and validates `md_workspace_find_names`, `md_workspace_content_admit`, and
    `md_workspace_content_search` alongside all workspace struct sizes in `runtime::validate()`.
  - Exposes safe Rust wrappers (`find_workspace_names`, `admit_workspace_content`,
    `search_workspace_content`, `ContentProgress`, `ContentSearchOptions`, `NameSearchOptions`)
    with `MD_ERR_BUFFER_TOO_SMALL` retry handling and bounds-checked snippet/anchor extraction.
- **Bounded, cancellable background search (`apps/linux/src/document/workspace_search.rs`)**:
  - Runs file-name and content search on a background worker (`workspace-search` thread),
    enforcing canonical folder containment on every file read, core admission/budget caps
    (`max_file_bytes`, `max_files`, `max_total_bytes`, `max_total_matches`), and cooperative
    cancellation via `AtomicBool` between files and on superseded queries.
- **Virtualized GTK 4 search panel and result navigation (`apps/linux/src/workspace_search_panel.rs`, `apps/linux/src/workspace_browser.rs`, `apps/linux/src/files.rs`)**:
  - Integrates a `🔍` mode toggle in the workspace sidebar and `Edit > Find in Workspace…`
    (`Ctrl+Shift+F`, `win.workspace-search`), with `Match Case`, `Whole Words`, and `Stop`
    controls.
  - Displays file-name hits and grouped content-snippet hits with Pango match highlights in a
    virtualized `gtk::ListView`; activating a hit opens the file through `FolderCapability` and
    jumps to the matched source offset (or resolves its core anchor if the file changed).

## Persistent preferences and native settings (LNX-002D)

- **Versioned preferences schema and migration (`apps/linux/src/preferences.rs`)**:
  - Upgrades `$XDG_CONFIG_HOME/markdown/preferences.json` (or `MARKDOWN_PREFERENCES_PATH`)
    to `schema_version: 2`, adding `show_outline_by_default` and `restore_session_on_launch`
    alongside `theme` and `text_scale`.
  - Automatically migrates legacy v1 preferences (missing or `schema_version: 1`) to v2 on
    load and writes the upgraded file atomically while preserving existing `theme` and clamped
    `text_scale`. Future schema versions (`> 2`) preserve valid known fields without
    overwriting the file on disk.
- **Native GTK 4 Preferences dialog (`apps/linux/src/preferences_dialog.rs`, `apps/linux/src/main.rs`)**:
  - Adds `Edit > Preferences…` (`Ctrl+,`, `app.preferences`) with live controls for Theme
    (`System`, `Light`, `Dark`), Default text size (`75%`–`250%`), Show document outline by
    default, Restore previous session on launch, and `Reset to Defaults` / `Close` actions.
  - Smoke and two-phase `--relaunch-check` tests verify live dialog updates, defaults reset,
    legacy v1→v2 migration on disk, and cross-launch persistence.

## Workspace watching, restoration and performance (LNX-002E)

- **Bounded workspace watcher (`apps/linux/src/document/watcher.rs`, `apps/linux/src/files.rs`)**:
  - `WorkspaceWatcher` monitors the active workspace root, its parent directory (for root
    deletion, move-out, unmount, or permission loss), and enumerated subdirectories up to
    `MAX_WATCHED_DIRS` (256) using `gio::FileMonitor`.
  - Rapid change storms are coalesced with a 150 ms debounce window and a 1,000 ms maximum
    coalesce deadline. Overlapping `WorkspaceTree::enumerate` calls are prevented via
    in-flight gating (`workspace_refresh_in_flight` / `workspace_refresh_pending`), preserving
    expanded folders, selection, and active sidebar mode (`preserve_state: true`).
  - Access loss on the active workspace (e.g., folder deletion or `chmod 000`) automatically
    clears the workspace, disarms the watcher, and surfaces `RecoveryBar` for relocation or
    re-granting access.
- **Session and workspace restoration (`apps/linux/src/restoration.rs`, `apps/linux/src/files.rs`)**:
  - `WindowRestorationState` persists `workspace_path`, `workspace_sidebar_visible`,
    `workspace_expanded_paths`, `workspace_show_hidden`, and `workspace_markdown_only` alongside
    document path, core anchors, text scale, and outline visibility, remaining backward
    compatible with legacy v1 restoration files.
  - Windows with only a workspace open (no active document) are saved and restored; missing or
    revoked workspaces on relaunch surface `RecoveryBar` instead of failing silently.
- **Performance tuning (`apps/linux/src/document/workspace.rs`)**:
  - `WorkspaceTree::enumerate` precomputes lowercase entry names once per entry before sorting
    directory children, avoiding $O(N \log N)$ string allocations on large workspaces.

## Development packaging and complete R1 conformance (LNX-002F)

- **R1 conformance**:
  - **Relative Markdown link navigation (`apps/linux/src/render.rs`, `apps/linux/src/reader.rs`, `apps/linux/src/files.rs`)**:
    `MD_TARGET_REQUIRES_CAPABILITY` maps to `Target::Relative { path, fragment }`. Clicking a
    relative Markdown link within an active workspace opens the target through
    `FolderCapability::open_document` (canonical containment enforced) and jumps to `#fragment`
    headings; outside-folder targets surface `OutsideFolder`, and single-file sessions without a
    workspace folder grant prompt the user to open the containing folder.
  - **Lazy bounded syntax highlighting (`apps/linux/src/syntax.rs`, `apps/linux/src/render.rs`)**:
    Fenced code blocks (`MD_NODE_CODE_BLOCK`) highlight lazily in `Fragment::markup_with_highlights_and_selection`
    only for realized viewport rows across Rust, Python, JS/TS, C/C++, Go, Shell, JSON, YAML/TOML,
    SQL, and HTML/XML/CSS, bounded at `16 KiB` (`MAX_HIGHLIGHT_BYTES`) and `2,048` tokens
    (`MAX_HIGHLIGHT_TOKENS`) per fragment without interfering with find or selection highlights.
  - **YAML front matter properties and alerts (`apps/linux/src/render.rs`, `apps/linux/src/reader.rs`)**:
    `RenderPlan` extracts typed `doc.properties` separately from document content; `Reader`
    exposes them in a collapsible `Properties (N)` expander (`document-properties`) above the
    reader view. `MD_NODE_ALERT` blocks render with semantic labels (`Note:`, `Tip:`, `Important:`,
    `Warning:`, `Caution:`).
  - **Core and semantic contract diagnostics (`apps/linux/core/src/runtime.rs`, `apps/linux/src/main.rs`)**:
    `--version` and `Help > About Markdown` (`system_information`) report the negotiated semantic
    contract (`model-v2`, ABI v1, anchor v1) and linked core package configuration/fingerprint.
- **Installable development packaging (`apps/linux/tools/artifact.py`)**:
  - The unsigned x86-64 `.tar.gz` development artifact includes `install.sh` and `uninstall.sh`
    for user/prefix installation (`PREFIX=${HOME}/.local` default), rewriting the desktop entry's
    `Exec=` to the installed binary path and installing `Licenses/` and `BuildInfo.json` under
    `share/doc/markdown-linux/`.
  - `artifact.py` verifies both relocated extraction and full `install.sh` → `--version` /
    `desktop-file-validate` / `ldd` / `--smoke-test` / `--relaunch-check` → `uninstall.sh`.
- **Named-host performance budgets (`apps/linux/src/measure.rs`, `apps/linux/tools/measure.py`)**:
  - Added GTK frame proxies `window-launch` and `jump-frame` (`frame_clock` `after-paint`) modes.
  - Measured on AMD Ryzen 9 5950X, CachyOS KDE Plasma Wayland, GTK 4.24.1 (Release, 5 runs each):
    - `window-launch` (external `CLOCK_MONOTONIC` from `measure.py` spawn to GTK `after-paint`):
      `prose-1mib` median `357.83 ms` (max `368.30 ms`, proxy within `400 ms`; presentation unverified);
      `long-lines-1mib` median `409.68 ms` (max `412.50 ms`, slightly above `400 ms` due to
      1 MiB single-line Pango wrapping); `prose-5mib` median `914.19 ms`.
    - `jump-frame`: `prose-1mib` median `30.26 ms` (max `33.45 ms`, proxy within `150 ms`; destination visibility unverified);
      `prose-5mib` median `30.74 ms` (max `30.83 ms`, proxy within `150 ms`; destination visibility unverified);
      `long-lines-1mib` median `181.63 ms` (max `183.16 ms`; not an off-screen jump: its only heading is at byte zero).
    - In-process `launch` pipeline medians: `prose-1mib` `82.17 ms`, `prose-5mib` `534.90 ms`,
      `long-lines-1mib` `8.90 ms`. `refresh` (`kept_place: true` 5/5): `78.76 ms`, `644.60 ms`,
      `6.24 ms`.

### LNX-003B measurement reporting

D-016 includes `prose-1mib`, `prose-5mib`, and `long-lines-1mib`. The Python
harness and Rust `launch` probe identify these profiles; the direct Rust probe
uses fixture basename and expected byte length (a reporting label, not a content
integrity check). Arbitrary files are not automatically D-016 profiles.

`launch` reports read/session/plan `pipeline_ms` with `target_ms: null` and
`meets_target: null`. The 400/700 ms reference fields document warm/cold launch
targets; pipeline time cannot establish either result. Removed Rust
`meets_warm_budget_400ms` / `meets_cold_budget_700ms` fields asserted an invalid
boundary. `window-launch` now calls its Python timing
`spawn_to_after_paint_ms` (formerly `presented_ms`), uses the 400 ms reference
for every profile, and reports `proxy_within_target` using the worst run.
It warms the cache once and does not measure cold launch. GTK after-paint
proves neither content realization nor compositor presentation. The direct Rust
probe uses `launch_frame_proxy` because it does not control cache treatment;
only the Python harness warms once and labels `warm_launch_frame_proxy`.
Its notes describe the same callback boundary, with cache/fixture facts added
by the harness.
`jump-frame` compares prose activation proxies against 150 ms; the long-line
fixture has no off-screen heading and returns `proxy_within_target: null`.
Every mode leaves `meets_target: null` until the required presentation and
navigation evidence exists. Minimum/median/maximum retain outliers. None of
these changes waive a target or fix the measured latency.

Regression: `python3 apps/linux/tools/test_measure.py`, also run by the Linux
native check entrypoint before its display requirement, and Rust
`reporting_tests` in the app binary tests. The standalone Python command works
without a graphical session; the full native check still needs a display.

### LNX-003C launch attribution probe

`python3 apps/linux/tools/measure.py window-launch-trace --profile prose-5mib --runs 5`
uses the real window/file/loader/reader path and the same callback boundary as
`window-launch`. Trace collection is opt-in; ordinary launches retain only a
fast disabled check at each instrumentation point. There is no document text
or full path in the trace output. Existing modes retain their output contract.

`trace_stage_ms` partitions consecutive milestones, with keys naming the
**ending** milestone. `spawn_to_probe` supplies the external prefix (process
runtime, ABI validation and argument handling before the probe). The other
intervals cover application activation, window creation, capability/session
setup and worker dispatch, bounded read, core admission/parse/encode/copy to
callback, resource-aware plan preparation, delivery/poll delay, recents and
publication, reader installation, remaining load handling (including
scheduling the deferred restoration save), probe polling, and the next frame.
These are critical-path wall intervals, not exclusive CPU costs: GTK work can
run concurrently with worker parsing. Missing or reordered milestones fail
the trace. Since LNX-003E the load-time restoration save waits for a
blocking-pool thread to build the snapshot's anchor index, then runs on the
GTK thread only if the window still shows that document. Its
`restoration_position_*` milestones are therefore not timed. They may appear
anywhere after `load_handled`: before or after the frame, depending on
document size. The trace fails if they appear inside load handling. Until a
window's deferred save runs, saves triggered by other windows record that
window's restored position, if any, instead of building its index. Closing
the last window and shutdown still capture synchronously. Missing, empty, or mismatched viewport text also fails the entire
trace run; failed samples are never silently excluded from a timing spread.
Per-run stage sums reconcile with spawn-to-callback time; independent
stage medians need not sum to the median total.

After the callback timestamp, the probe checks currently bound labels for
mapped, positive-area intersection with the reader's scroll viewport and compares
their plain text with the matching plan fragments. It exports counts and a
boolean only. This establishes geometry and text fidelity for these labels;
it does not verify pixels, occlusion, full rich-block rendering, or compositor
presentation. Every mode still returns `meets_target: null`.
The trace harness retains raw timing/count samples, stage spreads and SHA-256
identities for the executable and generated fixture. Warm once, then measure;
caches are not evicted. Compare alternating traced/untraced launches on the
same binary to assess trace sensitivity; do not subtract separately measured
pipeline timings. See [Linux launch investigation](../../docs/Linux-Launch-Investigation.md).

### LNX-003F relaunch with a saved position

```sh
python3 apps/linux/tools/measure.py window-relaunch --profile prose-5mib --runs 5
python3 apps/linux/tools/measure.py window-relaunch-trace --profile prose-5mib --runs 5
```

`measure.py` first runs `--measure relaunch-prepare`, which saves a
mid-document top line and a one-fragment selection. It writes them to
`MARKDOWN_RESTORATION_PATH`, or to a temporary store when that is unset. Each
`window-relaunch` process then restores that state through
`open_restored_state`, the real relaunch path, and keeps later saves in memory,
so every run restores the same place. At the first after-paint, after its
timestamp, the probe resolves the saved anchors and checks that the top visible
fragment is within two fragments of the saved top, as the relaunch check
allows, and that the selection matches exactly. A sample that fails either
check fails the series. The trace variant reports the same stages as
`window-launch-trace`. The synchronous restore runs inside
`load_ui_finished`.

A load that will restore a saved position builds the snapshot's anchor index
on a scoped worker thread while the render plan is built, and delivers the
document only after both finish. That covers an open with a restored position
and a reload or external refresh of a shown document. The GTK-thread restore
then resolves anchors against a built index. Plain opens do not start the
build. The load-time restoration save still builds it after the frame, as
before.

### LNX-003G application-cold launch

```sh
python3 apps/linux/tools/measure.py window-launch-trace --configuration release --runs 5
python3 apps/linux/tools/measure.py window-launch-trace --configuration release --runs 5 --cold
```

`--cold` works with `window-launch` and `window-launch-trace` and needs no
root. It first runs three warm launches and polls `/proc/<pid>/maps` and
`/proc/<pid>/fd` every 2 ms to collect the regular files the app maps or holds
open, plus the executable and fixture. Because the poll misses files a launch
reads and closes quickly, it widens that set with every regular file beside
an observed file and everything under the GTK, GLib, icon, MIME, XKB, theme
and fontconfig data directories, the user's fontconfig, GTK, Mesa and NVIDIA
caches, and the GIO, GTK and gdk-pixbuf module directories. Before each
measured run it applies `posix_fadvise(POSIX_FADV_DONTNEED)` to the widened
set; no warm-up precedes the series. Pages that other processes map, such as
glibc or fonts the desktop uses, stay resident, so this is an
application-cold launch, not a system-wide cold cache. An inventory launch
that does not exit within 120 s is killed and fails the series.

Every window launch row, warm or cold, reports the child's own
`major_faults` and `block_input_ops` (512-byte units) from `wait4`, which show
whether the treatment forced storage reads. Cold reports compare with the
D-016 700 ms target and add `cache_treatment` with counts and bytes only, no
paths. `meets_target` stays null. Results are in
[Linux release evidence](../../docs/Linux-Release-Evidence.md#lnx-003g-results).

## Long-line layout and verified navigation (LNX-003D)

The native reader keeps WordChar wrapping and 512-byte fragments, and disables
Pango's generated hyphens at character fallback breaks. Source characters,
markup styles, native roles and selection offsets are preserved. This reduces
measured long-line label sizing work; it does not establish D-016 compliance.

After rebuilding the development release, run:

```sh
python3 apps/linux/tools/measure.py window-launch --profile long-lines-1mib --runs 5
python3 apps/linux/tools/measure.py jump-frame --profile long-lines-1mib --runs 5
python3 apps/linux/tools/measure.py jump-verified --profile long-lines-1mib --runs 5
python3 apps/linux/tools/probe_accessibility.py --long-lines
```

The original fixture and its outline-activation measurement are unchanged.
`jump-verified` creates a temporary derived fixture by appending a distant
heading and a 131,071-character unbroken paragraph. It waits for matching initial
viewport text, requires the destination heading and first paragraph fragment to
be off-screen, then measures outline activation through the GTK after-paint
callback that observes both mapped inside the viewport with matching text.
Unrealized destinations keep waiting; mismatches, invalid destinations and the
15-second deadline fail the process. The harness rejects an invalid sample
before reporting any spread and retains all five samples and binary/fixture
hashes. This derived workload has no accepted D-016 profile identity, and
compositor presentation remains unverified. `meets_target` stays null.

The long-line accessibility option uses generated paragraphs with a
400-character unbroken suffix. Inspect the actual result fields; a completed
inspection does not imply all accessibility operations passed. See the
[Linux investigation](../../docs/Linux-Launch-Investigation.md) for named-host
results, selection checks and remaining release evidence.
