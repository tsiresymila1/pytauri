# TypeScript Client

`pytauri-next` generates a **typed TypeScript client** from your Python commands: one
function per command, with the types of its body and result, and its docstring. Your
editor completes the commands and the TypeScript compiler checks every call.

```python [src-python/my_app/__init__.py]
class Person(BaseModel):
    name: str


@commands.command()
async def greet(body: Person) -> str:
    """Greet someone from Python."""
    return f"Hello, {body.name}!"
```

```ts [src/App.tsx]
import * as api from "./client/apiClient";

const message = await api.greet({ name: "Ada" }); // message: string
await api.greet({ nom: "Ada" });                  // error: 'nom' does not exist in type 'Person'
```

New projects use it from the start.

## When it is generated

- `pytauri-next dev`: when it starts, then **after every hot reload**: add or change a
  command, save, and the client follows;
- `pytauri-next build`: before `beforeBuildCommand`, so the frontend is compiled against
  the current commands;
- `pytauri-next gen-ts`: on demand.

It writes two files in `ts-client` (`src/client/` in new projects), to commit with your
code:

| File | Content |
|---|---|
| `apiClient.ts` | one `async` function per command, named in camelCase (`greet_to_person` → `greetToPerson`, `store:get` → `storeGet`) |
| `_apiTypes.d.ts` | the types of the bodies and results, from their Pydantic models |

## Setup

```toml [pyproject.toml]
[tool.pytauri-next]
ts-client = "src/client"
json2ts = "npx json2ts"    # optional: found in node_modules/.bin by default
```

```python
commands = Commands(experimental_gen_ts=True)  # records the types of the commands
```

and `json-schema-to-typescript` in the frontend's `devDependencies`, which converts the
JSON schemas of your models to TypeScript (new projects have all three).

## Channels and plugins

- A command whose body is a `JavaScriptChannelId` takes a `Channel`:
  `await api.count(new Channel<number>((n) => setProgress(n)))`.
- The commands of [Python plugins](write-a-plugin.md) installed into your `commands`
  are included: `api.storeGet({ path, key })`, `api.sqlSelect({ db, query })`...

Under the hood it uses [`Commands.experimental_gen_ts`](/reference/python/pytauri.ipc#pytauri-ipc-commands-experimental_gen_ts),
which you can also call yourself (see the [advanced guide](../advanced/rust/gen-ts.md)).

