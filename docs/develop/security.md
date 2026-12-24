# Security

The page of an app runs web code; Python runs with the user's rights. Everything below
is about one rule: **the page only gets what you allow**, so that a script injected
into it (through displayed HTML, a compromised npm package, a remote page) cannot do
more than your own frontend.

## What the page can do

| From the page | Allowed by |
|---|---|
| call your Python commands | the `pytauri-next:default` permission of a [capability](configuration.md), per window |
| call a built-in plugin (files, dialogs, shell...) | `[plugins.<name>]` in `app.toml`, and the plugin's permissions |
| load scripts, images, styles, make requests | the Content Security Policy (`app.security.csp`) |
| read files of the disk | `[app.security.assetProtocol]` and its `scope` |

## Content Security Policy

New apps ship with a strict CSP in `app.toml`:

```toml
[app.security]
csp = "default-src 'self'; connect-src 'self' ipc: http://ipc.localhost; img-src 'self' data: blob: asset: http://asset.localhost; media-src 'self' blob: asset: http://asset.localhost; style-src 'self' 'unsafe-inline'; font-src 'self' data:"
```

The page loads only its own files: no script from elsewhere runs, and no data is sent
to another server. Open it only as far as the app needs, one directive at a time:

```toml
# thumbnails from a CDN, an API over HTTPS
csp = "default-src 'self'; connect-src 'self' ipc: http://ipc.localhost https://api.example.com; img-src 'self' data: https://i.ytimg.com; ..."
```

Avoid `'unsafe-eval'`, and `'unsafe-inline'` for scripts. The CSP applies to the
built app; in `pytauri-next dev` the page comes from the Vite dev server.

!!! warning "Needs pytauri-next-wheel 0.9.14"
    Before it, setting a CSP stopped the app at start (the wheel's file server did not
    support it). Apps made with an older `pytauri-next new` have no CSP: add the block above.

## Which window calls which command

Every window with `pytauri-next:default` can call every Python command. When a window
shows less trusted content (a viewer of remote pages, a preview of user HTML), list
what it may call:

```toml
# app.toml
[commands.windows]
preview = ["get_document"]        # fnmatch patterns
settings = ["get_settings", "set_settings", "store:*"]
"*" = []                          # any other window: none (omit to allow all)
```

Windows not listed call every command, unless `"*"` is set. A refused call is rejected
with the reason, before your code runs. Better still, give such a window no capability
with `pytauri-next:default` at all: see [Multiple Windows](multi-window.md).

## Commands are an API

Treat command arguments as untrusted input, like the body of an HTTP request:

- Validate with the Pydantic model of `body` (types, `Field(max_length=...)`,
  `Literal[...]`): a bad payload is rejected before your code runs.
- Never build a shell command, a SQL query or a file path from a raw argument. Use
  `subprocess.run([...])` with a list, query parameters (`?`), and check that paths stay
  inside a directory: the `store` and `sql` plugins refuse `..`, absolute paths, roots
  and drives.
- Raise `InvokeException("message")` for errors meant for the user. Other exceptions
  reach the page as `repr(e)` in built apps, with the traceback only in `pytauri-next dev`.

## Before you publish

- [ ] A CSP, as narrow as the app needs.
- [ ] Only the plugins the app uses in `app.toml`, with narrow scopes (`fs`, `shell`,
      `http`, `assetProtocol`).
- [ ] Sidecars allowed one by one in a capability, with the `args` they accept
      (see [Sidecars](../distribute/index.md#sidecars)), never `shell:allow-execute` without a scope.
- [ ] `[commands.windows]` for windows with less trusted content.
- [ ] No web inspector: it is off in built apps unless a window sets `devtools = true`.
- [ ] Secrets in the OS keychain (`keyring` plugin), not in files or `localStorage`.
- [ ] Updates signed (`pytauri-next signer generate`): the app installs only updates
      signed with your key. Keep the key and its password out of the repository.
