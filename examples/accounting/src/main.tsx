import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import App from "./App";

// the native look follows the OS: Fluent on Windows, Aqua on macOS
document.documentElement.dataset.platform = navigator.userAgent.includes("Mac") ? "macos" : "windows";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
