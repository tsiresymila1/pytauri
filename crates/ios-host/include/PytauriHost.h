// The native side of a pytauri-next app on iOS: `crates/ios-host/src`.
#pragma once
#include <stdint.h>

/// Answers the JSON `{"ok": ...}` or `{"error": ...}`, allocated by `malloc`.
typedef char *_Nonnull (*PytauriCall)(const char *_Nonnull plugin, const char *_Nonnull command,
                                      const char *_Nonnull args, int64_t id);
typedef void (*PytauriClose)(int64_t id);

/// What Python calls; before `pytauri_start`.
void pytauri_set_bridge(PytauriCall _Nonnull call, PytauriClose _Nonnull close);
/// An event of the call `id`, for Python; from any thread.
void pytauri_event(int64_t id, const char *_Nonnull json);
/// Run Python and the app, on the main thread. Only returns if it cannot start: why.
const char *_Nonnull pytauri_start(void);
