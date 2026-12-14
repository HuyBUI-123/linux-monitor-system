"""Command-line interface.

Usage:
    python -m monitor --once              # one snapshot (rates included)
    python -m monitor --watch             # snapshots every 2 seconds
    python -m monitor --watch -i 5 --pretty
    python -m monitor --serve             # run the web API server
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
        "--serve", action="store_true", help="run the web API server"
    )
    parser.add_argument(
        "--host", default="0.0.0.0", help="server bind address (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="server port (default: 8000)"
    )
    parser.add_argument(
        "-i",
        "--interval",
        type=float,
        default=2.0,
        help="seconds between samples (default: 2)",
    )
    parser.add_argument(
        "--pretty", action="store_true", help="pretty-print JSON"
    )
    args = parser.parse_args(argv)

    if not (args.once or args.watch or args.serve):
        parser.error("choose --once, --watch, or --serve")

    if args.serve:
        import uvicorn

        from .server import create_app

        app = create_app(interval=args.interval)
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
        return 0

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