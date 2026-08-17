"""Request shapes. Validation and shape only: no business logic lives in api/."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProfilePatch(BaseModel):
    name: str | None = None
    email: str | None = None
    college: str | None = None
    experience_band: str | None = None
    role_families: list[str] | None = None
    domains: list[str] | None = None
    domains_avoid: list[str] | None = None
    avatar: dict[str, Any] | None = None


class ChunkIn(BaseModel):
    title: str = ""
    body: str = ""
    tech: str = ""
    kind: str = "work"
    text: str = ""  # the paste box sends one blob; the service splits it


class CompileIn(BaseModel):
    sentence: str = Field(default="", max_length=2000)


class ChipIn(BaseModel):
    kind: str
    label: str
    value: dict[str, Any] = Field(default_factory=dict)


class ChipsIn(BaseModel):
    sentence: str = ""
    chips: list[ChipIn] = Field(default_factory=list)


class ToggleIn(BaseModel):
    source: str
    enabled: bool


class ApiKeyIn(BaseModel):
    key: str


class GmailKeyIn(BaseModel):
    user: str
    password: str


class UnblockIn(BaseModel):
    key: str


class DailyIn(BaseModel):
    enabled: bool
    hour: int | None = None
    minute: int | None = None


class CompanyIn(BaseModel):
    name: str


class ApplicationIn(BaseModel):
    job_id: int | None = None
    title: str = ""
    company_name: str = ""
    channel: str = "portal"
    channel_note: str = ""
    contact_id: int | None = None


class MoveIn(BaseModel):
    status: str
    version: int | None = None


class BumpSentIn(BaseModel):
    text: str


class ClassifyIn(BaseModel):
    text: str
    application_id: int | None = None


class GenerateIn(BaseModel):
    layout: str = "mirror"


class SteerIn(BaseModel):
    index: int
    instruction: str


class OpenerIn(BaseModel):
    rung: int = 1


class ResumeParseIn(BaseModel):
    keep: list[int] = Field(default_factory=list)
