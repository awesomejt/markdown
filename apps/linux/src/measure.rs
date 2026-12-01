//! Development performance measurements (D-012/D-016) launched by measure.py or directly via --measure.
use gtk::{gdk, glib, prelude::*};
use markdown_linux::render::{DocumentPosition, RenderPlan};
use markdown_linux_core::{CoreDocument, CoreSession};
use std::{path::Path, time::Instant};

// D-016 names profiles, not every arbitrary document below a byte ceiling.
fn d016_profile(path: &Path, source_bytes: usize) -> Option<&'static str> {
    match (path.file_name()?.to_str()?, source_bytes) {
        ("prose-1mib.md", 1_048_576) => Some("prose-1mib"),
        ("prose-5mib.md", 5_242_880) => Some("prose-5mib"),
        ("long-lines-1mib.md", 1_048_576) => Some("long-lines-1mib"),
        _ => None,
    }
}

fn pipeline_target_report(path: &Path, source_bytes: usize) -> String {
    let profile =
        d016_profile(path, source_bytes).map_or("null".to_string(), |name| format!("\"{name}\""));
    format!(
        "\"metric_kind\": \"in_process_pipeline\", \"d016_profile\": {profile}, \"reference_warm_launch_target_ms\": 400, \"reference_cold_launch_target_ms\": 700, \"target_ms\": null, \"meets_target\": null, \"target_note\": \"File read through core session and render-plan build; excludes process startup and presentation. No warm or cold launch verdict.\""
    )
}

unsafe extern "C" {
    fn malloc_trim(pad: usize) -> i32;
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
}

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

fn monotonic_seconds() -> f64 {
    let mut ts = Timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    // CLOCK_MONOTONIC = 1 on Linux
    if unsafe { clock_gettime(1, &mut ts) } == 0 {
        ts.tv_sec as f64 + (ts.tv_nsec as f64) / 1_000_000_000.0
    } else {
        0.0
    }
}

fn escape_json(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out
}

fn get_rss_kib() -> (u64, u64) {
    let mut vmrss = 0;
    let mut vmhwm = 0;
    if let Ok(content) = std::fs::read_to_string("/proc/self/status") {
        for line in content.lines() {
            if let Some(val) = line.strip_prefix("VmRSS:") {
                vmrss = val
                    .trim()
                    .trim_end_matches(" kB")
                    .trim()
                    .parse()
                    .unwrap_or(0);
            } else if let Some(val) = line.strip_prefix("VmHWM:") {
                vmhwm = val
                    .trim()
                    .trim_end_matches(" kB")
                    .trim()
                    .parse()
                    .unwrap_or(0);
            }
        }
    }
    (vmrss, vmhwm)
}

fn parse_doc(bytes: Vec<u8>) -> Result<CoreDocument, String> {
    let session = CoreSession::new("measure").map_err(|e| format!("session new: {e}"))?;
    let res = session
        .parse_blocking(bytes, None, true)
        .map_err(|e| format!("parse: {e}"))?;
    session.close().map_err(|e| format!("session close: {e}"))?;
    res.document
        .ok_or_else(|| "no document published".to_string())
}

pub fn run(args: &[String]) -> Result<(), String> {
    if args.is_empty() {
        return Err(
            "Usage: markdown-linux --measure <launch|window-launch|window-launch-trace|relaunch-prepare|window-relaunch|window-relaunch-trace|jump-frame|jump-verified|interaction|repeated=N|refresh=N> [document-path]"
                .to_string(),
        );
    }

    let mode = &args[0];
    let doc_path = if args.len() > 1 {
        Some(Path::new(&args[1]))
    } else {
        None
    };

    if mode == "launch" {
        run_launch(doc_path)
    } else if let Some(count_str) = mode.strip_prefix("repeated=") {
        let count: usize = count_str.parse().map_err(|_| "invalid repeated count")?;
        run_repeated(doc_path, count)
    } else if let Some(count_str) = mode.strip_prefix("refresh=") {
        let count: usize = count_str.parse().map_err(|_| "invalid refresh count")?;
        run_refresh(doc_path, count)
    } else if mode == "interaction" {
        run_interaction(doc_path)
    } else if mode == "window-launch" {
        run_window_launch(doc_path, false, false)
    } else if mode == "window-launch-trace" {
        run_window_launch(doc_path, true, false)
    } else if mode == "relaunch-prepare" {
        run_relaunch_prepare(doc_path)
    } else if mode == "window-relaunch" {
        run_window_launch(doc_path, false, true)
    } else if mode == "window-relaunch-trace" {
        run_window_launch(doc_path, true, true)
    } else if mode == "jump-verified" {
        run_jump_verified(doc_path)
    } else if mode == "jump-frame" {
        run_jump_frame(doc_path)
    } else {
        Err(format!("unknown measure mode: {mode}"))
    }
}

