// Mirrors tauri's `desktop` cfg alias (tauri/build.rs), so that desktop-only
// APIs (menu, tray, progress bar) are gated the same way on mobile.
fn main() {
    println!("cargo::rustc-check-cfg=cfg(desktop)");
    let target_os = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    if !matches!(target_os.as_str(), "ios" | "android") {
        println!("cargo::rustc-cfg=desktop");
    }
}
