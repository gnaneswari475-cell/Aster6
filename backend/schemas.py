from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field


class HazardCreate(BaseModel):
    hazard_type: str = Field(min_length=2, max_length=100)
    detection_confidence: float = Field(ge=0, le=1)
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    risk_score: float = Field(ge=0, le=100)
    risk_category: Literal["LOW", "MEDIUM", "HIGH"]

    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    location_source: Literal[
        "gps_track", "simulated", "unavailable"
    ] = "unavailable"

    gps_accuracy_m: Optional[float] = Field(default=None, ge=0)
    video_timestamp_seconds: Optional[float] = Field(default=None, ge=0)

    explanation: list[str] = Field(default_factory=list)

    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class HazardResponse(BaseModel):
    id: int
    hazard_type: str
    detection_confidence: float
    severity: str
    risk_score: float
    risk_category: str
    latitude: Optional[float]
    longitude: Optional[float]
    location_source: str
    gps_accuracy_m: Optional[float]
    video_timestamp_seconds: Optional[float]
    explanation: list[str]
    report_status: str
    detected_at: str


class SeverityObservations(BaseModel):
    LOW: int = Field(default=0, ge=0)
    MEDIUM: int = Field(default=0, ge=0)
    HIGH: int = Field(default=0, ge=0)
    UNKNOWN: int = Field(default=0, ge=0)


class AIHazardRecord(BaseModel):
    tracker_id: int = Field(ge=0)
    hazard_type: str = Field(min_length=2, max_length=100)
    detection_confidence: float = Field(ge=0, le=1)

    severity: Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]
    dominant_severity: Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]

    severity_observations: SeverityObservations

    first_detected_frame: int = Field(ge=0)
    last_detected_frame: int = Field(ge=0)

    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    location_source: str = "unavailable"


class AIProcessingMetadata(BaseModel):
    total_frames: int = Field(gt=0)
    total_detections: int = Field(ge=0)
    unique_hazards: int = Field(ge=0)


class AIBatchCreate(BaseModel):
    source_video: str = Field(min_length=1)
    processing_metadata: AIProcessingMetadata
    hazards: list[AIHazardRecord] = Field(min_length=1, max_length=5000)


class AIBatchResponse(BaseModel):
    batch_id: int
    source_video: str
    total_frames: int
    total_detections: int
    unique_hazards: int
    message: str