fn run_launch(doc_path: Option<&Path>) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for launch")?;
    let start_total = Instant::now();

    let bytes = std::fs::read(doc_path).map_err(|e| format!("read file: {e}"))?;
    let read_ms = start_total.elapsed().as_secs_f64() * 1000.0;

    let parse_start = Instant::now();
    let doc = parse_doc(bytes.clone())?;
    let parse_ms = parse_start.elapsed().as_secs_f64() * 1000.0;

    let plan_start = Instant::now();
    let plan = RenderPlan::build(&doc, || false).map_err(|e| format!("build plan: {e:?}"))?;
    let plan_ms = plan_start.elapsed().as_secs_f64() * 1000.0;

    let pipeline_ms = start_total.elapsed().as_secs_f64() * 1000.0;
    let (working_set_kib, peak_rss_kib) = get_rss_kib();

    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();

    let target_report = pipeline_target_report(doc_path, bytes.len());

    println!(
        "{{\n  \"mode\": \"launch\",\n  \"document\": \"{file_name}\",\n  \"source_bytes\": {},\n  \"nodes\": {},\n  \"fragments\": {},\n  \"read_ms\": {:.2},\n  \"parse_ms\": {:.2},\n  \"plan_ms\": {:.2},\n  \"pipeline_ms\": {:.2},\n  \"peak_rss_kib\": {peak_rss_kib},\n  \"working_set_kib\": {working_set_kib},\n  {target_report}\n}}",
        bytes.len(),
        doc.nodes.len(),
        plan.fragments.len(),
        read_ms,
        parse_ms,
        plan_ms,
        pipeline_ms,
    );

    Ok(())
}

fn run_repeated(doc_path: Option<&Path>, count: usize) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for repeated")?;
    let bytes = std::fs::read(doc_path).map_err(|e| format!("read file: {e}"))?;

    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();

    let (baseline_rss, _) = get_rss_kib();
    let baseline_rss_mib = (baseline_rss as f64) / 1024.0;

    let mut loads_json = Vec::new();
    for i in 1..=count {
        let start = Instant::now();
        let doc = parse_doc(bytes.clone())?;
        let _plan = RenderPlan::build(&doc, || false).map_err(|e| format!("build plan: {e:?}"))?;
        let elapsed_ms = start.elapsed().as_secs_f64() * 1000.0;

        let (before_trim, _) = get_rss_kib();
        unsafe {
            malloc_trim(0);
        }
        let (after_trim, _) = get_rss_kib();

        let retained_rss_mib = (before_trim as f64) / 1024.0;
        let trimmed_rss_mib = (after_trim as f64) / 1024.0;

        loads_json.push(format!(
            "{{\"load\": {i}, \"elapsed_ms\": {:.2}, \"retained_rss_mib\": {:.2}, \"trimmed_rss_mib\": {:.2}}}",
            elapsed_ms, retained_rss_mib, trimmed_rss_mib
        ));
    }

    let (final_rss, _) = get_rss_kib();
    let final_rss_mib = (final_rss as f64) / 1024.0;

    println!(
        "{{\n  \"mode\": \"repeated\",\n  \"document\": \"{file_name}\",\n  \"loads\": {count},\n  \"baseline_rss_mib\": {:.2},\n  \"final_rss_mib\": {:.2},\n  \"loads_data\": [\n    {}\n  ]\n}}",
        baseline_rss_mib,
        final_rss_mib,
        loads_json.join(",\n    ")
    );

    Ok(())
}

