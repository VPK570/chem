from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone, timedelta
from models import Session, Reading, Log
from schemas import ReadingCreate
from database import SessionLocal
import time


def _ts_ms():
    return int(datetime.now(timezone.utc).timestamp() * 1000)


async def create_session(device_id: str | None = None) -> str:
    session_id = f"sess_{int(time.time() * 1000)}"
    async with SessionLocal() as db:
        session_obj = Session(id=session_id, device_id=device_id, status="active")
        db.add(session_obj)
        await db.commit()
    return session_id


async def create_reading(data: ReadingCreate) -> int:
    async with SessionLocal() as db:
        reading = Reading(
            session_id=data.session_id,
            timestamp=data.timestamp,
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
                "created_at": r.created_at,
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
                "received_at": r.received_at,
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
                "created_at": l.created_at,
                "level": l.level,
                "source": l.source,
                "message": l.message,
            }
            for l in logs
        ]


async def get_esp32_status() -> dict:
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
        stale_ids = [r.id for r in result.scalars().all()]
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
                "received_at": r.received_at,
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
