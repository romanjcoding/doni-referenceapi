from typing import List

from pydantic import BaseModel, Field, field_validator

from reference_transmogrifier import rules


class Bios(BaseModel):
    vendor: str = Field(alias="Vendor")
    version: str = Field(alias="Version")
    release_date: str = Field(alias="Release Date")


class CPU(BaseModel):
    manufacturer: str = Field(alias="Manufacturer")
    version: str = Field(alias="Version")
    current_speed: int = Field(alias="Current Speed")
    core_count: int = Field(alias="Core Count")
    core_enabled: int = Field(alias="Core Enabled")
    thread_count: int = Field(alias="Thread Count")

    @field_validator("current_speed", mode="before")
    @classmethod
    def current_speed_hz(cls, v: str) -> int:
        """Return current speed in unit of hz"""

        speed = rules.speed_hz(v)
        if speed is None:
            raise ValueError(f"unknown clock speed: {v!r}")
        return speed


class DMI(BaseModel):
    bios: Bios
    cpu: List[CPU]
    memory: dict
