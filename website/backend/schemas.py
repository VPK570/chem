from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional, List


class SessionCreate(BaseModel):
    label: Optional[str] = None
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


class SensorReadingInput(BaseModel):
    conductivity: float
    temperature: float
    humidity: float
    timestamp: Optional[int] = None


class PredictRequest(BaseModel):
    readings: List[SensorReadingInput]
    session_id: Optional[str] = None
    dilution_pct: Optional[float] = None
    concentration_pct: Optional[float] = None


class PredictResponse(BaseModel):
    classification: str
    lof_score: Optional[float] = None
    lof_decision: Optional[str] = None
    ocsvm_score: Optional[float] = None
    ocsvm_decision: Optional[str] = None
    threshold_lof: Optional[float] = None
    threshold_ocsvm: Optional[float] = None
    features: Optional[dict] = None
    input_dilution_pct: Optional[float] = None
    input_concentration_pct: Optional[float] = None


# ── Control Schemas ────────────────────────────────────────────

class ControlStartRequest(BaseModel):
    mode: str = Field(..., description="Mode: 'training' or 'test'")
    duration: int = Field(60, ge=30, le=120, description="Duration in seconds")
    dilution_pct: Optional[float] = Field(None, ge=0, le=100, description="Dilution percentage")
    concentration_pct: Optional[float] = Field(None, ge=0, le=100, description="Concentration percentage")
    label: Optional[str] = Field(None, description="Label for training data")


class ControlStartResponse(BaseModel):
    status: str
    session_id: str
    mode: str
    duration: int
    expected_completion: datetime


class ControlStatusResponse(BaseModel):
    command: str
    mode: Optional[str] = None
    duration: Optional[int] = None
    label: Optional[str] = None
    started_at: Optional[datetime] = None


class ControlStopResponse(BaseModel):
    status: str
    message: str


class CollectionStatusResponse(BaseModel):
    is_collecting: bool
    mode: Optional[str] = None
    progress: Optional[int] = None  # seconds elapsed
    target_duration: Optional[int] = None
    readings_collected: Optional[int] = None


# ── ESP Ready Schemas ───────────────────────────────────────────
class ESPReadyRequest(BaseModel):
    device_id: str


class ESPReadyResponse(BaseModel):
    status: str
    message: str


# ── Collection Complete Schemas ─────────────────────────────────
class CollectionCompleteRequest(BaseModel):
    session_id: str
    device_id: str


class CollectionCompleteResponse(BaseModel):
    status: str
    message: str
    classification: Optional[str] = None