fn run_interaction(doc_path: Option<&Path>) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for interaction")?;
    let bytes = std::fs::read(doc_path).map_err(|e| format!("read file: {e}"))?;

    let doc = parse_doc(bytes.clone())?;
    let plan = RenderPlan::build(&doc, || false).map_err(|e| format!("build plan: {e:?}"))?;

    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();

    // 1. Off-screen jump timing (outline resolution to middle, last, first)
    let mut jump_times = Vec::new();
    if !plan.outline.is_empty() {
        let targets = [plan.outline.len() / 2, plan.outline.len() - 1, 0];
        for t in targets {
            let target_frag = plan.outline[t].fragment as usize;
            let sw = Instant::now();
            let frag = &plan.fragments[target_frag];
            let _ = frag.text();
            jump_times.push(sw.elapsed().as_secs_f64() * 1000.0);
        }
    }

    // 2. Select All and copy slicing
    let last_frag = plan.fragments.len().saturating_sub(1);
    let last_len = plan
        .fragments
        .get(last_frag)
        .map_or(0, |f| f.text().chars().count());

    let copy_start = Instant::now();
    let start_pos = DocumentPosition::new(0, 0);
    let end_pos = DocumentPosition::new(last_frag, last_len);
    let text = plan.text_between(start_pos, end_pos);
    let source_opt = plan.source_between(start_pos, end_pos, &doc);
    let source_bytes = source_opt.unwrap_or(text.as_bytes());
    let copy_slice_ms = copy_start.elapsed().as_secs_f64() * 1000.0;

    // 3. Clipboard setting (if GTK display is available)
    let clip_start = Instant::now();
    let mut clipboard_skipped = false;
    let clip_ok = if gtk::init().is_ok()
        && let Some(display) = gdk::Display::default()
    {
        let provider = gdk::ContentProvider::new_union(&[
            gdk::ContentProvider::for_value(&text.to_value()),
            gdk::ContentProvider::for_bytes("text/markdown", &glib::Bytes::from(source_bytes)),
        ]);
        display.clipboard().set_content(Some(&provider)).is_ok()
    } else {
        clipboard_skipped = true;
        false
    };
    let clip_write_ms = clip_start.elapsed().as_secs_f64() * 1000.0;

    // Verify copy accuracy
    let source_matches = source_bytes == bytes.as_slice();
    let text_not_empty = !text.is_empty();
    let copy_verified = source_matches && text_not_empty && (clip_ok || clipboard_skipped);

    let max_jump = jump_times.iter().copied().fold(0.0f64, f64::max);

    let jump_times_str = jump_times
        .iter()
        .map(|t| format!("{t:.2}"))
        .collect::<Vec<_>>()
        .join(", ");

    println!(
        "{{\n  \"mode\": \"interaction\",\n  \"document\": \"{file_name}\",\n  \"jump_targets\": {},\n  \"outline_resolve_times_ms\": [{jump_times_str}],\n  \"outline_resolve_max_ms\": {:.2},\n  \"copy_slice_ms\": {:.2},\n  \"clip_write_ms\": {:.2},\n  \"copy_source_bytes\": {},\n  \"copy_text_chars\": {},\n  \"clip_ok\": {clip_ok},\n  \"clipboard_skipped\": {clipboard_skipped},\n  \"copy_verified\": {copy_verified}\n}}",
        jump_times.len(),
        max_jump,
        copy_slice_ms,
        clip_write_ms,
        source_bytes.len(),
        text.chars().count(),
    );

    Ok(())
}

fn run_refresh(doc_path: Option<&Path>, count: usize) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for refresh")?;
    let original = std::fs::read(doc_path).map_err(|e| format!("read file: {e}"))?;

    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();

    let max_len = original.len().saturating_sub(64);
    let mut cut = original.len();
    for i in (0..=max_len).rev() {
        if original.get(i) == Some(&b'\n') {
            cut = i;
            break;
        }
    }

    let prefix = b"Refreshed from outside.\n\n";
    let mut edited = Vec::with_capacity(prefix.len() + cut);
    edited.extend_from_slice(prefix);
    edited.extend_from_slice(&original[..cut]);

    struct RestoreGuard<'a> {
        path: &'a Path,
        original: &'a [u8],
    }
    impl<'a> Drop for RestoreGuard<'a> {
        fn drop(&mut self) {
            let _ = std::fs::write(self.path, self.original);
        }
    }
    let _guard = RestoreGuard {
        path: doc_path,
        original: &original,
    };

    let session = CoreSession::new("measure-refresh").map_err(|e| format!("session new: {e}"))?;
    let initial_res = session
        .parse_blocking(original.clone(), None, true)
        .map_err(|e| format!("initial parse: {e}"))?;
    let initial_doc = initial_res
        .document
        .ok_or_else(|| "initial parse returned no document".to_string())?;
    let initial_plan = RenderPlan::build(&initial_doc, || false)
        .map_err(|e| format!("initial build plan: {e:?}"))?;

    if initial_plan.outline.is_empty() {
        return Err("document has no headings".to_string());
    }

    let middle_heading = initial_plan.outline.len() / 2;
    let expected_title = initial_plan.outline[middle_heading].title.clone();
    let middle_frag = initial_plan.outline[middle_heading].fragment as usize;
    let middle_offset =
        initial_plan.source_offset_at(DocumentPosition::new(middle_frag, 0), &initial_doc);
    let initial_anchor = initial_doc
        .anchor_at(middle_offset)
        .map_err(|e| format!("failed to anchor middle heading: {e:?}"))?;

    let (baseline_rss, _) = get_rss_kib();
    let baseline_rss_mib = (baseline_rss as f64) / 1024.0;

    let mut results = Vec::new();
    for iteration in 1..=count {
        let bytes_to_write = if iteration % 2 == 1 {
            &edited
        } else {
            &original
        };
        let sw = Instant::now();
        std::fs::write(doc_path, bytes_to_write).map_err(|e| format!("write file: {e}"))?;

        let read_bytes = std::fs::read(doc_path).map_err(|e| format!("read file: {e}"))?;
        let parse_res = session
            .parse_blocking(read_bytes, None, false)
            .map_err(|e| format!("refresh parse: {e}"))?;
        let new_doc = parse_res
            .document
            .ok_or_else(|| "refresh parse returned no document".to_string())?;
        let new_plan = RenderPlan::build(&new_doc, || false)
            .map_err(|e| format!("refresh build plan: {e:?}"))?;
        let refresh_ms = sw.elapsed().as_secs_f64() * 1000.0;

        let top_res = new_doc
            .resolve_anchor(&initial_anchor)
            .map_err(|e| format!("resolve anchor: {e:?}"))?;
        let restored_pos =
            top_res.map(|r| new_plan.position_at_source_offset(r.source_offset, &new_doc));
        let kept_place = if let Some(pos) = restored_pos {
            pos.fragment_index < new_plan.fragments.len()
                && (new_plan.fragments[pos.fragment_index]
                    .text()
                    .contains(&expected_title)
                    || new_plan.outline.iter().any(|o| {
                        o.title == expected_title
                            && (o.fragment as isize - pos.fragment_index as isize).abs() <= 1
                    }))
        } else {
            false
        };

        unsafe {
            malloc_trim(0);
        }
        let (current_rss, _) = get_rss_kib();
        let current_rss_mib = (current_rss as f64) / 1024.0;

        results.push(format!(
            "{{\"iteration\": {iteration}, \"refresh_ms\": {:.2}, \"kept_place\": {kept_place}, \"baseline_footprint_mib\": {:.2}, \"footprint_mib\": {:.2}}}",
            refresh_ms, baseline_rss_mib, current_rss_mib
        ));
    }

    session.close().map_err(|e| format!("session close: {e}"))?;

    println!(
        "{{\n  \"mode\": \"refresh\",\n  \"document\": \"{file_name}\",\n  \"refreshes\": {count},\n  \"baseline_footprint_mib\": {:.2},\n  \"refreshes_data\": [\n    {}\n  ]\n}}",
        baseline_rss_mib,
        results.join(",\n    ")
    );

    Ok(())
}

