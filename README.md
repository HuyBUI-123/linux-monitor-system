# linux-monitor-system

System stats collector for Linux — Phase 1 of a monitoring project that will
grow into a web dashboard plus an ESP32 display client.

## What it collects

| Category | Metrics | Source |
|---|---|---|
| CPU | total & per-core %, frequency, temperature, package power (W) | psutil, `/sys/class/thermal`, RAPL powercap |
| GPU | temp, utilization %, power draw (W), VRAM used/total | NVIDIA: NVML (`nvidia-ml-py`) · AMD: amdgpu sysfs |
| Memory | RAM used/available/%, cache/buffers, swap | psutil |
| Network | per-interface counters + throughput rates, IPv4 address, kind (wifi/ethernet) — physical NICs only | psutil + `/sys/class/net` |
| Disks | per-physical-disk read/write bytes & ops (rates), partition usage | psutil |

Everything degrades gracefully: no GPU / no RAPL permission / missing sensor
→ `null` or `available: false`, never a crash.

## Setup (any Linux machine, Python 3.8+)


```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

(`psutil` is the only required dependency. `nvidia-ml-py` is optional and
only used when an NVIDIA GPU is present.)

## Usage

```bash
# one snapshot (takes two samples so rate fields are populated)
python -m monitor --once --pretty

# live stream, one JSON snapshot every 2 seconds
python -m monitor --watch

# custom interval
python -m monitor --watch -i 5
```

## API server (Phase 2)

```bash
python -m monitor --serve                 # listens on 0.0.0.0:8000
python -m monitor --serve --port 9000     # custom port
python -m monitor --serve -i 1            # sample every second
```

A background sampler thread collects a snapshot every `interval` seconds;
the API serves the latest one. Interactive docs at `http://<host>:8000/docs`.

| Endpoint | Who / what |
|---|---|
| `GET /api/v1/health` | liveness + sampler status |
| `GET /api/v1/summary` | compact machine-readable payload (raw units: bytes, bytes/s) |
| `GET /api/v1/esp32` | display-ready payload for the ESP32 (fixed units, pre-rounded) |
| `GET /api/v1/esp32/{section}` | one section only: `cpu`, `gpu`, `mem`, `net`, or `disk` |
| `GET /api/v1/stats` | full latest snapshot (per-core, partitions, ...) |
| `GET /api/v1/history?limit=N` | rolling recent summaries (default buffer: 900 samples) |
| `WS /ws` | pushes the **full snapshot** every sample — for the web dashboard |

### Summary schema (`/api/v1/summary` — machine-readable, raw units)

```json
{
  "ts": 1733900000.0,
  "cpu": { "pct": 12.5, "temp": 54.0, "watts": null },
  "gpu": {
    "name": "NVIDIA GeForce ...", "temp": 61, "pct": 30,
    "watts": 120.4, "vram_used": 4294967296, "vram_total": 8589934592
  },
  "mem": { "pct": 42.1, "used": 6871947673, "total": 16777216000 },
  "net": { "ens8": { "rx": 1234.5, "tx": 6789.0 } },
  "disk": { "nvme0n1": { "r": 0.0, "w": 1024.0 } }
}
```

- `net` / `disk` values are **bytes per second** since the previous sample.
- `gpu` is `null` when no supported GPU is present; if multiple, the first
  is reported.
- `watts` fields are `null` when unavailable (e.g. RAPL not readable).

### ESP32 schema (`/api/v1/esp32` — display-ready, fixed units)

Same shape, but the server does all unit math and rounding so the client
only formats numbers for the screen



```json
{
  "ts": 1733900000.0,
  "cpu": { "pct": 12.5, "temp_c": 54.0, "watts": null },
  "gpu": {
    "name": "NVIDIA GeForce ...", "temp_c": 61.0, "pct": 30.0,
    "watts": 120.4, "vram_used_gb": 4.3, "vram_total_gb": 8.6
  },
  "mem": { "pct": 42.1, "used_gb": 6.9, "total_gb": 16.8 },
  "net": { "ens8": { "rx_mbs": 1.23, "tx_mbs": 6.79 } },
  "disk": { "nvme0n1": { "r_mbs": 0.0, "w_mbs": 1.02 } }
}
```

### WebSocket usage (browser dashboard)

```js
const ws = new WebSocket("ws://<host>:8000/ws");
ws.onmessage = (event) => {
  const stats = JSON.parse(event.data);  // full snapshot, same shape as /api/v1/stats
  // update the UI...
};
```

