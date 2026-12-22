import { pyInvoke } from "tauri-plugin-pytauri-next-api";

const buffer = new ArrayBuffer(16);
const output = await pyInvoke<null>("command", buffer, {
  headers: {
    foo: "bar"
  }
});
