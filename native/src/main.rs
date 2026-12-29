#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod backend;
use backend::{BackendProcess, log_line, spawn_backend, stop_managed_child};
use tauri::{Emitter, Manager};

fn main() {
    tauri::Builder::default()
        // Must be the first plugin. A second start would stop the first window's backend.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_process::init())
        .manage(BackendProcess(std::sync::Mutex::new(None)))
        .setup(|app| {
            let handle = app.handle().clone();
            // Not on this thread: waiting for a busy port would keep the window from opening.
            tauri::async_runtime::spawn_blocking(move || {
                if let Err(e) = spawn_backend(handle.clone(), handle.state::<BackendProcess>().inner()) {
                    log_line(&handle, &format!("Backend error: {e}"));
                    let _ = handle.emit("backend-status", format!("error: {e}"));
                }
            });
            #[cfg(debug_assertions)]
            if let Some(window) = app.get_webview_window("main") {
                window.open_devtools();
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error building tauri application")
        .run(|app, event| {
            if let tauri::RunEvent::Exit | tauri::RunEvent::ExitRequested { .. } = event {
                stop_managed_child(app.state::<BackendProcess>().inner());
            }
        });
}
