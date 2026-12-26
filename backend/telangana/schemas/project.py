"""Validated Telangana project extraction payload."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TelanganaProjectRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rera_id: str = Field(min_length=1, max_length=100)
    project_name: Optional[str] = Field(default=None, max_length=500)
    promoter_name: Optional[str] = Field(default=None, max_length=500)
    registration_status: Optional[str] = Field(default=None, max_length=120)
    registration_date: Optional[date] = None
    commencement_date: Optional[date] = None
    proposed_completion_date: Optional[date] = None
    district: Optional[str] = Field(default=None, max_length=150)
    mandal: Optional[str] = Field(default=None, max_length=150)
    village: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = None
    pincode: Optional[str] = Field(default=None, max_length=20)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    certificate_registration_id: Optional[str] = Field(default=None, max_length=100)
    certificate_commencement_date: Optional[date] = None
    certificate_end_date: Optional[date] = None
    certificate_date: Optional[date] = None
    certificate_url: Optional[str] = None
    source_url: Optional[str] = None
    total_buildings: Optional[int] = None
    total_apartments: Optional[int] = None
    booked_apartments: Optional[int] = None
    total_saleable_area_sqft: Optional[float] = None
    promoter_details: Optional[Dict[str, Any]] = None
    building_details: Optional[Any] = None
    plot_details: Optional[Any] = None
    bhk_saleable_area: Optional[Any] = None
    past_experience: Optional[Any] = None
    raw_data: Optional[Dict[str, Any]] = None
    extraction_error: Optional[str] = None
