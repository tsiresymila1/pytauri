---
outline: [2, 3]
---

# pyo3_utils

Python integration for the `pyo3-utils` crate.

## PyMatchIntoMixin <Badge type="info" text="class" /> {#pyo3_utils-pymatchintomixin}

```python
class PyMatchIntoMixin
```

**Bases:** `Generic[_T]`

Rust `match self` for Python.

This class is only used to provide type annotations,
the actual implementation of the methods is handled by
the pyo3 extension module.

::: info Note
This class can only be used when `TYPE_CHECKING`.
:::

### match_into <Badge type="info" text="method" /> {#pyo3_utils-pymatchintomixin-match_into}

```python
def match_into() -> _T
```

Equivalent to `match self` in Rust.

## PyMatchMutMixin <Badge type="info" text="class" /> {#pyo3_utils-pymatchmutmixin}

```python
class PyMatchMutMixin
```

**Bases:** `Generic[_T]`

Rust `match &mut self` for Python.

This class is only used to provide type annotations,
the actual implementation of the methods is handled by
the pyo3 extension module.

::: info Note
This class can only be used when `TYPE_CHECKING`.
:::

### match_mut <Badge type="info" text="method" /> {#pyo3_utils-pymatchmutmixin-match_mut}

```python
def match_mut() -> _T
```

Equivalent to `match &mut self` in Rust.

## PyMatchRefMixin <Badge type="info" text="class" /> {#pyo3_utils-pymatchrefmixin}

```python
class PyMatchRefMixin
```

**Bases:** `Generic[_T]`

Rust `match &self` for Python.

This class is only used to provide type annotations,
the actual implementation of the methods is handled by
the pyo3 extension module.

::: info Note
This class can only be used when `TYPE_CHECKING`.
:::

### match_ref <Badge type="info" text="method" /> {#pyo3_utils-pymatchrefmixin-match_ref}

```python
def match_ref() -> _T
```

Equivalent to `match &self` in Rust.
