from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from contextlib import asynccontextmanager
import asyncio
import logging
import os
import json
import re

from database import engine, Base
from schemas import (
    SessionCreate,
    SessionResponse,
    ReadingCreate,
    ReadingResponse,
    LogResponse,
    StatusResponse,
)
import crud
from websocket_manager import manager
from logger import setup_logging, log_to_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    sync_engine_url = str(engine.url).replace("+aiosqlite", "")
    from sqlalchemy import create_engine as create_sync_engine

    sync_engine = create_sync_engine(sync_engine_url)
    Base.metadata.create_all(sync_engine)

    setup_logging()
    await log_to_db("INFO", "system", "Server started, database initialized")

    models_dir = os.path.join(os.path.dirname(__file__), "models")
    if not os.path.exists(models_dir) or not any(
        f.endswith((".pkl", ".joblib", ".onnx")) for f in os.listdir(models_dir)
    ):
        logger.info("ML models not loaded")

    heartbeat_task = asyncio.create_task(heartbeat_loop())

    yield

    heartbeat_task.cancel()
    try:
        await heartbeat_task
    except asyncio.CancelledError:
        pass


async def heartbeat_loop():
    while True:
        try:
            stale = await crud.update_stale_sessions()
            if stale:
                logger.info(f"Marked {len(stale)} sessions as completed: {stale}")
            status = await crud.get_esp32_status()
            if status["esp32_status"] == "disconnected":
                await manager.broadcast(
                    {"type": "status", "esp32_status": "disconnected"}
                )
        except Exception as e:
            logger.error(f"Heartbeat error: {e}")
        await asyncio.sleep(5)


app = FastAPI(title="Soil Sensor API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}")
    await log_to_db("ERROR", "server", str(exc))
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    body = await request.body()
    raw_body = body.decode("utf-8", errors="replace")
    error_msg = f"Validation error: {exc.errors()}. Raw body: {raw_body[:500]}"
    logger.error(error_msg)
    await log_to_db("ERROR", "server", error_msg)
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "raw_body": raw_body[:500]},
    )


@app.post("/api/sessions")
async def create_session(body: SessionCreate):
    session_id = await crud.create_session(body.device_id)
    await log_to_db("INFO", "esp32", f"Session created: {session_id}")
    return {"session_id": session_id}


@app.post("/api/readings")
async def create_reading(reading: ReadingCreate):
    reading_id = await crud.create_reading(reading)
    log_msg = (
        f"Reading received: session={reading.session_id}, "
        f"temp={reading.temperature}, hum={reading.humidity}, "
        f"cond={reading.conductivity}"
    )
    logger.info(log_msg)
    await log_to_db("INFO", "esp32", log_msg)
    await manager.broadcast({"type": "reading", "data": reading.model_dump()})
    return {"status": "ok", "reading_id": reading_id}


@app.get("/api/sessions")
async def get_sessions():
    sessions = await crud.get_sessions()
    return {"sessions": sessions}


@app.get("/api/sessions/{session_id}/readings")
async def get_session_readings(session_id: str, limit: int = 100, offset: int = 0):
    readings = await crud.get_session_readings(session_id, limit, offset)
    return {"readings": readings}


@app.get("/api/logs")
async def get_logs(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    level: str = None,
    source: str = None,
    search: str = None,
):
    logs = await crud.get_logs_paginated(limit, offset, level, source, search)
    total = await crud.count_logs(level, source, search)
    return {"logs": logs, "total": total, "limit": limit, "offset": offset}


# ─── Read-only SQL explorer ────────────────────────────────────────────────────
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|REPLACE|ATTACH|DETACH|PRAGMA\s+\w+\s*=)\b",
    re.IGNORECASE,
)


@app.post("/api/db/query")
async def run_sql_query(body: dict):
    sql = (body.get("sql") or "").strip()
    if not sql:
        raise HTTPException(status_code=400, detail="SQL query is required")
    if _FORBIDDEN.search(sql):
        raise HTTPException(
            status_code=403,
            detail="Only SELECT statements are allowed. Mutations are prohibited.",
        )
    if not re.match(r"^\s*SELECT\b", sql, re.IGNORECASE):
        raise HTTPException(
            status_code=403,
            detail="Only SELECT statements are allowed.",
        )
    try:
        result = await crud.execute_select(sql)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/db/tables")
async def list_tables():
    tables = await crud.get_table_info()
    return {"tables": tables}


@app.get("/api/status")
async def get_status():
    status = await crud.get_esp32_status()
    return status


@app.websocket("/ws/sensor-data")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        last_readings = await crud.get_last_readings(limit=10)
        if last_readings:
            await manager.send_history(websocket, last_readings)

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await manager.disconnect(websocket)
