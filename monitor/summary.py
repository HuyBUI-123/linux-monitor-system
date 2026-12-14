"""Compact summary builder.

Turns a full collector snapshot into a small, flat, ESP32-friendly payload:
short keys, no nested arrays, one request covers one screen. Net/disk rate
values are bytes per second.
"""

from typing import Dict, Optional


def build_summary(snapshot: Dict) -> Dict:
    cpu = snapshot["cpu"]
    power = cpu.get("power_watts") or {}
    cpu_watts = round(sum(power.values()), 1) if power else None

    gpu = snapshot["gpu"]
    gpus = gpu.get("gpus") or []
    g0 = gpus[0] if gpus else None  # single-GPU summary; first card wins

    net = {
        name: {"rx": r["bytes_recv"], "tx": r["bytes_sent"]}
        for name, r in snapshot["network"]["rates"].items()
    }
    disk = {
        name: {"r": r["read_bytes"], "w": r["write_bytes"]}
        for name, r in snapshot["disks"]["io_rates"].items()
    }

    mem = snapshot["memory"]
    return {
        "ts": snapshot["timestamp"],
        "cpu": {
            "pct": cpu["total_percent"],
            "temp": cpu["temperature"]["cpu_temp_c"],
            "watts": cpu_watts,
        },
        "gpu": None
        if g0 is None
        else {
            "name": g0["name"],
            "temp": g0["temperature_c"],
            "pct": g0["utilization_percent"],
            "watts": g0["power_watts"],
            "vram_used": g0["vram_used_bytes"],
            "vram_total": g0["vram_total_bytes"],
        },
        "mem": {
            "pct": mem["percent"],
            "used": mem["used_bytes"],
            "total": mem["total_bytes"],
        },
        "net": net,
        "disk": disk,
    }