from typing import Any, Dict, List

from .tools import extract_lesson, generate_patch_with_ollama, run_tests


def triage_node(state: Dict[str, Any]) -> Dict[str, Any]:
    bug = state["bug"]
    timeline = list(state.get("timeline", []))
    timeline.append("Triage: classified bug and prepared investigation context.")
    return {
        "timeline": timeline,
        "bug_type": "python_runtime_or_logic",
        "attempts": state.get("attempts", 0),
    }


def reproducer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    bug = state["bug"]
    timeline = list(state.get("timeline", []))
    code = bug.get("code_snippet") or ""
    test = bug.get("failing_test")
    result = run_tests(code, test) if code else {"success": False, "error": "No code provided", "output": ""}
    timeline.append("Reproducer: executed baseline test run.")
    return {
        "timeline": timeline,
        "last_test_success": bool(result.get("success")),
        "last_error": (result.get("error") or "") + "\n" + (result.get("output") or ""),
    }


def debugger_node(state: Dict[str, Any]) -> Dict[str, Any]:
    timeline = list(state.get("timeline", []))
    error_blob = (state.get("last_error") or "").strip()
    hints: List[str] = []
    if "AssertionError" in error_blob:
        hints.append("Mismatch between expected and actual behavior.")
    if "TypeError" in error_blob:
        hints.append("Invalid types or None handling.")
    if "NameError" in error_blob:
        hints.append("Missing import or undefined symbol.")
    if not hints:
        hints.append("General logic defect; apply minimal patch and verify with tests.")
    timeline.append("Debugger: extracted likely failure patterns from test logs.")
    return {"timeline": timeline, "debug_hints": hints}


def fixer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    bug = state["bug"]
    timeline = list(state.get("timeline", []))
    attempts = int(state.get("attempts", 0)) + 1
    lessons = state.get("lessons", [])
    patch = generate_patch_with_ollama(
        description=bug.get("description", ""),
        code_snippet=bug.get("code_snippet"),
        error_log=state.get("last_error") or bug.get("error_log"),
        lessons=lessons,
        enabled=bool(state.get("use_llm", True)),
    )
    timeline.append(f"Fixer: generated patch candidate #{attempts}.")
    return {"timeline": timeline, "attempts": attempts, "patched_code": patch, "latest_patch": patch}


def verifier_node(state: Dict[str, Any]) -> Dict[str, Any]:
    bug = state["bug"]
    timeline = list(state.get("timeline", []))
    patched_code = state.get("patched_code") or bug.get("code_snippet") or ""
    result = run_tests(patched_code, bug.get("failing_test"))
    success = bool(result.get("success"))
    status = "resolved" if success else "retrying"
    timeline.append(f"Verifier: {'tests passed' if success else 'tests failed'} on attempt {state.get('attempts', 0)}.")
    return {
        "timeline": timeline,
        "last_test_success": success,
        "last_error": (result.get("error") or "") + "\n" + (result.get("output") or ""),
        "status": status,
    }


def learner_node(state: Dict[str, Any]) -> Dict[str, Any]:
    timeline = list(state.get("timeline", []))
    if state.get("last_test_success"):
        lesson = "Successful fixes should preserve minimal diff and keep tests green."
    else:
        lesson = extract_lesson(state.get("last_error", ""), state["bug"].get("description", ""))
    timeline.append("Learner: captured lesson from latest run outcome.")
    lessons = list(state.get("lessons", []))
    lessons.append(lesson)
    return {"timeline": timeline, "latest_lesson": lesson, "lessons": lessons}
