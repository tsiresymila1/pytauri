# State Management

Ref:

- [State Management](../../develop/state.md): the task-oriented guide
- <https://tauri.app/develop/state-management/>: state management of the Rust `tauri` crate, which this API mirrors
- [pytauri.State][]
- [pytauri.Manager.state][]
- [pytauri.Manager.manage][]

The Python state management API follows the one of the Rust `tauri` crate, so its documentation applies as well.

## Managing and Accessing State

```python
--8<-- "docs_src/tutorial/state_management/managing_accessing.py"
```

## State injection in `Commands`

You can inject state into any Command, with any type and any parameter name, as long as you use `Annotated[T, State()]` as its type annotation.

!!! note
    You must [Manager.manage][pytauri.Manager.manage] these states before you invoke the command, or the invocation will be rejected.

```python
--8<-- "docs_src/tutorial/state_management/state_injection.py"
```