The ESP32 does **not** need WebSocket — it just polls `/api/v1/esp32`
at its own refresh rate.

If the ESP32 screen shows one section at a time, use the per-section
endpoints instead. They return only the needed part, which keeps the
response small and easy to parse on the board:

```
GET /api/v1/esp32/cpu    -> {"ts": ..., "cpu": { "pct": ..., "temp_c": ..., "watts": ... }}
GET /api/v1/esp32/gpu    -> {"ts": ..., "gpu": { ... }}
GET /api/v1/esp32/mem    -> {"ts": ..., "mem": { "pct": ..., "used_gb": ..., "total_gb": ... }}
GET /api/v1/esp32/net    -> {"ts": ..., "net": { "<iface>": { "rx_mbs": ..., "tx_mbs": ... } }}
GET /api/v1/esp32/disk   -> {"ts": ..., "disk": { "<disk>": { "r_mbs": ..., "w_mbs": ... } }}
```

Each returns the same section shape as the full payload, plus `ts`.

### Permissions: none required

The app runs entirely as a normal user and never needs sudo, udev rules, or
any system configuration. Every metric is **best-effort**: if the system
exposes it to an unprivileged user, it's reported; otherwise it's `null`
and everything else keeps working.

- **CPU temperature** — world-readable thermal zones on most systems.
- **CPU package power (RAPL)** — root-only on most systems, so on a typical
  machine `power_watts` will simply be `{}` / `power_available: false`.
  It's a bonus metric, not a requirement; the app never asks for root to
  get it.
- **GPU** — NVIDIA stats need the proprietary driver installed (that's a
  driver requirement, not an app permission); AMD stats work out of the box.

## Snapshot schema (abridged)

```json
{
  "timestamp": 1733900000.0,
  "cpu": {
    "total_percent": 12.5, "per_core_percent": [ ... ],
    "frequency_mhz": 3600.0,
    "temperature": { "cpu_temp_c": 54.0, "zones": [ ... ] },
    "power_watts": { "intel-rapl:0": 18.3 },
    "power_available": true
  },
  "gpu": {
    "available": true, "backend": "nvidia",
    "gpus": [{
      "name": "...", "temperature_c": 61, "utilization_percent": 30,
      "power_watts": 120.4, "power_limit_watts": 250.0,
      "vram_used_bytes": 4294967296, "vram_total_bytes": 8589934592
    }]
  },
  "memory": { "total_bytes": ..., "used_bytes": ..., "percent": 42.1, ... },
  "network": {
    "interfaces": { "eth0": { "bytes_sent": ..., "ipv4": "192.168.1.10", ... } },
    "rates": { "eth0": { "bytes_sent": 1234.5, "bytes_recv": 6789.0, ... } }
  },
  "disks": {
    "io": { "nvme0n1": { "read_bytes": ..., "write_bytes": ... } },
    "io_rates": { "nvme0n1": { "read_bytes": 0.0, "write_bytes": 1024.0, ... } },
    "partitions": [ { "device": "...", "mountpoint": "/", "percent": 61.0, ... } ]
  }
}
```

Rate fields are `null` on the first snapshot of a session (no previous
sample to diff against).

### Filtering

- **Network:** only physical NICs are reported (Ethernet + WiFi, detected
  via the `device` symlink in `/sys/class/net/<iface>/`). Virtual
  interfaces (`lo`, `docker0`, `veth*`, `br-*`, VPN/tunnel devices like
  `tailscale0`, `zt*`, `CloudflareWARP`) are excluded. Each interface is
  tagged `"kind": "wifi"` or `"kind": "ethernet"`.
- **Disks:** I/O counters cover whole physical disks only (`sda`, `sdb`,
  `nvme0n1`, ...). Partitions (`sda1`, `nvme0n1p1`) and virtual devices
  (`loop*`, `dm-*`) are excluded to avoid double-counting.

## Project layout

```
monitor/
├── __init__.py
├── __main__.py     # python -m monitor
├── cli.py          # --once / --watch / --serve CLI
├── collector.py    # StatsCollector: merges everything into a snapshot
├── sampler.py      # background sampler thread + history buffer
├── server.py       # FastAPI app: REST + WebSocket
├── summary.py      # compact ESP32-friendly summary builder
├── cpu.py          # utilization, thermal zones, RAPL power
├── gpu.py          # NVIDIA (NVML) / AMD (sysfs) backends
├── memory.py
├── network.py
├── disk.py
└── utils.py
```