thread_local! {
    static CONTENT_OBSERVATION: std::cell::Cell<Option<(usize, usize, bool)>> = const { std::cell::Cell::new(None) };
}

fn verified_content_observation(
    observation: Option<(usize, usize, bool)>,
) -> Result<(usize, usize, bool), String> {
    match observation {
        Some((bound, visible, true)) if bound >= visible && visible > 0 => {
            Ok((bound, visible, true))
        }
        _ => Err("window-launch-trace frame has no verified matching viewport text".into()),
    }
}

/// Write a restoration store whose saved position sits mid-document with a
/// one-fragment selection, for `window-relaunch` (LNX-003F). Untimed; the
/// store goes to `MARKDOWN_RESTORATION_PATH` when set.
fn run_relaunch_prepare(doc_path: Option<&Path>) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for relaunch-prepare")?;
    let canonical = std::fs::canonicalize(doc_path).map_err(|e| format!("canonicalize: {e}"))?;
    let bytes = std::fs::read(&canonical).map_err(|e| format!("read: {e}"))?;
    let document = parse_doc(bytes)?;
    let plan = RenderPlan::build(&document, || false).map_err(|e| format!("plan: {e:?}"))?;
    if plan.fragments.len() < 2 {
        return Err("relaunch-prepare needs at least two fragments".into());
    }
    let fragment = plan.fragments.len() / 2;
    let anchor = |pos: DocumentPosition| {
        document
            .anchor_at(plan.source_offset_at(pos, &document))
            .map_err(|e| format!("anchor: {e}"))
    };
    let top = anchor(DocumentPosition::new(fragment, 0))?;
    let end = anchor(DocumentPosition::new(fragment + 1, 0))?;
    let saved = markdown_linux::restoration::SavedPosition {
        top: top.clone(),
        selection_start: top,
        selection_end: Some(end),
    };
    let state = markdown_linux::restoration::WindowRestorationState::from_saved_position(
        canonical.to_string_lossy().to_string(),
        Some(&saved),
        1.0,
        true,
    );
    markdown_linux::restoration::save(&[state]);
    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();
    println!(
        "{{\n  \"mode\": \"relaunch-prepare\",\n  \"document\": \"{file_name}\",\n  \"saved_top_fragment\": {fragment},\n  \"fragments\": {}\n}}",
        plan.fragments.len()
    );
    Ok(())
}

thread_local! {
    static RESTORE_OBSERVATION: std::cell::RefCell<Option<Result<(usize, usize), String>>> =
        const { std::cell::RefCell::new(None) };
}

/// At the first after-paint, compare the reader's top fragment and selection
/// with the saved anchors resolved against the shown document. Runs after the
/// timed milestone, so its own anchor resolution is not measured.
fn observe_restored_position(
    win: &gtk::ApplicationWindow,
    saved: &markdown_linux::restoration::SavedPosition,
) -> Result<(usize, usize), String> {
    let reader = crate::files::reader(win).ok_or("reader missing")?;
    let document = reader.document().ok_or("document missing")?;
    let plan = reader.plan().ok_or("plan missing")?;
    let position = |anchor: &[u8]| {
        document
            .resolve_anchor(anchor)
            .ok()
            .flatten()
            .map(|res| plan.position_at_source_offset(res.source_offset, &document))
            .ok_or_else(|| "saved anchor did not resolve".to_string())
    };
    let expected = position(&saved.top)?.fragment_index;
    let shown = reader
        .first_visible_fragment()
        .ok_or("no visible fragment at first paint")? as usize;
    // Same tolerance as the relaunch check: the top row may be partly scrolled.
    if shown.abs_diff(expected) > 2 {
        return Err(format!(
            "first paint shows fragment {shown}, saved top is {expected}"
        ));
    }
    let end = saved
        .selection_end
        .as_deref()
        .ok_or("saved selection missing")?;
    let selection = reader.selection().ok_or("no selection at first paint")?;
    if selection.start() != position(&saved.selection_start)? || selection.end() != position(end)? {
        return Err("first paint selection differs from the saved selection".into());
    }
    Ok((shown, expected))
}

