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
import httpx

from database import engine, Base
from schemas import (
    SessionCreate,
    SessionResponse,
    ReadingCreate,
    ReadingResponse,
    LogResponse,
    StatusResponse,
    PredictRequest,
    PredictResponse,
    ControlStartRequest,
    ControlStartResponse,
    ControlStatusResponse,
    ControlStopResponse,
    CollectionStatusResponse,
    ESPReadyRequest,
    ESPReadyResponse,
    CollectionCompleteRequest,
    CollectionCompleteResponse,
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
    session_id = await crud.create_session(body.device_id, body.label)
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


@app.delete("/api/readings/zero-conductivity")
async def delete_zero_conductivity_readings():
    """Delete all readings where conductivity = 0"""
    deleted_count = await crud.delete_zero_conductivity_readings()
    await log_to_db("INFO", "system", f"Deleted {deleted_count} readings with conductivity=0")
    return {"deleted": deleted_count}


@app.get("/api/status")
async def get_status():
    status = await crud.get_esp32_status()
    return status


@app.post("/api/esp/ready", response_model=ESPReadyResponse)
async def esp_ready(request: ESPReadyRequest):
    """
    ESP32 calls this on boot to signal it's connected and ready.
    Server stores status and broadcasts via WebSocket.
    """
    await crud.update_esp_status(request.device_id, "ready")
    await log_to_db("INFO", "esp32", f"Device {request.device_id} is ready")
    await manager.broadcast({"type": "status", "esp32_status": "ready"})
    return ESPReadyResponse(status="ok", message="Device registered")


@app.post("/api/esp/complete", response_model=CollectionCompleteResponse)
async def collection_complete(request: CollectionCompleteRequest):
    """
    ESP32 calls this when test mode collection completes.
    Server fetches readings, runs prediction, broadcasts results.
    """
    session_id = request.session_id
    await log_to_db("INFO", "esp32", f"Collection complete for session: {session_id}")
    
    # Fetch all readings for this session
    readings = await crud.get_session_readings(session_id, limit=500, offset=0)
    
    if not readings:
        await log_to_db("WARNING", "esp32", f"No readings found for session: {session_id}")
        return CollectionCompleteResponse(
            status="error",
            message="No readings found for session",
            classification="error"
        )
    
    # Validate we have enough readings for ML service (minimum 50 required)
    if len(readings) < 50:
        await log_to_db("WARNING", "esp32", f"Insufficient readings: {len(readings)} (need 50+)")
        
        # Broadcast error result to all connected clients
        await manager.broadcast({
            "type": "analysis_result",
            "session_id": session_id,
            "classification": "insufficient_data",
            "details": {
                "error": f"Insufficient readings: {len(readings)} (need 50+)",
                "readings_count": len(readings),
                "required": 50
            },
            "message": f"Need at least 50 readings for analysis. Collected: {len(readings)}"
        })
        
        return CollectionCompleteResponse(
            status="error",
            message=f"Insufficient readings: {len(readings)} (need 50+)",
            classification="insufficient_data"
        )
    
    await log_to_db("INFO", "esp32", f"Running prediction on {len(readings)} readings")
    
    # Convert to format expected by ML service
    sensor_readings = [
        {
            "conductivity": r["conductivity"],
            "temperature": r["temperature"],
            "humidity": r["humidity"],
            "timestamp": r["timestamp"]
        }
        for r in readings
    ]
    
    # Run prediction via ML service
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ML_SERVICE_URL}/api/predict",
                json={
                    "readings": sensor_readings,
                    "session_id": session_id
                },
                timeout=30.0
            )
            
            if response.status_code == 200:
                result = response.json()
                classification = result.get("classification", "unknown")
                
                # Broadcast results to all connected clients
                await manager.broadcast({
                    "type": "analysis_result",
                    "session_id": session_id,
                    "classification": classification.lower() if classification else "unknown",
                    "details": result
                })
                
                await log_to_db("INFO", "esp32", f"Analysis complete: {classification}")
                
                return CollectionCompleteResponse(
                    status="ok",
                    message="Analysis complete",
                    classification=classification
                )
            else:
                await log_to_db("ERROR", "esp32", f"ML service error: {response.status_code}")
                
                # Broadcast error to frontend
                await manager.broadcast({
                    "type": "analysis_result",
                    "session_id": session_id,
                    "classification": "error",
                    "details": { "error": f"ML service error: {response.status_code}" },
                    "message": f"ML service returned status {response.status_code}"
                })
                
                return CollectionCompleteResponse(
                    status="error",
                    message=f"ML service error: {response.status_code}",
                    classification="error"
                )
    except httpx.ConnectError:
        await log_to_db("ERROR", "esp32", "Cannot connect to ML service")
        
        # Broadcast error to frontend
        await manager.broadcast({
            "type": "analysis_result",
            "session_id": session_id,
            "classification": "unavailable",
            "details": { "error": "ML service unavailable" },
            "message": "Could not connect to ML service"
        })
        
        return CollectionCompleteResponse(
            status="error",
            message="ML service unavailable",
            classification="unavailable"
        )
    except Exception as e:
        await log_to_db("ERROR", "esp32", f"Analysis error: {str(e)}")
        
        # Broadcast error to frontend
        await manager.broadcast({
            "type": "analysis_result",
            "session_id": session_id,
            "classification": "error",
            "details": { "error": str(e) },
            "message": f"Analysis failed: {str(e)}"
        })
        
        return CollectionCompleteResponse(
            status="error",
            message=str(e),
            classification="error"
        )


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


# ============== ML Service Integration ==============

ML_SERVICE_URL = os.environ.get("ML_SERVICE_URL", "http://localhost:8001")


