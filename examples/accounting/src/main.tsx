import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/poppins/400.css";
import "@fontsource/poppins/500.css";
import "@fontsource/poppins/600.css";
import "@fontsource/poppins/700.css";
import "./styles.css";
import App from "./App";
import { applyTheme, getTheme } from "./theme";

// the native look follows the OS: Fluent on Windows, Aqua on macOS
document.documentElement.dataset.platform = navigator.userAgent.includes("Mac") ? "macos" : "windows";
applyTheme(getTheme());

// Cmd/Ctrl+A selects the whole page in a browser: an app keeps it for its fields
window.addEventListener("keydown", (e) => {
  const inField = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement;
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "a" && !inField) e.preventDefault();
});
// and no right-click menu on the chrome
window.addEventListener("contextmenu", (e) => {
  if (!(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)) e.preventDefault();
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
