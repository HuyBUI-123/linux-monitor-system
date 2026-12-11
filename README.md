# linux-monitor-system

System stats collector for Linux — Phase 1 of a monitoring project that will
grow into a web dashboard plus an ESP32 display client.

## What it collects

| Category | Metrics | Source |
|---|---|---|
| CPU | total & per-core %, frequency, temperature, package power (W) | psutil, `/sys/class/thermal`, RAPL powercap |
| GPU | temp, utilization %, power draw (W), VRAM used/total | NVIDIA: NVML (`nvidia-ml-py`) · AMD: amdgpu sysfs |
| Memory | RAM used/available/%, cache/buffers, swap | psutil |
| Network | per-interface counters + throughput rates, IPv4 address | psutil |
| Disks | per-device read/write bytes & ops (rates), partition usage | psutil |

Everything degrades gracefully: no GPU / no RAPL permission / missing sensor
→ `null` or `available: false`, never a crash.

## Setup (on the Linux machine)

```bash
conda create -n linux-monitor python=3.11 -y
conda activate linux-monitor
pip install -r requirements.txt
```

## Usage

```bash
# one snapshot (takes two samples so rate fields are populated)
python -m monitor --once --pretty

# live stream, one JSON snapshot every 2 seconds
python -m monitor --watch

# custom interval
python -m monitor --watch -i 5
```

### Permissions note

- **CPU temperature** (thermal zones) is world-readable on most systems.
- **CPU package power (RAPL)** usually requires root. Either run with
  `sudo python -m monitor --once`, or grant read access permanently with a
  udev rule, e.g.:

  ```
  # /etc/udev/rules.d/99-rapl.rules
  KERNEL=="cpu_dma_latency", GROUP="root", MODE="0640"
  SUBSYSTEM=="powercap", MODE="0644"
  ```

  then `sudo udevadm control --reload && sudo udevadm trigger`.
- **NVIDIA GPU** stats need the proprietary driver (NVML) installed.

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

## Project layout

```
monitor/
├── __init__.py
├── __main__.py     # python -m monitor
├── cli.py          # --once / --watch CLI
├── collector.py    # StatsCollector: merges everything into a snapshot
├── cpu.py          # utilization, thermal zones, RAPL power
├── gpu.py          # NVIDIA (NVML) / AMD (sysfs) backends
├── memory.py
├── network.py
├── disk.py
└── utils.py
```

## Roadmap

- **Phase 2** — FastAPI REST + WebSocket API over these snapshots
  (incl. a compact `/api/v1/summary` endpoint for the ESP32)
- **Phase 3** — web dashboard
- **Phase 4** — ESP32 client
- **Phase 5** — systemd deployment