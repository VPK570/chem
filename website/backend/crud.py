from sqlalchemy import select, func, and_, text
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone, timedelta
from models import Session, Reading, Log
from schemas import ReadingCreate
from database import SessionLocal
import time


def _ts_ms():
    return int(datetime.now(timezone.utc).timestamp() * 1000)


async def create_session(device_id: str | None = None, label: str | None = None) -> str:
    session_id = f"sess_{int(time.time() * 1000)}"
    async with SessionLocal() as db:
        session_obj = Session(id=session_id, device_id=device_id, label=label, status="active")
        db.add(session_obj)
        await db.commit()
    return session_id


async def create_reading(data: ReadingCreate) -> int:
    async with SessionLocal() as db:
        reading = Reading(
            session_id=data.session_id,
            timestamp=_ts_ms(),  # Use server time instead of ESP32 time
            conductivity=data.conductivity,
            temperature=data.temperature,
            humidity=data.humidity,
        )
        db.add(reading)
        await db.execute(
            Session.__table__.update()
            .where(Session.id == data.session_id)
            .values(status="active")
        )
        await db.commit()
        await db.refresh(reading)
        return reading.id


async def get_sessions() -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(
            select(Session.id, Session.created_at, Session.label, Session.status)
            .outerjoin(Reading, Session.id == Reading.session_id)
            .add_columns(func.count(Reading.id).label("reading_count"))
            .group_by(Session.id)
            .order_by(Session.created_at.desc())
        )
        rows = result.all()
        return [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "label": r.label,
                "status": r.status,
                "reading_count": r.reading_count,
            }
            for r in rows
        ]


async def get_session_readings(
    session_id: str, limit: int = 100, offset: int = 0
) -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(
            select(Reading)
            .where(Reading.session_id == session_id)
            .order_by(Reading.timestamp.asc())
            .offset(offset)
            .limit(limit)
        )
        readings = result.scalars().all()
        return [
            {
                "id": r.id,
                "session_id": r.session_id,
                "timestamp": r.timestamp,
                "received_at": r.received_at.isoformat() if r.received_at else None,
                "conductivity": r.conductivity,
                "temperature": r.temperature,
                "humidity": r.humidity,
            }
            for r in readings
        ]


async def get_logs(limit: int = 100, level_filter: str | None = None) -> list[dict]:
    async with SessionLocal() as db:
        query = select(Log).order_by(Log.created_at.desc()).limit(limit)
        if level_filter:
            query = query.where(Log.level == level_filter)
        result = await db.execute(query)
        logs = result.scalars().all()
        return [
            {
                "id": l.id,
                "created_at": l.created_at.isoformat() if l.created_at else None,
                "level": l.level,
                "source": l.source,
                "message": l.message,
            }
            for l in logs
        ]


async def get_esp32_status() -> dict:
    # First check the ready signal store (updated by /api/esp/ready)
    if _esp_status_store:
        info = list(_esp_status_store.values())[0]
        return {
            "esp32_status": info.get("status", "disconnected"),
            "last_seen_ms": info.get("last_seen_ms"),
            "active_session_id": None,
        }
    
    # Fallback: check last reading timestamp
    async with SessionLocal() as db:
        result = await db.execute(
            select(Reading.timestamp, Reading.session_id)
            .order_by(Reading.timestamp.desc())
            .limit(1)
        )
        row = result.first()
        if not row:
            return {
                "esp32_status": "disconnected",
                "last_seen_ms": None,
                "active_session_id": None,
            }

        last_ts = row.timestamp
        active_sid = row.session_id
        now_ms = _ts_ms()
        diff_s = (now_ms - last_ts) / 1000

        if diff_s <= 5:
            status = "connected"
        elif diff_s <= 30:
            status = "idle"
        else:
            status = "disconnected"

        return {
            "esp32_status": status,
            "last_seen_ms": last_ts,
            "active_session_id": active_sid,
        }


# Simple in-memory ESP status tracking
_esp_status_store: dict = {}


async def update_esp_status(device_id: str, status: str):
    """Update ESP32 connection status (called on /api/esp/ready)"""
    _esp_status_store[device_id] = {
        "status": status,
        "last_seen_ms": _ts_ms(),
    }


async def get_esp32_status_v2() -> dict:
    """Get ESP32 status including ready signal"""
    if not _esp_status_store:
        return {"esp32_status": "disconnected"}
    
    info = list(_esp_status_store.values())[0]
    return {
        "esp32_status": info.get("status", "disconnected"),
        "last_seen_ms": info.get("last_seen_ms"),
    }


async def update_stale_sessions():
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=30)
    async with SessionLocal() as db:
        result = await db.execute(
            select(Session.id)
            .outerjoin(Reading, Session.id == Reading.session_id)
            .where(Session.status == "active")
            .group_by(Session.id)
            .having(
                func.max(Reading.timestamp).is_(None)
                | (func.max(Reading.timestamp) < (cutoff.timestamp() * 1000))
            )
        )
        stale_ids = result.scalars().all()
        if stale_ids:
            await db.execute(
                Session.__table__.update()
                .where(Session.id.in_(stale_ids))
                .values(status="completed")
            )
            await db.commit()
    return stale_ids


