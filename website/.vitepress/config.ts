import { defineConfig, type DefaultTheme } from "vitepress";
import footnote from "markdown-it-footnote";
import { tabsMarkdownPlugin } from "vitepress-plugin-tabs";
import pythonApi from "../reference/python/sidebar.json";

const guide: DefaultTheme.SidebarItem[] = [
  {
    text: "Getting Started",
    items: [
      { text: "Introduction", link: "/guide/" },
      { text: "Installation", link: "/guide/installation" },
      { text: "Quick Start", link: "/guide/quick-start" },
      { text: "Tutorial: Release", link: "/guide/tutorial" },
      { text: "Project Structure", link: "/guide/project-structure" },
      { text: "AI Agents", link: "/guide/ai-agents" },
    ],
  },
  {
    text: "Essentials",
    items: [
      { text: "Commands", link: "/guide/commands" },
      { text: "Events & Channels", link: "/guide/events-channels" },
      { text: "Concurrency & Background", link: "/guide/background" },
      { text: "State", link: "/guide/state" },
      { text: "Tray & Menus", link: "/guide/tray-menu" },
      { text: "Multiple Windows", link: "/guide/multi-window" },
      { text: "Files & Assets", link: "/guide/files-assets" },
      { text: "3D & WebGPU", link: "/guide/3d-webgpu" },
      { text: "Security", link: "/guide/security" },
      { text: "Configuration", link: "/guide/configuration" },
      { text: "TypeScript Client", link: "/guide/typescript" },
      { text: "Debugging", link: "/guide/debugging" },
      { text: "Testing", link: "/guide/testing" },
    ],
  },
  {
    text: "Android",
    items: [
      { text: "Start Here", link: "/guide/android" },
      { text: "Try It with PyTauri Go", link: "/guide/android-go" },
      { text: "Install the Tools", link: "/guide/android-install" },
      { text: "Your First App", link: "/guide/android-first-app" },
      { text: "Work on Your App", link: "/guide/android-dev" },
      {
        text: "Phone Features",
        link: "/guide/phone",
        items: [
          { text: "Notifications", link: "/guide/android-notifications" },
          { text: "When the App Is Closed", link: "/guide/android-background" },
          { text: "Camera, GPS, Sensors", link: "/guide/android-hardware" },
        ],
      },
      { text: "Name, Icon, Colors", link: "/guide/android-customize" },
      { text: "Python Packages", link: "/guide/android-packages" },
      { text: "Share and Publish", link: "/guide/android-publish" },
      { text: "Write Kotlin", link: "/guide/android-kotlin" },
      { text: "Help", link: "/guide/android-help" },
    ],
  },
  {
    text: "iPhone and iPad",
    items: [
      { text: "Start Here", link: "/guide/ios" },
      { text: "Your First App", link: "/guide/ios-first-app" },
      { text: "Phone Features", link: "/guide/phone" },
      { text: "Real iPhone, App Store", link: "/guide/ios-publish" },
      { text: "Write Swift", link: "/guide/ios-swift" },
      { text: "Help", link: "/guide/ios-help" },
    ],
  },
  {
    text: "Plugins",
    items: [
      { text: "Overview", link: "/guide/plugins" },
      { text: "Store", link: "/guide/store" },
      { text: "SQL", link: "/guide/sql" },
      { text: "Write a Plugin", link: "/guide/write-a-plugin" },
    ],
  },
];

const distribute: DefaultTheme.SidebarItem[] = [
  {
    text: "Distribute",
    items: [
      { text: "Overview", link: "/distribute/" },
      { text: "macOS", link: "/distribute/macos" },
      { text: "Linux", link: "/distribute/linux" },
      { text: "Windows", link: "/distribute/windows" },
      { text: "Updates", link: "/distribute/updates" },
    ],
  },
];

const reference: DefaultTheme.SidebarItem[] = [
  {
    text: "Reference",
    items: [
      { text: "CLI", link: "/reference/cli" },
      { text: "Configuration", link: "/reference/config" },
      { text: "Rust API", link: "/reference/rust" },
    ],
  },
  {
    text: "Python API",
    items: (pythonApi as DefaultTheme.SidebarItem[]).map((pkg) => ({ ...pkg, collapsed: true })),
  },
];

