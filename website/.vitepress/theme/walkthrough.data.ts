// "Your first app." on the home page: highlighted once at build time (no Shiki in the browser).
import { createHighlighter } from "shiki";

const steps = [
  {
    tab: "Create",
    file: "zsh",
    lang: "shellsession",
    code: `$ uvx pytauri-next-cli new my-app -t react-ts -y
created ./my-app (React + TypeScript, Python in src-python/)
$ cd my-app && npm install && uv sync
+ pytauri-next  + pytauri-next-wheel  + pytauri-next-cli`,
  },
  {
    tab: "Command",
    file: "src-python/my_app/__init__.py",
    lang: "python",
    code: `from pydantic import BaseModel
from pytauri_wheel import Commands, run

commands = Commands()


class Person(BaseModel):
    name: str


@commands.command()
async def greet(body: Person) -> str:
    return f"Hello, {body.name}! From Python."


def main() -> int:
    return run(commands)`,
  },
  {
    tab: "Frontend",
    file: "src/App.tsx",
    lang: "tsx",
    code: `// typed client, generated from your Python commands
import * as api from "./client/apiClient";

export function Greet() {
  const [message, setMessage] = useState("");
  const onClick = async () => setMessage(await api.greet({ name: "Ada" }));
  return <button onClick={onClick}>{message || "Greet"}</button>;
}
// "Hello, Ada! From Python."`,
  },
  {
    tab: "Dev",
    file: "zsh",
    lang: "shellsession",
    code: `$ uv run pytauri-next dev
[pytauri-next] running \`npm run dev\` · waiting for http://localhost:1420
[pytauri-next] starting my_app:main
[pytauri-next] watching ./ (hot reload on .py, cold restart on app config)
[pytauri-next] reloaded my_app  ← you saved __init__.py`,
  },
  {
    tab: "Phone",
    file: "zsh",
    lang: "shellsession",
    code: `$ uv run pytauri-next android dev
[pytauri-next] started com.my-app.app on emulator-5554
$ uv run pytauri-next ios dev      # on a Mac
[pytauri-next] started com.my-app.app on iPhone 17`,
  },
  {
    tab: "Build",
    file: "zsh",
    lang: "shellsession",
    code: `$ uv run pytauri-next build
target/wheels/my_app-0.1.0-py3-none-any.whl
target/bundle/macos/my-app.app   target/bundle/macos/my-app_0.1.0.dmg
target/bundle/deb/  target/bundle/appimage/      # on Linux
target/bundle/nsis/  target/bundle/msi/          # on Windows`,
  },
];

export interface Step { tab: string; file: string; html: string }
declare const data: Step[];
export { data };

export default {
  async load(): Promise<Step[]> {
    const hl = await createHighlighter({ themes: ["github-dark-default"], langs: ["python", "tsx", "shellsession"] });
    return steps.map(({ code, lang, ...s }) => ({
      ...s,
      html: hl.codeToHtml(code, {
        lang,
        theme: "github-dark-default",
        // terminal: grey output, only the `$ command` lines highlighted
        transformers: lang === "shellsession"
          ? [{ line(node, n) { if (!code.split("\n")[n - 1].startsWith("$")) this.addClassToHast(node, "out"); } }]
          : [],
      }),
    }));
  },
};
