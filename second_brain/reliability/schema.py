from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

from pydantic import Field, JsonValue, model_validator

from ..models import StrictModel

TaskType = Literal["unknown", "code", "research", "image_design", "document", "calculation", "data"]


class Status(StrEnum):
    PASS = "PASS"  # noqa: S105 -- validation state, not a credential
    FAIL = "FAIL"
    PARTIAL = "PARTIAL"
    UNVERIFIED = "UNVERIFIED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Blocked(Exception):
    """A stable diagnostic code; never store arbitrary exception text in logs."""


class Check(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")
    validator: str = Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")
    parameters: dict[str, JsonValue] = Field(default_factory=dict)


class Rule(StrictModel):
    schema_version: Literal[1] = 1
    activation_candidate: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    model_names: list[str] = Field(default_factory=list, max_length=12)
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")
    priority: Literal["P0", "P1", "P2", "P3"] = "P1"
    task_types: list[TaskType] = Field(default_factory=list, max_length=8)
    required_steps: list[str] = Field(default_factory=list, max_length=24)
    required_tools: list[str] = Field(default_factory=list, max_length=24)
    forbidden_operations: list[str] = Field(default_factory=list, max_length=24)
    required_capabilities: list[str] = Field(default_factory=list, max_length=12)
    checks: list[Check] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def meaningful(self):
        if not any(
            (
                self.required_steps,
                self.required_tools,
                self.forbidden_operations,
                self.required_capabilities,
                self.checks,
            )
        ):
            raise ValueError("A rule must declare at least one enforceable requirement")
        if len({check.id for check in self.checks}) != len(self.checks):
            raise ValueError("Check IDs must be unique within a rule")
        for values in (
            self.required_steps,
            self.required_tools,
            self.forbidden_operations,
            self.required_capabilities,
        ):
            if any(not value.strip() or len(value) > 100 for value in values):
                raise ValueError("Requirement names must contain 1–100 characters")
        return self


class Task(StrictModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    query: str = Field(min_length=1, max_length=8000)
    scope: str = Field(min_length=1, max_length=200)
    task_type: TaskType = "unknown"
    level: Literal["A", "B", "C", "D"] = "C"
    budget: int = Field(default=12000, ge=512, le=32000)
    max_output_tokens: int = Field(default=1024, ge=1, le=32000)
    max_corrections: int = Field(default=1, ge=0, le=3)
    sensitivity: int = Field(default=1, ge=0, le=3)
    evaluation_split: Literal["development", "validation", "test"] = "development"


class CheckResult(StrictModel):
    rule_id: str
    check_id: str
    status: Status
    code: str


class RunResult(StrictModel):
    run_id: str
    status: Status
    delivered: bool
    attempts: int
    corrections: int
    model: str
    model_version: str
    diagnostics: list[str] = Field(default_factory=list)
    checks: list[CheckResult] = Field(default_factory=list)
    output: str | None = None
    artifact_names: list[str] = Field(default_factory=list)
    artifact_bytes: dict[str, bytes] = Field(default_factory=dict, exclude=True, repr=False)
    event_id: str | None = None


@dataclass
class Product:
    """Host-owned bytes; model metadata is never proof of artifact integrity."""

    text: str = ""
    artifacts: dict[str, bytes] = field(default_factory=dict)
