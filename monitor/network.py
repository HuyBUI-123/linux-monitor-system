"""Network statistics: per-interface counters and addresses.

Throughput rates are computed by the collector (they need two snapshots);
this module only provides raw cumulative counters.
"""

import socket
from typing import Dict

import psutil


def collect_network() -> Dict:
    counters = psutil.net_io_counters(pernic=True)
    addrs = psutil.net_if_addrs()
    interfaces: Dict[str, Dict] = {}
    for name, c in counters.items():
        ipv4 = None
        for addr in addrs.get(name, []):
            if addr.family == socket.AF_INET:
                ipv4 = addr.address
                break
        interfaces[name] = {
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