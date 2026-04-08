from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional


class SessionCreate(BaseModel):
    device_id: Optional[str] = None


class SessionResponse(BaseModel):
    id: str
    created_at: datetime
    label: Optional[str]
    status: str
    reading_count: int

    model_config = ConfigDict(from_attributes=True)


class ReadingCreate(BaseModel):
    session_id: str
    timestamp: int
    conductivity: float
    temperature: float
    humidity: float


class ReadingResponse(BaseModel):
    id: int
    session_id: str
    timestamp: int
    received_at: datetime
    conductivity: float
    temperature: float
    humidity: float

    model_config = ConfigDict(from_attributes=True)


class LogResponse(BaseModel):
    id: int
    created_at: datetime
    level: str
    source: str
    message: str

    model_config = ConfigDict(from_attributes=True)


class StatusResponse(BaseModel):
    esp32_status: str
    last_seen_ms: Optional[int]
    active_session_id: Optional[str]
