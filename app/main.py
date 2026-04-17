import json
import os
import uuid
from typing import Any, Dict

import redis
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv

from .agents.graph import create_bug_fix_graph
from .database import fetch_lessons, init_db, store_run
from .models import BugRunRecord, FixBugRequest, FixResult, JobStatus

load_dotenv()

app = FastAPI(title="Autonomous Multi-Agent Bug Fixer")
workflow = create_bug_fix_graph()
redis_client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379"), decode_responses=True)


@app.on_event("startup")
def startup_event() -> None:
    init_db()


def _set_job(job_id: str, payload: Dict[str, Any]) -> None:
    try:
        redis_client.set(f"job:{job_id}", json.dumps(payload), ex=3600)
    except Exception:
        return


def _run_fix(payload: FixBugRequest) -> FixResult:
    lessons = fetch_lessons(limit=25)
    initial_state = {
        "bug": payload.bug.model_dump(),
        "use_llm": payload.use_llm,
        "max_attempts": payload.max_attempts,
        "attempts": 0,
        "status": "running",
        "lessons": lessons,
        "timeline": [],
    }
    final_state = workflow.invoke(initial_state, {"recursion_limit": 100})
    verification_passed = bool(final_state.get("last_test_success"))
    status = "resolved" if verification_passed else "escalate_to_human"
    patch = final_state.get("latest_patch") or payload.bug.code_snippet or ""
    lesson = final_state.get("latest_lesson")
    report = {
        "timeline": final_state.get("timeline", []),
        "debug_hints": final_state.get("debug_hints", []),
        "last_error": final_state.get("last_error", ""),
    }
    result = FixResult(
        bug_id=str(uuid.uuid4()),
        patch=patch,
        status=status,
        verification_passed=verification_passed,
        lesson_learned=lesson,
        attempts=int(final_state.get("attempts", 0)),
        report=report,
    )
    store_run(
        BugRunRecord(
            title=payload.bug.title,
            status=status,
            attempts=result.attempts,
            lesson=lesson,
            patch=patch,
            notes=payload.bug.description,
            timeline=report["timeline"],
        )
    )
    return result


@app.get("/")
async def root():
    return {"status": "Dockerized multi-agent bug fixer is LIVE", "phase": "full-project"}


@app.get("/health")
async def health():
    return {"status": "healthy", "services": ["api", "postgres", "redis", "sandbox"]}


@app.post("/fix-bug")
async def fix_bug(request: FixBugRequest):
    try:
        return _run_fix(request)
    except Exception as exc:
        # If LLM-backed run fails, retry once with deterministic heuristic mode.
        if request.use_llm:
            fallback_request = request.model_copy(update={"use_llm": False})
            try:
                return _run_fix(fallback_request)
            except Exception as fallback_exc:
                raise HTTPException(
                    status_code=500,
                    detail=f"Fix pipeline failed after fallback: {fallback_exc}",
                ) from fallback_exc
        raise HTTPException(status_code=500, detail=f"Fix pipeline failed: {exc}") from exc


@app.post("/fix-bug/async", response_model=JobStatus)
async def fix_bug_async(request: FixBugRequest):
    job_id = str(uuid.uuid4())
    _set_job(job_id, {"status": "running", "result": None, "error": None})
    try:
        result = _run_fix(request)
        _set_job(job_id, {"status": "completed", "result": result.model_dump(), "error": None})
        return JobStatus(job_id=job_id, status="completed", result=result)
    except Exception as exc:
        _set_job(job_id, {"status": "failed", "result": None, "error": str(exc)})
        return JobStatus(job_id=job_id, status="failed", error=str(exc))


@app.get("/jobs/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str):
    try:
        payload = redis_client.get(f"job:{job_id}")
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}") from exc
    if not payload:
        raise HTTPException(status_code=404, detail="Job not found")
    raw = json.loads(payload)
    result = raw.get("result")
    return JobStatus(
        job_id=job_id,
        status=raw.get("status", "failed"),
        result=FixResult(**result) if result else None,
        error=raw.get("error"),
    )
