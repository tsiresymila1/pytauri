fn main() {
    for arg in [
        "-Wl,-install_name,@rpath/PytauriHost.framework/PytauriHost",
        "-Wl,-rpath,@executable_path/Frameworks",
    ] {
        println!("cargo:rustc-cdylib-link-arg={arg}");
    }
    tauri_build::build()
}
