"""Main stats collector: merges all sources into one snapshot dict.

Rate-based metrics (network/disk throughput, RAPL power) are computed
against the previous snapshot, so the very first collect() returns None
for those fields. This snapshot shape is what the Phase 2 API will serve.
"""

import time
from typing import Dict, Optional

import psutil

from . import cpu, disk, gpu, memory, network


class StatsCollector:
    """Collects a full system stats snapshot on demand."""

    def __init__(self):
        # Prime psutil's CPU counter so the first snapshot is meaningful.
        psutil.cpu_percent(interval=None)
        self._rapl = cpu.RaplPowerReader()
        self._prev_net: Optional[Dict] = None
        self._prev_disk: Optional[Dict] = None
        self._prev_time: Optional[float] = None

    def collect(self) -> Dict:
        now = time.time()
        dt = None if self._prev_time is None else now - self._prev_time

        cpu_stats = cpu.get_utilization()
        cpu_stats["temperature"] = cpu.get_temperature()
        cpu_stats["power_watts"] = self._rapl.read_watts()
        cpu_stats["power_available"] = self._rapl.available

        net_raw = network.collect_network()["interfaces"]
        net_rates = _rates(
            net_raw, self._prev_net, dt,
            ("bytes_sent", "bytes_recv", "packets_sent", "packets_recv"),
        )
        self._prev_net = net_raw

        disk_raw = disk.collect_disk_io()
        disk_rates = _rates(
            disk_raw, self._prev_disk, dt,
            ("read_bytes", "write_bytes", "read_count", "write_count"),
        )
        self._prev_disk = disk_raw
        self._prev_time = now

        return {
            "timestamp": now,
            "cpu": cpu_stats,
            "gpu": gpu.collect_gpu(),
            "memory": memory.collect_memory(),
            "network": {"interfaces": net_raw, "rates": net_rates},
            "disks": {
                "io": disk_raw,
                "io_rates": disk_rates,
                **disk.collect_partitions(),
            },
        }


def _rates(
    current: Dict,
    previous: Optional[Dict],
    dt: Optional[float],
    keys: tuple,
) -> Dict:
    """Per-entry per-second rates for the given keys, or None if not ready."""
    if previous is None or dt is None or dt <= 0:
        return {name: {k: None for k in keys} for name in current}
    out: Dict[str, Dict] = {}
    for name, cur in current.items():
        prev = previous.get(name)
        if prev is None:
            out[name] = {k: None for k in keys}
            continue
        out[name] = {k: round((cur[k] - prev[k]) / dt, 2) for k in keys}
    return out