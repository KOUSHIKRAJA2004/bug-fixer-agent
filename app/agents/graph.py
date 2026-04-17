from typing import Any, Dict, TypedDict
from langgraph.graph import END, START, StateGraph
from .nodes import (
    debugger_node,
    fixer_node,
    learner_node,
    reproducer_node,
    triage_node,
    verifier_node,
)


class BugFixState(TypedDict, total=False):
    bug: Dict[str, Any]
    use_llm: bool
    max_attempts: int
    attempts: int
    status: str
    last_test_success: bool
    last_error: str
    bug_type: str
    debug_hints: list[str]
    patched_code: str
    latest_patch: str
    latest_lesson: str
    lessons: list[str]
    timeline: list[str]


def _should_continue(state: BugFixState) -> str:
    if state.get("last_test_success"):
        return "done"
    if int(state.get("attempts", 0)) >= int(state.get("max_attempts", 3)):
        return "done"
    return "retry"


def create_bug_fix_graph():
    graph = StateGraph(BugFixState)
    graph.add_node("triage", triage_node)
    graph.add_node("reproducer", reproducer_node)
    graph.add_node("debugger", debugger_node)
    graph.add_node("fixer", fixer_node)
    graph.add_node("verifier", verifier_node)
    graph.add_node("learner", learner_node)

    graph.add_edge(START, "triage")
    graph.add_edge("triage", "reproducer")
    graph.add_edge("reproducer", "debugger")
    graph.add_edge("debugger", "fixer")
    graph.add_edge("fixer", "verifier")
    graph.add_edge("verifier", "learner")
    graph.add_conditional_edges(
        "learner",
        _should_continue,
        {"retry": "debugger", "done": END},
    )
    return graph.compile()