fn run_window_launch(doc_path: Option<&Path>, trace: bool, relaunch: bool) -> Result<(), String> {
    use markdown_linux::launch_trace;
    if trace {
        launch_trace::enable();
    }
    let doc_path = doc_path.ok_or("document path required for window-launch")?;
    let canonical = std::fs::canonicalize(doc_path).map_err(|e| format!("canonicalize: {e}"))?;
    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();
    // Read the prepared store before timing, then keep later saves in memory
    // so repeated runs restore the same position.
    let restored = if relaunch {
        let state = markdown_linux::restoration::load()
            .into_iter()
            .find(|state| std::fs::canonicalize(&state.file_path).ok() == Some(canonical.clone()))
            .ok_or("no prepared restoration state for this document; run relaunch-prepare")?;
        let saved = state
            .to_saved_position()
            .filter(|saved| saved.selection_end.is_some())
            .ok_or("prepared restoration state has no saved selection")?;
        unsafe { std::env::set_var("MARKDOWN_RESTORATION_IN_MEMORY", "1") };
        Some((state, saved))
    } else {
        None
    };
    let start = Instant::now();
    let app = gtk::Application::builder()
        .application_id(crate::APP_ID)
        .flags(gtk::gio::ApplicationFlags::NON_UNIQUE)
        .build();
    let presented_ms = std::rc::Rc::new(std::cell::Cell::new(None::<f64>));
    let presented_out = presented_ms.clone();
    app.connect_startup(crate::install_commands);
    app.connect_activate(move |app| {
        launch_trace::mark("activated");
        let win = crate::new_window(app);
        launch_trace::mark("open_requested");
        match &restored {
            Some((state, _)) => crate::files::open_restored_state(&win, state),
            None => crate::files::open_for_smoke(&win, &gtk::gio::File::for_path(&canonical)),
        }
        let saved = restored.as_ref().map(|(_, saved)| saved.clone());
        let app_weak = app.downgrade();
        let win_weak = win.downgrade();
        let presented = presented_ms.clone();
        let paint_hooked = std::rc::Rc::new(std::cell::Cell::new(false));
        glib::timeout_add_local(std::time::Duration::from_millis(2), move || {
            let Some(win) = win_weak.upgrade() else {
                return glib::ControlFlow::Break;
            };
            if crate::files::source(&win).is_some()
                && !paint_hooked.get()
                && let Some(clock) = win.frame_clock()
            {
                launch_trace::mark("frame_hooked");
                paint_hooked.set(true);
                let app_w = app_weak.clone();
                let p = presented.clone();
                let handler = std::rc::Rc::new(std::cell::RefCell::new(None));
                let handler_ref = handler.clone();
                let observed_win = win.downgrade();
                let saved = saved.clone();
                let id = clock.connect_after_paint(move |c| {
                    if p.get().is_none() {
                        p.set(Some(monotonic_seconds()));
                        launch_trace::mark("after_paint");
                        if let (Some(saved), Some(win)) = (&saved, observed_win.upgrade()) {
                            let observation = observe_restored_position(&win, saved);
                            RESTORE_OBSERVATION.with(|slot| *slot.borrow_mut() = Some(observation));
                        }
                        if trace && let Some(win) = observed_win.upgrade() {
                            CONTENT_OBSERVATION.with(|slot| {
                                slot.set(
                                    crate::files::reader(&win)
                                        .map(|reader| reader.content_observation()),
                                )
                            });
                        }
                        if let Some(id) = handler_ref.borrow_mut().take() {
                            c.disconnect(id);
                        }
                        if let Some(app) = app_w.upgrade() {
                            app.quit();
                        }
                    }
                });
                *handler.borrow_mut() = Some(id);
                win.queue_draw();
                return glib::ControlFlow::Break;
            }
            if start.elapsed().as_secs() > 15 {
                if let Some(app) = app_weak.upgrade() {
                    app.quit();
                }
                return glib::ControlFlow::Break;
            }
            glib::ControlFlow::Continue
        });
    });
    let args: [&str; 1] = ["markdown-linux"];
    app.run_with_args(&args);
    let after_paint_s = presented_out
        .get()
        .ok_or_else(|| "window-launch timed out waiting for frame paint".to_string())?;
    let (_, peak_rss_kib) = get_rss_kib();
    let trace_fields = if trace {
        let stages = launch_trace::intervals()?
            .iter()
            .map(|(name, ms)| format!("\"{name}\": {ms:.6}"))
            .collect::<Vec<_>>()
            .join(", ");
        let (bound, visible, faithful) =
            verified_content_observation(CONTENT_OBSERVATION.with(|slot| slot.get()))?;
        format!(
            ",\n  \"trace_stage_ms\": {{{stages}}},\n  \"bound_text_rows\": {bound},\n  \"visible_text_rows\": {visible},\n  \"visible_text_matches_plan\": {faithful}"
        )
    } else {
        String::new()
    };
    let restore_fields = if relaunch {
        let (shown, expected) = RESTORE_OBSERVATION
            .with(|slot| slot.borrow_mut().take())
            .unwrap_or_else(|| Err("restored position was not observed".into()))?;
        format!(
            ",\n  \"restored_top_fragment\": {shown},\n  \"saved_top_fragment\": {expected},\n  \"restored_selection_matches\": true"
        )
    } else {
        String::new()
    };
    let mode = match (relaunch, trace) {
        (false, false) => "window-launch",
        (false, true) => "window-launch-trace",
        (true, false) => "window-relaunch",
        (true, true) => "window-relaunch-trace",
    };
    let metric_kind = if relaunch {
        "relaunch_frame_proxy"
    } else {
        "launch_frame_proxy"
    };
    println!(
        "{{\n  \"mode\": \"{mode}\",\n  \"metric_kind\": \"{metric_kind}\",\n  \"meets_target\": null,\n  \"target_note\": \"GTK after-paint after source publication; content realization and compositor presentation unverified; cache treatment is controlled by the caller.\",\n  \"document\": \"{file_name}\",\n  \"after_paint_monotonic_s\": {:.6},\n  \"in_process_ms\": {:.2},\n  \"peak_rss_kib\": {peak_rss_kib}{trace_fields}{restore_fields}\n}}",
        after_paint_s,
        start.elapsed().as_secs_f64() * 1000.0,
    );
    Ok(())
}

