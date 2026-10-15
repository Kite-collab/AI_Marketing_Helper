"""Pydantic schemas for Business and BusinessDNA."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl, field_validator, model_validator


class BusinessDNA(BaseModel):
    """Validated, normalized snapshot of business information for an analysis run."""

    name: str
    industry: str
    location: str
    target_customer: str
    products_services: str
    primary_goal: str

    # Optional
    description: Optional[str] = None
    known_competitors: Optional[str] = None
    current_positioning: Optional[str] = None
    price_range: Optional[str] = None
    constraints: Optional[str] = None
    website_url: Optional[str] = None
    additional_context: Optional[str] = None

    @field_validator("name", "industry", "location", "target_customer", "products_services", "primary_goal")
    @classmethod
    def must_not_be_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("This field must not be blank.")
        return v.strip()

    @field_validator("description", "known_competitors", "current_positioning",
                     "price_range", "constraints", "additional_context", mode="before")
    @classmethod
    def strip_optional(cls, v):
        if isinstance(v, str):
            stripped = v.strip()
            return stripped if stripped else None
        return v

    class Config:
        from_attributes = True


class BusinessCreate(BusinessDNA):
    """Schema for creating a new Business via API."""
    pass


class BusinessUpdate(BaseModel):
    """Schema for updating a Business (all fields optional)."""
    name: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    target_customer: Optional[str] = None
    products_services: Optional[str] = None
    primary_goal: Optional[str] = None
    description: Optional[str] = None
    known_competitors: Optional[str] = None
    current_positioning: Optional[str] = None
    price_range: Optional[str] = None
    constraints: Optional[str] = None
    website_url: Optional[str] = None
    additional_context: Optional[str] = None


class BusinessResponse(BaseModel):
    id: str
    name: str
    industry: str
    location: str
    target_customer: str
    products_services: str
    primary_goal: str
    description: Optional[str] = None
    known_competitors: Optional[str] = None
    current_positioning: Optional[str] = None
    price_range: Optional[str] = None
    constraints: Optional[str] = None
    website_url: Optional[str] = None
    additional_context: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
