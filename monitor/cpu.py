"""CPU statistics: utilization, temperature, package power (RAPL)."""

import glob
import os
import time
from typing import Dict, List, Tuple

import psutil

from .utils import read_int

THERMAL_PATH = "/sys/class/thermal"
POWERCAP_PATH = "/sys/class/powercap"

# Preferred thermal zone type substrings, in order of preference.
# Different CPUs/distros name their zones differently (coretemp, k10temp,
# x86_pkg_temp, ...), so we scan for the first match.
_PREFERRED_ZONE_TYPES = (
    "cpu",
    "x86pkg",
    "package",
    "socket",
    "coretemp",
    "k10temp",
    "cpu_thermal",
    "soc",
    "tdie",
)


def get_utilization() -> Dict:
    """CPU utilization since the previous call.

    Call psutil.cpu_percent(interval=None) once at startup to prime the
    counter, otherwise the first result is meaningless.
    """
    per_core = psutil.cpu_percent(interval=None, percpu=True)
    freq = psutil.cpu_freq()
    return {
        "total_percent": round(sum(per_core) / len(per_core), 1) if per_core else None,
        "per_core_percent": per_core,
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "frequency_mhz": round(freq.current, 1) if freq else None,
    }


def get_temperature() -> Dict:
    """CPU temperature from the kernel thermal zones.

    Returns the best-matching zone as `cpu_temp_c` plus every zone found
    (useful for debugging when the preferred match picks the wrong sensor).
    """
    zones: List[Dict] = []
    for zone_dir in sorted(glob.glob(os.path.join(THERMAL_PATH, "thermal_zone*"))):
        ztype = None
        try:
            with open(os.path.join(zone_dir, "type")) as f:
                ztype = f.read().strip()
        except OSError:
            pass
        temp = read_int(os.path.join(zone_dir, "temp"))
        if temp is not None:
            zones.append({"type": ztype, "temp_c": round(temp / 1000.0, 1)})

    cpu_temp = None
    for pref in _PREFERRED_ZONE_TYPES:
        for zone in zones:
            if zone["type"] and pref in zone["type"].lower():
                cpu_temp = zone["temp_c"]
                break
        if cpu_temp is not None:
            break

    return {"cpu_temp_c": cpu_temp, "zones": zones}


class RaplPowerReader:
    """Package power draw from the RAPL powercap interface (energy counters).

    Works for Intel and AMD CPUs (the kernel's intel_rapl driver handles both).
    Usually requires root or a udev rule to read; when unreadable the reader
    simply reports no packages and `read_watts()` returns an empty dict.
    """

    def __init__(self):
        self._prev: Dict[str, Tuple[int, float]] = {}
        self._packages = [
            p
            for p in sorted(glob.glob(os.path.join(POWERCAP_PATH, "*rapl*:*")))
            if p.count(":") == 1  # skip sub-packages like intel-rapl:0:0
        ]

    @property
    def available(self) -> bool:
        return bool(self._packages)

    def read_watts(self) -> Dict[str, float]:
        """Return {package_name: watts} averaged since the previous call."""
        result: Dict[str, float] = {}
        now = time.monotonic()
        for pkg_path in self._packages:
            name = os.path.basename(pkg_path)
            energy_uj = read_int(os.path.join(pkg_path, "energy_uj"))
            if energy_uj is None:
                continue  # no permission or counter missing
            prev = self._prev.get(name)
            self._prev[name] = (energy_uj, now)
            if prev is None:
                continue
            prev_energy, prev_ts = prev
            delta_uj = energy_uj - prev_energy
            if delta_uj < 0:
                continue  # counter wrapped around its max range
            dt = now - prev_ts
            if dt <= 0:
                continue
            result[name] = round(delta_uj / 1_000_000.0 / dt, 2)  # uJ -> J -> W
        return result