fn run_jump_frame(doc_path: Option<&Path>) -> Result<(), String> {
    let doc_path = doc_path.ok_or("document path required for jump-frame")?;
    let canonical = std::fs::canonicalize(doc_path).map_err(|e| format!("canonicalize: {e}"))?;
    let file_name = doc_path
        .file_name()
        .map(|s| escape_json(&s.to_string_lossy()))
        .unwrap_or_default();
    let app = gtk::Application::builder()
        .application_id(crate::APP_ID)
        .flags(gtk::gio::ApplicationFlags::NON_UNIQUE)
        .build();
    let jump_ms = std::rc::Rc::new(std::cell::Cell::new(None::<f64>));
    let jump_out = jump_ms.clone();
    app.connect_startup(crate::install_commands);
    app.connect_activate(move |app| {
        let win = crate::new_window(app);
        crate::files::open_for_smoke(&win, &gtk::gio::File::for_path(&canonical));
        let app_weak = app.downgrade();
        let win_weak = win.downgrade();
        let jump_ms = jump_ms.clone();
        let jumped = std::rc::Rc::new(std::cell::Cell::new(false));
        let start = Instant::now();
        glib::timeout_add_local(std::time::Duration::from_millis(5), move || {
            let Some(win) = win_weak.upgrade() else {
                return glib::ControlFlow::Break;
            };
            let count = crate::files::outline_count(&win);
            if count > 0
                && !jumped.get()
                && let Some(clock) = win.frame_clock()
            {
                jumped.set(true);
                let jump_start = Instant::now();
                crate::files::activate_outline_for_smoke(&win, (count - 1) as u32);
                let app_w = app_weak.clone();
                let j = jump_ms.clone();
                let handler = std::rc::Rc::new(std::cell::RefCell::new(None));
                let handler_ref = handler.clone();
                let id = clock.connect_after_paint(move |c| {
                    if j.get().is_none() {
                        j.set(Some(jump_start.elapsed().as_secs_f64() * 1000.0));
                        if let Some(id) = handler_ref.borrow_mut().take() {
                            c.disconnect(id);
                        }
                        if let Some(app) = app_w.upgrade() {
                            app.quit();
                        }
                    }
                });
                *handler.borrow_mut() = Some(id);
                win.queue_draw();
                return glib::ControlFlow::Break;
            }
            if start.elapsed().as_secs() > 15 {
                if let Some(app) = app_weak.upgrade() {
                    app.quit();
                }
                return glib::ControlFlow::Break;
            }
            glib::ControlFlow::Continue
        });
    });
    let args: [&str; 1] = ["markdown-linux"];
    app.run_with_args(&args);
    let ms = jump_out
        .get()
        .ok_or_else(|| "jump-frame timed out waiting for frame paint".to_string())?;
    println!(
        "{{\n  \"mode\": \"jump-frame\",\n  \"metric_kind\": \"outline_activation_frame_proxy\",\n  \"meets_target\": null,\n  \"target_note\": \"Last outline activation to GTK after-paint; off-screen destination and visibility unverified.\",\n  \"document\": \"{file_name}\",\n  \"jump_frame_ms\": {:.2}\n}}",
        ms
    );
    Ok(())
}

