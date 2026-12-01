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
/// Times only the publication milestones. Deferred restoration marks are
/// validated, not timed; any time they take stays inside the enclosing interval.
pub fn intervals() -> Result<Vec<(&'static str, f64)>, String> {
    let events = TRACE.get().unwrap().lock().unwrap();
    validate(&events)?;
    let timed: Vec<_> = events.iter().filter(|e| !DEFERRED.contains(&e.0)).collect();
    Ok(timed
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

/// Restoration capture waits for the off-thread anchor index (LNX-003E). It may
/// run any time after load handling (before or after the frame, depending on
/// document size), at shutdown, or not at all; it must not run synchronously
/// inside load handling, the pre-LNX-003E order.
const DEFERRED: &[&str] = &[
    "restoration_position_started",
    "restoration_position_finished",
];

fn validate(events: &[(&str, Instant)]) -> Result<(), String> {
    let ordered = events.iter().map(|e| e.0).filter(|n| !DEFERRED.contains(n));
    if !ordered.eq(MILESTONES.iter().copied()) {
        return Err("launch trace missing or out-of-order milestones".into());
    }
    let handled = events.iter().position(|e| e.0 == "load_handled");
    if events[..handled.unwrap_or(0)]
        .iter()
        .any(|e| DEFERRED.contains(&e.0))
    {
        return Err("launch trace captured restoration before load handling finished".into());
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
    fn restoration_capture_is_rejected_only_inside_load_handling() {
        let now = Instant::now();
        let base: Vec<_> = MILESTONES.iter().map(|name| (*name, now)).collect();
        let at = |name: &str| base.iter().position(|e| e.0 == name).unwrap();
        let with_capture_at = |index: usize| {
            let mut events = base.clone();
            for (offset, name) in DEFERRED.iter().enumerate() {
                events.insert(index + offset, (*name, now));
            }
            events
        };
        // Absent, or deferred to after load handling, before or after the frame.
        assert!(validate(&base).is_ok());
        assert!(validate(&with_capture_at(at("load_handled") + 1)).is_ok());
        assert!(validate(&with_capture_at(at("after_paint"))).is_ok());
        assert!(validate(&with_capture_at(base.len())).is_ok());
        // Synchronous capture inside load handling (the pre-LNX-003E order).
        assert!(validate(&with_capture_at(at("load_handled"))).is_err());
        // Deferred marks never excuse a missing or extra publication milestone.
        let mut extra = with_capture_at(base.len());
        extra.push(("ui_polled", now));
        assert!(validate(&extra).is_err());
        assert_eq!(
            with_capture_at(at("after_paint"))
                .iter()
                .filter(|e| !DEFERRED.contains(&e.0))
                .count(),
            MILESTONES.len()
        );
    }
}
