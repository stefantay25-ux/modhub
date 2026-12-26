//! Long-running work, reported to the page as it goes.
use crate::{Res, UserError};
use rand::Rng;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::{Arc, Mutex, OnceLock};

#[derive(Default)]
struct Inner {
    lines: Vec<String>,
    progress: f64,
    done: bool,
    error: Option<String>,
    result: Value,
    changes: Vec<String>,
    updates: Vec<Value>,
}

#[derive(Clone, Default)]
pub struct Job(Arc<Mutex<Inner>>);

fn jobs() -> &'static Mutex<HashMap<String, Job>> {
    static J: OnceLock<Mutex<HashMap<String, Job>>> = OnceLock::new();
    J.get_or_init(Default::default)
}

impl Job {
    fn i(&self) -> std::sync::MutexGuard<'_, Inner> {
        self.0.lock().unwrap_or_else(|e| e.into_inner())
    }
    pub fn log(&self, s: impl Into<String>) {
        let s = s.into();
        crate::app::log(&s);
        self.i().lines.push(s);
    }
    pub fn progress(&self, p: f64) {
        self.i().progress = p;
    }
    pub fn changed(&self, name: &str) {
        self.i().changes.push(name.into());
    }
    pub fn updated(&self, u: Value) {
        self.i().updates.push(u);
    }
    pub fn changes(&self) -> Vec<String> {
        self.i().changes.clone()
    }
    pub fn updates(&self) -> Vec<Value> {
        self.i().updates.clone()
    }
}

pub fn start(f: impl FnOnce(&Job) -> Res<Value> + Send + 'static) -> Value {
    let id: String = format!("{:012x}", rand::thread_rng().gen::<u64>() >> 16);
    let job = Job::default();
    jobs().lock().unwrap().insert(id.clone(), job.clone());
    std::thread::spawn(move || {
        let got = catch_unwind(AssertUnwindSafe(|| f(&job))).unwrap_or_else(|_| Err(UserError("Something went wrong. Try again, and send a report if it keeps happening.".into())));
        let mut i = job.i();
        match got {
            Ok(v) => i.result = v,
            Err(e) => i.error = Some(e.0),
        }
        i.progress = 1.0;
        i.done = true;
    });
    json!({ "job": id })
}

/// Is anything still running?
pub fn busy() -> bool {
    jobs().lock().unwrap().values().any(|j| !j.i().done)
}

pub fn view(id: &str, since: usize) -> Res<Value> {
    let j = jobs().lock().unwrap().get(id).cloned().ok_or(UserError("Unknown job".into()))?;
    let i = j.i();
    Ok(json!({"lines": i.lines.get(since..).unwrap_or(&[]), "next": i.lines.len(), "progress": (i.progress * 1000.0).round() / 1000.0,
              "done": i.done, "error": i.error, "result": if i.done { i.result.clone() } else { Value::Null }}))
}