// None/off-screen observations must precede activation. A bound mismatched row
// is a hard failure; an unbound or not-yet-visible destination needs more frames.
fn jump_destination_ready(observation: Option<(bool, bool)>) -> Result<bool, String> {
    match observation {
        Some((_, false)) => Err("jump-verified target text mismatches plan".into()),
        Some((true, true)) => Ok(true),
        _ => Ok(false),
    }
}

struct VerifiedJumpRow {
    ms: f64,
    bound: usize,
    visible: usize,
    target: u32,
    paragraph: u32,
}

fn distant_long_line(plan: &RenderPlan, target: u32) -> bool {
    let paragraph = target as usize + 1;
    target > 0
        && plan
            .fragments
            .get(paragraph)
            .is_some_and(|first| first.starts_block)
        && plan
            .fragments
            .iter()
            .skip(paragraph)
            .enumerate()
            .take_while(|(offset, fragment)| *offset == 0 || !fragment.starts_block)
            .map(|(_, fragment)| fragment.text().chars().count())
            .sum::<usize>()
            >= 100_000
}

fn run_jump_verified(doc_path: Option<&Path>) -> Result<(), String> {
    use std::{cell::RefCell, rc::Rc};
    let path = doc_path.ok_or("document path required for jump-verified")?;
    let canonical = std::fs::canonicalize(path).map_err(|e| format!("canonicalize: {e}"))?;
    let app = gtk::Application::builder()
        .application_id(crate::APP_ID)
        .flags(gtk::gio::ApplicationFlags::NON_UNIQUE)
        .build();
    let outcome = Rc::new(RefCell::new(None::<Result<VerifiedJumpRow, String>>));
    let result = outcome.clone();
    app.connect_startup(crate::install_commands);
    app.connect_activate(move |app| {
        let win = crate::new_window(app);
        crate::files::open_for_smoke(&win, &gtk::gio::File::for_path(&canonical));
        let started = Instant::now();
        let hook = Rc::new(std::cell::Cell::new(false));
        let app_w = app.downgrade();
        let win_w = win.downgrade();
        let outcome = outcome.clone();
        // This timer remains live after connecting after-paint, so absent paints
        // and never-realized targets cannot strand the process indefinitely.
        glib::timeout_add_local(std::time::Duration::from_millis(5), move || {
            let Some(app) = app_w.upgrade() else { return glib::ControlFlow::Break; };
            if outcome.borrow().is_some() {
                app.quit();
                return glib::ControlFlow::Break;
            }
            if started.elapsed() >= std::time::Duration::from_secs(15) {
                *outcome.borrow_mut() = Some(Err("jump-verified timed out waiting for verified destination".into()));
                app.quit();
                return glib::ControlFlow::Break;
            }
            let Some(win) = win_w.upgrade() else { return glib::ControlFlow::Break; };
            if !hook.get() && crate::files::source(&win).is_some()
                && let Some(clock) = win.frame_clock()
            {
                hook.set(true);
                let win_w = win.downgrade();
                let outcome = outcome.clone();
                let handler = Rc::new(RefCell::new(None));
                let handler_ref = handler.clone();
                let phase = Rc::new(RefCell::new(None));
                let id = clock.connect_after_paint(move |clock| {
                    let painted_at = Instant::now();
                    let Some(win) = win_w.upgrade() else { return; };
                    if outcome.borrow().is_some() {
                        if let Some(id) = handler_ref.borrow_mut().take() { clock.disconnect(id); }
                        return;
                    }
                    let check = (|| -> Result<Option<VerifiedJumpRow>, String> {
                        if painted_at.duration_since(started) >= std::time::Duration::from_secs(15) {
                            return Err("jump-verified timed out waiting for verified destination".into());
                        }
                        let reader = crate::files::reader(&win).ok_or("jump-verified missing reader")?;
                        if let Some((jump_start, bound, visible, target, paragraph, selection)) = *phase.borrow() {
                            let heading_ready = jump_destination_ready(reader.fragment_observation(target))?;
                            let paragraph_ready = jump_destination_ready(reader.fragment_observation(paragraph))?;
                            if !heading_ready || !paragraph_ready { return Ok(None); }
                            if reader.selection() != selection { return Err("jump-verified selection changed".into()); }
                            return Ok(Some(VerifiedJumpRow { ms: painted_at.duration_since(jump_start).as_secs_f64() * 1000.0,
                                            bound, visible, target, paragraph }));
                        }
                        let (bound, visible, faithful) = reader.content_observation();
                        if visible == 0 { return Ok(None); }
                        verified_content_observation(Some((bound, visible, faithful)))?;
                        let plan = reader.plan().ok_or("jump-verified missing plan")?;
                        if plan.outline.len() < 2 { return Err("jump-verified requires two outline entries".into()); }
                        let target = plan.outline.last().unwrap().fragment;
                        let paragraph = target + 1;
                        if !distant_long_line(&plan, target) {
                            return Err("jump-verified missing distant long-line destination".into());
                        }
                        for index in [target, paragraph] {
                            if jump_destination_ready(reader.fragment_observation(index))? {
                                return Err("jump-verified destination was already visible; no off-screen movement".into());
                            }
                        }
                        let selection = reader.selection();
                        let jump_start = Instant::now();
                        *phase.borrow_mut() = Some((jump_start, bound, visible, target, paragraph, selection));
                        crate::files::activate_outline_for_smoke(&win, (plan.outline.len() - 1) as u32);
                        Ok(None)
                    })();
                    match check {
                        Ok(None) => win.queue_draw(),
                        Ok(Some(row)) => *outcome.borrow_mut() = Some(Ok(row)),
                        Err(error) => *outcome.borrow_mut() = Some(Err(error)),
                    }
                    if outcome.borrow().is_some()
                        && let Some(id) = handler_ref.borrow_mut().take() { clock.disconnect(id); }
                });
                *handler.borrow_mut() = Some(id);
                win.queue_draw();
            }
            glib::ControlFlow::Continue
        });
    });
    app.run_with_args(&["markdown-linux"]);
    let VerifiedJumpRow {
        ms,
        bound,
        visible,
        target,
        paragraph,
    } = result
        .borrow_mut()
        .take()
        .ok_or("jump-verified exited without verified destination")??;
    println!(
        "{{\"mode\":\"jump-verified\",\"metric_kind\":\"verified_offscreen_long_line_frame_proxy\",\"d016_profile\":null,\"meets_target\":null,\"reference_jump_target_ms\":150,\"jump_verified_ms\":{ms:.6},\"initial_bound_text_rows\":{bound},\"initial_visible_text_rows\":{visible},\"initial_text_matches_plan\":true,\"target_fragment\":{target},\"long_line_fragment\":{paragraph},\"target_before_visible\":false,\"long_line_before_visible\":false,\"target_after_visible\":true,\"long_line_after_visible\":true,\"target_text_matches_plan\":true,\"long_line_text_matches_plan\":true,\"selection_preserved\":true,\"target_note\":\"Outline activation through GTK after-paint with mapped matching destination text; compositor presentation unverified. Derived fixture is not a D-016 profile.\"}}"
    );
    Ok(())
}

