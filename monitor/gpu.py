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
        gpus = []
        for i in range(pynvml.nvmlDeviceGetCount()):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu = {
                "index": i,
                "name": name,
                "temperature_c": pynvml.nvmlDeviceGetTemperature(
                    handle, pynvml.NVML_TEMPERATURE_GPU
                ),
                "utilization_percent": util.gpu,
                "memory_utilization_percent": util.memory,
                "power_watts": round(pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0, 1),
                "power_limit_watts": None,
                "vram_used_bytes": mem.used,
                "vram_total_bytes": mem.total,
            }
            try:
                gpu["power_limit_watts"] = round(
                    pynvml.nvmlDeviceGetPowerManagementLimit(handle) / 1000.0, 1
                )
            except Exception:
                pass  # not all GPUs expose the power limit
            gpus.append(gpu)
        return {"available": True, "backend": "nvidia", "gpus": gpus, "note": None}
    except Exception:
        return None
    finally:
        pynvml.nvmlShutdown()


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
    return {"available": True, "backend": "amdgpu-sysfs", "gpus": gpus, "note": None}