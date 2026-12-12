"""Disk statistics: per-device I/O counters and partition usage.

As with network, throughput rates are computed by the collector from
consecutive snapshots of the raw counters below.

"""

import re
from typing import Dict

import psutil

# Whole-disk device names: sda/hda/vda/xda (no trailing digits),
# nvme0n1, mmcblk0. Excludes partitions, loop, dm-*, etc.
_DISK_RE = re.compile(
    r"^(sd[a-z]+|hd[a-z]+|vd[a-z]+|xvd[a-z]+|nvme\d+n\d+|mmcblk\d+)$"
)

# Filesystem types that aren't useful to report on.
_SKIP_FSTYPES = {"", "squashfs", "tmpfs", "devtmpfs", "iso9660"}


def collect_disk_io() -> Dict:
    """Cumulative read/write counters per physical block device."""
    counters = psutil.disk_io_counters(perdisk=True)
    return {
        name: {
            "read_bytes": c.read_bytes,
            "write_bytes": c.write_bytes,
            "read_count": c.read_count,
            "write_count": c.write_count,
            "read_time_ms": c.read_time,
            "write_time_ms": c.write_time,
        }
        for name, c in counters.items()
        if _DISK_RE.match(name)
    }


def collect_partitions() -> Dict:
    """Mounted partitions with usage (capacity) info."""
    partitions = []
    for part in psutil.disk_partitions(all=False):
        if part.fstype in _SKIP_FSTYPES:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        partitions.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_bytes": usage.total,
                "used_bytes": usage.used,
                "free_bytes": usage.free,
                "percent": usage.percent,
            }
        )
    return {"partitions": partitions}