#[cfg(test)]
mod reporting_tests {
    use super::*;

    #[test]
    fn jump_recognizes_long_paragraph_across_capped_fragments() {
        let source = format!(
            "# Initial\n\nfirst\n\n## Distant\n\n{}\n",
            "y".repeat(131_071)
        );
        let document = parse_doc(source.into_bytes()).unwrap();
        let plan = RenderPlan::build(&document, || false).unwrap();
        let target = plan.outline.last().unwrap().fragment;
        assert!(plan.fragments[target as usize + 1].text().len() < 100_000);
        assert!(distant_long_line(&plan, target));
        assert!(!distant_long_line(&plan, 0));
        assert!(!distant_long_line(&plan, plan.fragments.len() as u32));
    }

    #[test]
    fn jump_waits_for_mapped_faithful_target_and_rejects_mismatch() {
        assert!(!jump_destination_ready(None).unwrap());
        assert!(!jump_destination_ready(Some((false, true))).unwrap());
        assert!(jump_destination_ready(Some((true, true))).unwrap());
        assert!(jump_destination_ready(Some((true, false))).is_err());
        assert!(jump_destination_ready(Some((false, false))).is_err());
    }

    #[test]
    fn trace_rejects_missing_empty_or_mismatched_content() {
        for observation in [
            None,
            Some((0, 0, false)),
            Some((205, 0, true)),
            Some((205, 17, false)),
            Some((0, 17, true)),
        ] {
            assert!(verified_content_observation(observation).is_err());
        }
        assert_eq!(
            verified_content_observation(Some((205, 17, true))).unwrap(),
            (205, 17, true)
        );
    }

    #[test]
    fn accepted_profiles_include_five_mib_prose() {
        for (name, bytes) in [
            ("prose-1mib", 1_048_576),
            ("prose-5mib", 5_242_880),
            ("long-lines-1mib", 1_048_576),
        ] {
            let file = format!("{name}.md");
            let path = Path::new(&file);
            assert_eq!(d016_profile(path, bytes), Some(name));
            assert_eq!(d016_profile(path, bytes - 1), None);
            let report = pipeline_target_report(path, bytes);
            assert!(report.contains("\"meets_target\": null"));
            assert!(report.contains("\"target_ms\": null"));
            assert!(report.contains("No warm or cold launch verdict"));
        }
        assert_eq!(d016_profile(Path::new("arbitrary.md"), 1024), None);
    }
}
