# Using Multiprocessing

!!! note "Python-only apps"
    Apps bundled by `pytauri-next build` (see [Distribute](../../distribute/index.md)) run on a
    regular embedded Python interpreter, which also starts the multiprocessing workers, so
    [multiprocessing][] works as in any Python program: no extra setup is needed.
    This page applies to the Rust standalone build.

When you build a [standalone app with Rust](../tutorial/build-standalone.md), the `pytauri` crate automatically configures the following to support the use of [multiprocessing][]:

> ref: [pytauri::standalone::PythonInterpreterBuilder](https://docs.rs/pytauri-next/latest/pytauri/standalone/struct.PythonInterpreterBuilder.html#behavior)

- Set `sys.frozen` to `True`
- Call [multiprocessing.set_start_method][] with
    - windows: `spawn`
    - unix: `fork`
- Call [multiprocessing.set_executable][] with `std::env::current_exe()`

---

**What you need to do** is call [multiprocessing.freeze_support][] in `__main__.py` or in the `if __name__ == "__main__":` block.

If you don't do this, you will get an endless spawn loop of your application process.

See: <https://pyinstaller.org/en/v6.11.1/common-issues-and-pitfalls.html#multi-processing>.