@app.get("/api/ml/health")
async def ml_health_check():
    """Check if ML service is available"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ML_SERVICE_URL}/health", timeout=5.0)
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "status": "unavailable",
                    "ml_service_url": ML_SERVICE_URL,
                    "error": f"ML service returned status {response.status_code}"
                }
    except httpx.ConnectError:
        return {
            "status": "unavailable",
            "ml_service_url": ML_SERVICE_URL,
            "error": "Cannot connect to ML service"
        }
    except httpx.TimeoutException:
        return {
            "status": "timeout",
            "ml_service_url": ML_SERVICE_URL,
            "error": "ML service timed out"
        }


@app.post("/api/predict", response_model=PredictResponse)
async def predict_anomaly(request: PredictRequest):
    """
    Run anomaly detection on sensor readings via ML service.
    
    Forwards readings to ML service and returns classification result.
    Falls back to 'unknown' if ML service is unavailable.
    """
    try:
        async with httpx.AsyncClient() as client:
            # Convert readings to dict format for ML service
            readings = [r.model_dump() for r in request.readings]
            
            # Build request payload
            payload = {
                "readings": readings, 
                "session_id": request.session_id
            }
            
            # Add dilution or concentration if provided
            if request.dilution_pct is not None:
                payload["dilution_pct"] = request.dilution_pct
            if request.concentration_pct is not None:
                payload["concentration_pct"] = request.concentration_pct
            
            response = await client.post(
                f"{ML_SERVICE_URL}/api/predict",
                json=payload,
                timeout=30.0
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 503:
                # ML service not ready
                logger.warning("ML service not ready, returning unknown")
                return PredictResponse(
                    classification="unknown",
                    features={"error": "ML models not trained"}
                )
            else:
                logger.error(f"ML service error: {response.status_code}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"ML service error: {response.text}"
                )
                
    except httpx.ConnectError:
        logger.error("Cannot connect to ML service")
        return PredictResponse(
            classification="unknown",
            features={"error": "ML service unavailable"}
        )
    except httpx.TimeoutException:
        logger.error("ML service timeout")
        return PredictResponse(
            classification="unknown",
            features={"error": "ML service timeout"}
        )


@app.post("/api/ml/retrain")
async def retrain_models():
    """Trigger model retraining on ML service"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ML_SERVICE_URL}/api/retrain",
                timeout=120.0  # Training can take time
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Retrain failed: {response.text}"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="ML service unavailable"
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="ML service retrain timed out"
        )


@app.get("/api/models/info")
async def models_info():
    """Get ML model information"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ML_SERVICE_URL}/api/models/info", timeout=5.0)
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "loaded": False,
                    "status": "unavailable",
                    "error": f"ML service returned status {response.status_code}"
                }
    except httpx.ConnectError:
        return {
            "loaded": False,
            "status": "unavailable",
            "error": "Cannot connect to ML service"
        }
    except httpx.TimeoutException:
        return {
            "loaded": False,
            "status": "timeout",
            "error": "ML service timed out"
        }


# ============== ESP32 Control Endpoints ==============

@app.get("/api/control/status")
async def control_status():
    """
    ESP32 polls this endpoint to check for commands.
    Returns the current command to execute.
    """
    command = await crud.get_control_command()
    return command


@app.post("/api/control/start", response_model=ControlStartResponse)
async def control_start(request: ControlStartRequest):
    """
    Start data collection (training or test mode).
    - Training mode: collects readings with label
    - Test mode: collects readings and triggers prediction
    """
    # Calculate label if dilution provided
    label = request.label
    if not label and (request.dilution_pct or request.concentration_pct):
        conc = request.concentration_pct or (100 - (request.dilution_pct or 0))
        dil = request.dilution_pct or (100 - (request.concentration_pct or 100))
        label = f"{conc}% concentration, {dil}% dilution"
    
    # Create session for this collection
    session_id = await crud.create_session(
        device_id="esp32-001",
        label=label or f"{request.mode} mode"
    )
    
    # Set command for ESP32
    command = "start_training" if request.mode == "training" else "start_test"
    await crud.set_control_command(
        command=command,
        mode=request.mode,
        duration=request.duration,
        label=label,
        session_id=session_id
    )
    
    await log_to_db("INFO", "control", f"Started {request.mode} mode: {label}")
    
    from datetime import datetime, timezone
    expected_completion = datetime.now(timezone.utc)
    from datetime import timedelta
    expected_completion += timedelta(seconds=request.duration)
    
    return ControlStartResponse(
        status="started",
        session_id=session_id,
        mode=request.mode,
        duration=request.duration,
        expected_completion=expected_completion
    )


@app.post("/api/control/stop", response_model=ControlStopResponse)
async def control_stop():
    """Stop data collection immediately"""
    await crud.set_control_command(command="stop", mode="idle", duration=0)
    await crud.clear_control_command()
    await log_to_db("INFO", "control", "Stopped data collection")
    
    return ControlStopResponse(
        status="stopped",
        message="Collection stopped successfully"
    )


@app.get("/api/control/collection/status", response_model=CollectionStatusResponse)
async def collection_status():
    """Get current collection status"""
    status = await crud.get_collection_status()
    
    # Calculate progress
    progress = 0
    if status.get("started_at") and status.get("duration"):
        from datetime import datetime, timezone
        started = datetime.fromisoformat(status["started_at"])
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()
        progress = min(int(elapsed), status["duration"])
    
    return CollectionStatusResponse(
        is_collecting=status.get("is_collecting", False),
        mode=status.get("mode"),
        progress=progress,
        target_duration=status.get("duration"),
        readings_collected=progress  # 1 reading per second
    )