async def get_last_readings(limit: int = 10) -> list[dict]:
    async with SessionLocal() as db:
        latest_session_result = await db.execute(
            select(Session.id)
            .where(Session.status == "active")
            .order_by(Session.created_at.desc())
            .limit(1)
        )
        latest_session = latest_session_result.scalar_one_or_none()

        if not latest_session:
            result = await db.execute(
                select(Reading).order_by(Reading.timestamp.desc()).limit(limit)
            )
        else:
            result = await db.execute(
                select(Reading)
                .where(Reading.session_id == latest_session)
                .order_by(Reading.timestamp.desc())
                .limit(limit)
            )

        readings = result.scalars().all()
        readings = list(reversed(readings))
        return [
            {
                "id": r.id,
                "session_id": r.session_id,
                "timestamp": r.timestamp,
                "received_at": r.received_at.isoformat() if r.received_at else None,
                "conductivity": r.conductivity,
                "temperature": r.temperature,
                "humidity": r.humidity,
            }
            for r in readings
        ]


async def get_last_seen_for_session(session_id: str) -> int | None:
    async with SessionLocal() as db:
        result = await db.execute(
            select(func.max(Reading.timestamp)).where(
                Reading.session_id == session_id
            )
        )
        return result.scalar_one_or_none()


async def get_logs_paginated(
    limit: int = 50,
    offset: int = 0,
    level: str | None = None,
    source: str | None = None,
    search: str | None = None
) -> list[dict]:
    async with SessionLocal() as db:
        query = select(Log).order_by(Log.created_at.desc())
        if level:
            query = query.where(Log.level == level)
        if source:
            query = query.where(Log.source == source)
        if search:
            query = query.where(Log.message.ilike(f"%{search}%"))
        query = query.offset(offset).limit(limit)
        result = await db.execute(query)
        logs = result.scalars().all()
        return [
            {
                "id": l.id,
                "created_at": l.created_at.isoformat() if l.created_at else None,
                "level": l.level,
                "source": l.source,
                "message": l.message,
            }
            for l in logs
        ]


async def count_logs(
    level: str | None = None,
    source: str | None = None,
    search: str | None = None
) -> int:
    async with SessionLocal() as db:
        query = select(func.count(Log.id))
        if level:
            query = query.where(Log.level == level)
        if source:
            query = query.where(Log.source == source)
        if search:
            query = query.where(Log.message.ilike(f"%{search}%"))
        result = await db.execute(query)
        return result.scalar_one() or 0


async def execute_select(sql: str) -> dict:
    start = time.perf_counter()
    async with SessionLocal() as db:
        result = await db.execute(text(sql))
        rows = result.mappings().all()
        exec_time_ms = (time.perf_counter() - start) * 1000
        if not rows:
            return {
                "columns": [],
                "rows": [],
                "row_count": 0,
                "exec_time_ms": round(exec_time_ms, 2)
            }
        columns = list(rows[0].keys())
        serialized_rows = []
        for row in rows:
            serialized_row = {}
            for col in columns:
                val = row[col]
                if isinstance(val, datetime):
                    serialized_row[col] = val.isoformat()
                elif val is None:
                    serialized_row[col] = None
                elif isinstance(val, float):
                    serialized_row[col] = float(val)
                else:
                    serialized_row[col] = val
            serialized_rows.append(serialized_row)
        return {
            "columns": columns,
            "rows": serialized_rows,
            "row_count": len(serialized_rows),
            "exec_time_ms": round(exec_time_ms, 2)
        }


async def delete_zero_conductivity_readings() -> int:
    async with SessionLocal() as db:
        result = await db.execute(
            text("DELETE FROM readings WHERE conductivity = 0")
        )
        await db.commit()
        return result.rowcount


async def get_table_info() -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        )
        tables = [r[0] for r in result.all()]
        table_info = []
        for table_name in tables:
            col_result = await db.execute(text(f"PRAGMA table_info({table_name})"))
            cols = [
                {
                    "name": c[1],
                    "type": c[2],
                    "nullable": not c[3],
                    "default": c[4]
                }
                for c in col_result.all()
            ]
            table_info.append({"name": table_name, "columns": cols})
        return table_info


# ── Control State Management ───────────────────────────────────

_control_state = {
    "command": "none",
    "mode": None,
    "duration": 60,
    "label": None,
    "started_at": None,
    "session_id": None,
    "is_collecting": False
}


async def set_control_command(command: str, mode: str, duration: int, label: str = None, session_id: str = None):
    """Set the command for ESP32 to execute"""
    _control_state["command"] = command
    _control_state["mode"] = mode
    _control_state["duration"] = duration
    _control_state["label"] = label
    _control_state["session_id"] = session_id
    _control_state["started_at"] = datetime.now(timezone.utc).isoformat() if command != "none" else None
    _control_state["is_collecting"] = command in ["start_training", "start_test"]


async def get_control_command() -> dict:
    """Get the current command for ESP32 to execute"""
    return {
        "command": _control_state["command"],
        "mode": _control_state.get("mode"),
        "duration": _control_state.get("duration"),
        "label": _control_state.get("label"),
        "started_at": _control_state.get("started_at")
    }


async def clear_control_command():
    """Clear the command after ESP32 acknowledges"""
    _control_state["command"] = "none"
    _control_state["mode"] = None
    _control_state["label"] = None
    _control_state["is_collecting"] = False


async def get_collection_status() -> dict:
    """Get current collection status"""
    return {
        "is_collecting": _control_state["is_collecting"],
        "mode": _control_state.get("mode"),
        "started_at": _control_state.get("started_at"),
        "duration": _control_state.get("duration"),
        "session_id": _control_state.get("session_id")
    }
