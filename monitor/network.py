"""Network statistics: per-interface counters and addresses.

Only *physical* interfaces are reported (PCI/USB NICs — i.e. Ethernet and
WiFi). Virtual interfaces (lo, docker0, veth*, br-*, VPN/tunnel devices
like tailscale0/zt*/CloudflareWARP) are skipped: on Linux a physical NIC
has a `device` symlink under /sys/class/net/<iface>/ pointing at its
hardware, virtual ones don't.

Throughput rates are computed by the collector (they need two snapshots);
this module only provides raw cumulative counters.
"""

import os
import socket
from typing import Dict

import psutil

NET_PATH = "/sys/class/net"


def _is_physical(name: str) -> bool:
    """True if the interface is backed by real hardware (PCI/USB)."""
    return os.path.exists(os.path.join(NET_PATH, name, "device"))


def _kind(name: str) -> str:
    """'wifi' for wireless interfaces, 'ethernet' otherwise."""
    if os.path.isdir(os.path.join(NET_PATH, name, "wireless")):
        return "wifi"
    return "ethernet"


def collect_network() -> Dict:
    counters = psutil.net_io_counters(pernic=True)
    addrs = psutil.net_if_addrs()
    interfaces: Dict[str, Dict] = {}
    for name, c in counters.items():
        if not _is_physical(name):
            continue
        ipv4 = None
        for addr in addrs.get(name, []):
            if addr.family == socket.AF_INET:
                ipv4 = addr.address
                break
        interfaces[name] = {
            "kind": _kind(name),
            "bytes_sent": c.bytes_sent,
            "bytes_recv": c.bytes_recv,
            "packets_sent": c.packets_sent,
            "packets_recv": c.packets_recv,
            "errin": c.errin,
            "errout": c.errout,
            "dropin": c.dropin,
            "dropout": c.dropout,
            "ipv4": ipv4,
        }
    return {"interfaces": interfaces}