const advanced: DefaultTheme.SidebarItem[] = [
  {
    text: "Concepts",
    items: [
      { text: "Overview", link: "/advanced/concepts/" },
      { text: "IPC", link: "/advanced/concepts/ipc" },
      { text: "Async", link: "/advanced/concepts/async" },
      { text: "Multiprocessing", link: "/advanced/concepts/multiprocessing" },
    ],
  },
  {
    text: "Using Rust",
    collapsed: true,
    items: [
      { text: "Prerequisites", link: "/advanced/rust/" },
      { text: "Getting Started", link: "/advanced/rust/getting-started" },
      { text: "Using PyTauri", link: "/advanced/rust/using-pytauri" },
      { text: "Python ↔ JS IPC", link: "/advanced/rust/py-js-ipc" },
      { text: "State Management", link: "/advanced/rust/state-management" },
      { text: "Using Plugins", link: "/advanced/rust/using-plugins" },
      { text: "Generate TypeScript", link: "/advanced/rust/gen-ts" },
      { text: "Debugging", link: "/advanced/rust/debugging" },
      { text: "Build sdist", link: "/advanced/rust/build-sdist" },
      { text: "Build wheel", link: "/advanced/rust/build-wheel" },
      { text: "Build Standalone", link: "/advanced/rust/build-standalone" },
      { text: "Standalone + Cython", link: "/advanced/rust/build-standalone-cython" },
      { text: "PyTauri Wheel", link: "/advanced/rust/pytauri-wheel" },
      { text: "Unreleased Commits", link: "/advanced/rust/unreleased-commits" },
    ],
  },
  {
    text: "Project",
    items: [
      { text: "Contributing", link: "/advanced/contributing" },
      {
        text: "Changelog",
        collapsed: true,
        items: [
          { text: "All", link: "/advanced/changelog/" },
          { text: "pytauri-next", link: "/advanced/changelog/py-pytauri" },
          { text: "pytauri-next-wheel", link: "/advanced/changelog/py-pytauri-wheel" },
          { text: "pyo3-utils (py)", link: "/advanced/changelog/py-pyo3-utils" },
          { text: "codelldb", link: "/advanced/changelog/py-codelldb" },
          { text: "pytauri-next (crate)", link: "/advanced/changelog/rs-pytauri" },
          { text: "pytauri-next-core", link: "/advanced/changelog/rs-pytauri-core" },
          { text: "tauri-plugin-pytauri-next", link: "/advanced/changelog/rs-tauri-plugin-pytauri" },
          { text: "pyo3-utils (crate)", link: "/advanced/changelog/rs-pyo3-utils" },
          { text: "tauri-plugin-pytauri-next-api", link: "/advanced/changelog/js-tauri-plugin-pytauri-api" },
        ],
      },
    ],
  },
];

export default defineConfig({
  title: "PyTauri Next",
  description: "Build apps for macOS, Windows, Linux, Android and iPhone in Python.",
  cleanUrls: true,
  srcExclude: ["public/**", "scripts/**"],
  lastUpdated: true,
  head: [
    ["link", { rel: "icon", type: "image/svg+xml", href: "/assets/logo.svg" }],
    ["meta", { name: "theme-color", content: "#3776ab" }],
    ["meta", { property: "og:image", content: "https://pytauri-next.vercel.app/assets/banner.png" }],
  ],
  markdown: {
    config(md) {
      md.use(footnote);
      md.use(tabsMarkdownPlugin);
    },
  },
  themeConfig: {
    logo: "/assets/logo.svg",
    nav: [
      { text: "Guide", link: "/guide/", activeMatch: "^/guide/" },
      { text: "Distribute", link: "/distribute/", activeMatch: "^/distribute/" },
      { text: "Reference", link: "/reference/cli", activeMatch: "^/reference/" },
      { text: "Advanced", link: "/advanced/concepts/", activeMatch: "^/advanced/" },
      {
        text: "Links",
        items: [
          { text: "PyPI: pytauri-next", link: "https://pypi.org/project/pytauri-next/" },
          { text: "npm: pytauri-next", link: "https://www.npmjs.com/package/pytauri-next" },
          { text: "Upstream pytauri", link: "https://github.com/pytauri/pytauri" },
          { text: "Tauri", link: "https://tauri.app" },
        ],
      },
    ],
    sidebar: {
      "/guide/": guide,
      "/distribute/": distribute,
      "/reference/": reference,
      "/advanced/": advanced,
    },
    outline: { level: [2, 3] },
    search: { provider: "local" },
    socialLinks: [{ icon: "github", link: "https://github.com/tsiresymila1/pytauri" }],
    editLink: {
      pattern: "https://github.com/tsiresymila1/pytauri/edit/main/website/:path",
      text: "Edit this page on GitHub",
    },
    footer: {
      message: "Released under the Apache-2.0 License. A community fork of pytauri, built on Tauri and PyO3.",
      copyright: "Not affiliated with the Tauri project.",
    },
  },
});
