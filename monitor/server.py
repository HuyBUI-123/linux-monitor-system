"""FastAPI server: REST + WebSocket API over the stats collector.

Run with:  python -m monitor --serve [--host 0.0.0.0] [--port 8000]

Endpoints:
  GET /api/v1/health           liveness + sampler status
  GET /api/v1/summary          compact, machine-readable payload (raw units)
  GET /api/v1/esp32            display-ready payload (fixed units, pre-rounded)
  GET /api/v1/stats            full latest snapshot
  GET /api/v1/history?limit=N  rolling recent summaries
  WS  /ws                      pushes the full snapshot every sample
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .collector import StatsCollector
from .sampler import HistoryBuffer, Sampler, StatsHolder

# How often the WebSocket handler checks for a new sample (seconds).
_WS_POLL_INTERVAL = 0.25


def create_app(interval: float = 2.0, history_size: int = 900) -> FastAPI:
    collector = StatsCollector()
    holder = StatsHolder()
    history = HistoryBuffer(maxlen=history_size)
    sampler = Sampler(collector, holder, history, interval)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        sampler.start()
        yield
        sampler.stop()

    app = FastAPI(title="linux-monitor", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # local tool; tighten if ever exposed publicly
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health")
    def health():
        pair = holder.get()
        return {
            "status": "ok",
            "sampler_running": sampler.is_alive(),
            "last_sample_ts": pair[0]["timestamp"] if pair else None,
        }

    @app.get("/api/v1/summary")
    def summary():
        pair = holder.get()
        if pair is None:
            raise HTTPException(status_code=503, detail="no data yet")
        return pair[1]

    @app.get("/api/v1/esp32")
    def esp32():
        pair = holder.get()
        if pair is None:
            raise HTTPException(status_code=503, detail="no data yet")
        return pair[2]

    @app.get("/api/v1/stats")
    def stats():
        pair = holder.get()
        if pair is None:
            raise HTTPException(status_code=503, detail="no data yet")
        return pair[0]

    @app.get("/api/v1/history")
    def history_endpoint(limit: Optional[int] = None):
        samples = history.as_list()
        if limit is not None and limit > 0:
            samples = samples[-limit:]
        return {"count": len(samples), "samples": samples}

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        last_ts = None
        try:
            while True:
                pair = holder.get()
                if pair is not None and pair[0]["timestamp"] != last_ts:
                    last_ts = pair[0]["timestamp"]
                    await websocket.send_json(pair[0])
                await asyncio.sleep(_WS_POLL_INTERVAL)
        except (WebSocketDisconnect, RuntimeError):
            pass  # client went away

    return app