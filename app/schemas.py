from typing import List, Literal

from pydantic import BaseModel, Field

LedState = Literal["off", "green_solid", "green_blink", "red_solid", "red_blink", "unknown"]
Mood = Literal["calm", "frustrated", "wfh"]


class CaseInput(BaseModel):
    power: LedState
    pon: LedState
    los: LedState
    lan: LedState
    affected_customers: int = Field(default=1, ge=0, le=100000)
    isp: str = Field(default="other", max_length=40)
    mood: Mood = "calm"
    customer_name: str = Field(default="", max_length=120)
    suburb: str = Field(default="", max_length=120)
    ont_serial: str = Field(default="", max_length=60)
    ticket_ref: str = Field(default="", max_length=60)
    agent_name: str = Field(default="", max_length=80)
    checks_done: List[str] = Field(default_factory=list, max_length=20)
