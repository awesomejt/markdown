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
pub fn intervals() -> Result<Vec<(&'static str, f64)>, String> {
    let events = TRACE.get().unwrap().lock().unwrap();
    validate(&events)?;
    Ok(events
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
    "restoration_position_started",
    "restoration_position_finished",
    "load_handled",
    "frame_hooked",
    "after_paint",
];

fn validate(events: &[(&str, Instant)]) -> Result<(), String> {
    if !events.iter().map(|e| e.0).eq(MILESTONES.iter().copied()) {
        return Err("launch trace missing or out-of-order milestones".into());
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
}
