"""Command-line interface for testing the collector.

Usage:
    python -m monitor --once              # one snapshot (rates included)
    python -m monitor --watch             # snapshots every 2 seconds
    python -m monitor --watch -i 5 --pretty
"""

import argparse
import json
import sys
import time

from .collector import StatsCollector


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="monitor", description="Linux system stats collector"
    )
    parser.add_argument(
        "--once", action="store_true", help="print a single snapshot and exit"
    )
    parser.add_argument(
        "--watch", action="store_true", help="keep printing snapshots"
    )
    parser.add_argument(
        "-i",
        "--interval",
        type=float,
        default=2.0,
        help="seconds between snapshots (default: 2)",
    )
    parser.add_argument(
        "--pretty", action="store_true", help="pretty-print JSON"
    )
    args = parser.parse_args(argv)

    if not args.once and not args.watch:
        parser.error("choose --once or --watch")

    collector = StatsCollector()

    def emit(snapshot):
        if args.pretty:
            print(json.dumps(snapshot, indent=2))
        else:
            print(json.dumps(snapshot, separators=(",", ":")))
        sys.stdout.flush()

    if args.once:
        # Take two snapshots so rate fields (net/disk/power) are populated.
        collector.collect()
        time.sleep(args.interval)
        emit(collector.collect())
        return 0

    try:
        while True:
            emit(collector.collect())
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0