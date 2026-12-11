"""System memory statistics (RAM + swap)."""

from typing import Dict

import psutil


def collect_memory() -> Dict:
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    return {
        "total_bytes": vm.total,
        "used_bytes": vm.used,
        "available_bytes": vm.available,
        "percent": vm.percent,
        "cached_bytes": getattr(vm, "cached", None),
        "buffers_bytes": getattr(vm, "buffers", None),
        "swap_total_bytes": sw.total,
        "swap_used_bytes": sw.used,
        "swap_percent": sw.percent,
    }