# IPC benchmark

What a frontend ↔ Python call costs: latency, payload throughput (JSON vs raw bytes)
and channel streaming.

```bash
uv run --isolated --no-project --with pytauri-next-wheel python -u benchmarks/ipc/bench.py [--json out.json]
```

A window opens, runs the measures (`frontend/index.html`, no bundler), prints the table
and closes. Keep the window visible: macOS slows down hidden web views.

## Results

macOS 26, Apple M-series, Python 3.12, pytauri-next-wheel 0.9.8:

| Measure | Result |
|---|---|
| native command (no Python), one at a time | 275 µs/call |
| Python `ping`, one at a time | 415–500 µs/call |
| Python `ping`, 5000 in flight | 3 800 calls/s |
| echo 1 kB, JSON / bytes | 545 / 500 µs/call |
| echo 100 kB, JSON / bytes | 235 / 350 MB/s |
| echo 1 MB, JSON / bytes | 510–670 / 1 180–1 330 MB/s |
| echo 10 MB, JSON / bytes | 870–940 / 2 100–2 300 MB/s |
| channel, 10 000 × 100 B | 43 000–45 000 msg/s |
| channel, 100 × 1 MB | 1 960–2 380 MB/s |

Where the time of a Python call goes (`ping`, median 160–220 µs on the Python side):
about 45 µs to hand the call from the IPC thread to the event loop (anyio portal, same
as `asyncio.run_coroutine_threadsafe`), about 110 µs in Tauri sending the response back
to the web view (`InvokeResolver.resolve`, GIL released), a few µs in pytauri itself.

## Takeaways

- Small calls cost ~0.5 ms: batch work into one call rather than many tiny ones.
- Large data: take and return `bytes` (2× the throughput of JSON from 1 MB up).
- Streams (progress, logs, chunks): a channel, tens of thousands of messages per second.
