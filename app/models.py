from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class BugReport(BaseModel):
    title: str
    description: str
    code_snippet: Optional[str] = None
    failing_test: Optional[str] = None
    error_log: Optional[str] = None
    test_file: Optional[str] = None


class FixResult(BaseModel):
    bug_id: str
    patch: str
    status: str
    verification_passed: bool
    lesson_learned: Optional[str] = None
    attempts: int = 0
    report: Dict[str, Any] = Field(default_factory=dict)


class FixBugRequest(BaseModel):
    bug: BugReport
    max_attempts: int = 3
    use_llm: bool = True


class JobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "running", "completed", "failed"]
    result: Optional[FixResult] = None
    error: Optional[str] = None


class BugRunRecord(BaseModel):
    title: str
    status: str
    attempts: int
    lesson: Optional[str] = None
    patch: Optional[str] = None
    notes: Optional[str] = None
    timeline: List[str] = Field(default_factory=list)
