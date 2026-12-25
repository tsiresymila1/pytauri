fn main() {
    // Android: this crate is linked into the host app, whose own build script writes the
    // Gradle settings of the project. Both would write the same files, the last one winning.
    std::env::remove_var("TAURI_ANDROID_PROJECT_PATH");

    // Where `pytauri-next android` keeps libpython for this architecture: a build for
    // several has one `PYO3_CROSS_LIB_DIR`, which cannot hold the library of each.
    let arch = std::env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default();
    let var = format!("PYTAURI_ANDROID_PYTHON_LIB_{arch}");
    println!("cargo::rerun-if-env-changed={var}");
    if let Ok(dir) = std::env::var(&var) {
        println!("cargo::rustc-link-search=native={dir}");
    }

    tauri_build::build()
}
