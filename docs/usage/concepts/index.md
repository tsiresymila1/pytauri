# Concepts

These pages explain how PyTauri Next works under the hood. They apply to both ways of
using it: the Python-only path (`pytauri-next-wheel` and the `pytauri-next` CLI) and the
[Advanced (Rust)](../tutorial/index.md) path.

- [IPC](ipc.md): commands, channels and events between Python and the frontend.
- [Async and Callbacks](async.md): the threading model, and how to run async code from
  synchronous callbacks.
- [Multiprocessing](mutiprocessing.md): using [multiprocessing][] in a bundled app.

For a task-oriented introduction, start with
[Calling Python from the Frontend](../../develop/calling-python.md) and
[Calling the Frontend from Python](../../develop/calling-frontend.md).
