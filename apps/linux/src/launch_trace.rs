//! Opt-in, single-load development trace. Stores timing values only.
//! Consecutive milestones partition wall time along the publication path;
//! they are not CPU costs (GTK startup can overlap worker execution).
use std::sync::{
    Mutex, OnceLock,
    atomic::{AtomicBool, Ordering},
};
use std::time::Instant;

static ENABLED: AtomicBool = AtomicBool::new(false);
static TRACE: OnceLock<Mutex<Vec<(&'static str, Instant)>>> = OnceLock::new();

/// Enable only in the dedicated window-launch-trace probe, before opening a file.
pub fn enable() {
    TRACE.get_or_init(Default::default).lock().unwrap().clear();
    ENABLED.store(true, Ordering::Relaxed);
    mark("probe_start");
}

pub fn mark(name: &'static str) {
    if ENABLED.load(Ordering::Relaxed) {
        let mut events = TRACE.get().unwrap().lock().unwrap();
        // One process, one document. Ignore subsequent generations.
        if !events.iter().any(|(key, _)| *key == name) {
            events.push((name, Instant::now()));
        }
    }
}

/// Snapshot after the measured callback; no formatting on the critical path.
/// Reports only the pre-frame milestones; post-frame marks are validated, not timed.
pub fn intervals() -> Result<Vec<(&'static str, f64)>, String> {
    let events = TRACE.get().unwrap().lock().unwrap();
    validate(&events)?;
    Ok(events[..MILESTONES.len()]
        .windows(2)
        .map(|pair| (pair[1].0, (pair[1].1 - pair[0].1).as_secs_f64() * 1000.0))
        .collect())
}

const MILESTONES: &[&str] = &[
    "probe_start",
    "activated",
    "open_requested",
    "worker_read_started",
    "read_finished",
    "core_callback",
    "plan_finished",
    "ui_polled",
    "reader_install_started",
    "reader_install_finished",
    "load_ui_finished",
    "load_handled",
    "frame_hooked",
    "after_paint",
];

/// Restoration capture waits for the off-thread anchor index (LNX-003E), so it
/// may only follow the frame (deferred or shutdown save), or be absent.
const POST_FRAME: &[&str] = &[
    "restoration_position_started",
    "restoration_position_finished",
];

fn validate(events: &[(&str, Instant)]) -> Result<(), String> {
    let (pre, post) = events.split_at(events.len().min(MILESTONES.len()));
    if !pre.iter().map(|e| e.0).eq(MILESTONES.iter().copied()) {
        return Err("launch trace missing or out-of-order milestones".into());
    }
    if post.iter().any(|e| !POST_FRAME.contains(&e.0)) {
        return Err("launch trace has unexpected milestones after the frame".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn incomplete_or_reordered_trace_cannot_be_reported_as_complete() {
        let now = Instant::now();
        let mut events: Vec<_> = MILESTONES.iter().map(|name| (*name, now)).collect();
        assert!(validate(&events).is_ok());
        events.swap(4, 5);
        assert!(validate(&events).is_err());
        events.swap(4, 5);
        events.pop();
        assert!(validate(&events).is_err());
    }

    #[test]
    fn restoration_capture_is_accepted_only_after_the_frame() {
        let now = Instant::now();
        let mut events: Vec<_> = MILESTONES.iter().map(|name| (*name, now)).collect();
        events.extend(POST_FRAME.iter().map(|name| (*name, now)));
        assert!(validate(&events).is_ok());
        // Capture before the frame (the pre-LNX-003E order) is rejected.
        let handled = events.iter().position(|e| e.0 == "load_handled").unwrap();
        let mut early: Vec<_> = MILESTONES.iter().map(|name| (*name, now)).collect();
        for (offset, name) in POST_FRAME.iter().enumerate() {
            early.insert(handled + offset, (*name, now));
        }
        assert!(validate(&early).is_err());
        events.push(("ui_polled", now));
        assert!(validate(&events).is_err());
    }
}
