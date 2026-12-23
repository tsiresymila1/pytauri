---
outline: [2, 3]
---

# pytauri_utils.keyring

Secrets in the OS keychain for pytauri-next apps.

Keychain (macOS), Credential Manager (Windows) or Secret Service (Linux), through the
`keyring` package: `pip install "pytauri-next[keyring]"`.

```toml
[plugins.keyring]
# service = "com.example.my-app"   # default: the app's identifier
```

```ts
await api.keyringSet({ key: "token", value: "s3cret" });
const token = await api.keyringGet({ key: "token" }); // "s3cret", or null
```

::: warning
The frontend can read every secret of the app's service. Only install this plugin
if your frontend is trusted (it ships with your app and loads no remote content).
:::


## Keyring <Badge type="info" text="class" /> {#pytauri_utils-keyring-keyring}

```python
Keyring(
    name: str = 'keyring',
    *,
    service: Optional[str] = None,
    app_config: Optional[dict[str, Any]] = None,
)
```

**Bases:** `Plugin`

Secrets of the app in the OS keychain, under the service `service`.

### service <Badge type="info" text="attribute" /> {#pytauri_utils-keyring-keyring-service}

```python
service: str = str(service)
```

### get <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-keyring-keyring-get}

```python
async def get(body: SecretKey) -> Optional[str]
```

`keyring:get`: the secret, or `null`.

### set <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-keyring-keyring-set}

```python
async def set(body: Secret) -> None
```

`keyring:set`: store a secret.

### delete <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-keyring-keyring-delete}

```python
async def delete(body: SecretKey) -> bool
```

`keyring:delete`: remove a secret; `false` if there was none.

## Secret <Badge type="info" text="class" /> {#pytauri_utils-keyring-secret}

```python
class Secret
```

**Bases:** `SecretKey`

Body of `keyring:set`.

### value <Badge type="info" text="attribute" /> {#pytauri_utils-keyring-secret-value}

```python
value: str
```

## SecretKey <Badge type="info" text="class" /> {#pytauri_utils-keyring-secretkey}

```python
class SecretKey
```

**Bases:** `BaseModel`

Body of `keyring:get` and `keyring:delete`.

### key <Badge type="info" text="attribute" /> {#pytauri_utils-keyring-secretkey-key}

```python
key: str
```
