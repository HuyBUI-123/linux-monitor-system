"""GPU statistics.

Backends, tried in order:
  1. NVIDIA -> NVML via the `nvidia-ml-py` package
               (temp, utilization, power draw, VRAM used/total)
  2. AMD    -> amdgpu sysfs interface
               (temp, utilization, power draw, VRAM used/total)
Each backend returns None when it cannot serve any GPU, so detection is
just "first backend that returns something wins".
"""

import glob
import os
import re
from typing import Dict, Optional

from .utils import read_int

_CARD_RE = re.compile(r"^card\d+$")


def collect_gpu() -> Dict:
    """Collect stats from whichever GPU backend is available."""
    for backend in (_collect_nvidia, _collect_amd):
        result = backend()
        if result:
            return result
    return {
        "available": False,
        "backend": None,
        "gpus": [],
        "errors": [],
        "note": "No supported GPU detected (NVIDIA via NVML or AMD via amdgpu sysfs).",
    }


def _collect_nvidia() -> Optional[Dict]:
    try:
        import pynvml
    except ImportError:
        return None
    try:
        pynvml.nvmlInit()
    except Exception:
        return None  # no NVIDIA driver / no NVIDIA GPU
    try:
        count = pynvml.nvmlDeviceGetCount()
        if count == 0:
            return None
        gpus = []
        errors: list = []
        for i in range(count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            gpu: Dict = {"index": i, "name": None}
            # Every stat is queried independently: one unsupported query
            # (e.g. power draw on some cards) must not kill the whole GPU.
            gpu["name"] = _nvml_try(errors, f"gpu{i}.name", pynvml.nvmlDeviceGetName, handle)
            if isinstance(gpu["name"], bytes):
                gpu["name"] = gpu["name"].decode("utf-8", "replace")
            gpu["temperature_c"] = _nvml_try(
                errors, f"gpu{i}.temperature",
                lambda h=handle: pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU),
            )
            util = _nvml_try(
                errors, f"gpu{i}.utilization", pynvml.nvmlDeviceGetUtilizationRates, handle
            )
            gpu["utilization_percent"] = getattr(util, "gpu", None)
            gpu["memory_utilization_percent"] = getattr(util, "memory", None)
            power_mw = _nvml_try(
                errors, f"gpu{i}.power", pynvml.nvmlDeviceGetPowerUsage, handle
            )
            gpu["power_watts"] = round(power_mw / 1000.0, 1) if power_mw is not None else None
            limit_mw = _nvml_try(
                errors, f"gpu{i}.power_limit", pynvml.nvmlDeviceGetPowerManagementLimit, handle
            )
            gpu["power_limit_watts"] = round(limit_mw / 1000.0, 1) if limit_mw is not None else None
            mem = _nvml_try(
                errors, f"gpu{i}.memory", pynvml.nvmlDeviceGetMemoryInfo, handle
            )
            gpu["vram_used_bytes"] = getattr(mem, "used", None)
            gpu["vram_total_bytes"] = getattr(mem, "total", None)
            gpus.append(gpu)
        return {
            "available": True,
            "backend": "nvidia",
            "gpus": gpus,
            "errors": errors,
            "note": None,
        }
    finally:
        pynvml.nvmlShutdown()


def _nvml_try(errors: list, label: str, fn, *args):
    """Call an NVML function; on failure record the error and return None."""
    try:
        return fn(*args)
    except Exception as exc:
        errors.append(f"{label}: {type(exc).__name__}: {exc}")
        return None


def _collect_amd() -> Optional[Dict]:
    gpus = []
    for card in sorted(glob.glob("/sys/class/drm/card*")):
        if not _CARD_RE.match(os.path.basename(card)):
            continue  # skip connector entries like card0-DP-1
        dev = os.path.join(card, "device")
        busy = read_int(os.path.join(dev, "gpu_busy_percent"))
        if busy is None:
            continue  # not an amdgpu device (or kernel too old)
        temp = read_int(os.path.join(dev, "temp1_input"))          # millidegrees C
        power_uw = read_int(os.path.join(dev, "power1_average"))   # microwatts
        gpus.append(
            {
                "index": len(gpus),
                "name": f"{os.path.basename(card)} (amdgpu)",
                "temperature_c": round(temp / 1000.0, 1) if temp is not None else None,
                "utilization_percent": busy,
                "memory_utilization_percent": None,
                "power_watts": round(power_uw / 1_000_000.0, 1) if power_uw is not None else None,
                "power_limit_watts": None,
                "vram_used_bytes": read_int(os.path.join(dev, "mem_info_vram_used")),
                "vram_total_bytes": read_int(os.path.join(dev, "mem_info_vram_total")),
            }
        )
    if not gpus:
        return None
    return {
        "available": True,
        "backend": "amdgpu-sysfs",
        "gpus": gpus,
        "errors": [],
        "note": None,
    }