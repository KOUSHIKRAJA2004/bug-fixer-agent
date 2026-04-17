import os
from typing import Any, Dict, List

from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from ..sandbox.executor import run_in_sandbox


def run_tests(code_snippet: str, failing_test: str | None) -> Dict[str, Any]:
    return run_in_sandbox(code=code_snippet, test_code=failing_test)


def _build_fix_prompt(description: str, code: str, error_log: str | None, lessons: List[str]) -> str:
    lesson_text = "\n".join(f"- {item}" for item in lessons[:8]) if lessons else "- None yet"
    return (
        "You are a Python bug-fixing assistant.\n"
        "Return only corrected Python code, no markdown.\n\n"
        f"Bug description:\n{description}\n\n"
        f"Error log:\n{error_log or 'N/A'}\n\n"
        f"Prior lessons:\n{lesson_text}\n\n"
        f"Current code:\n{code}"
    )


def generate_patch_with_ollama(
    description: str,
    code_snippet: str | None,
    error_log: str | None,
    lessons: List[str],
    enabled: bool = True,
) -> str:
    if not code_snippet:
        return ""
    if not enabled:
        return heuristic_patch(code_snippet)
    base_url = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
    model_name = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    messages = [
        SystemMessage(content="Fix Python bugs with minimal safe edits."),
        HumanMessage(content=_build_fix_prompt(description, code_snippet, error_log, lessons)),
    ]
    try:
        llm = ChatOllama(
            model=model_name,
            base_url=base_url,
            temperature=0.1,
        )
        response = llm.invoke(messages)
        patched = (response.content or "").strip()
        print(f"RAW OLLAMA: {repr(patched)}")
        if patched.startswith("```"):
            patched = patched.strip("`")
            patched = patched.replace("python", "", 1).strip()
        
        # If the LLM returned conversational text without markdown ticks at the start
        if "def " in patched and not patched.startswith("def"):
            # try to extract just the python block
            import re
            match = re.search(r'```python\s*(.*?)\s*```', response.content, re.DOTALL)
            if match:
                patched = match.group(1).strip()

        print(f"PARSED OLLAMA: {repr(patched)}")
        return patched or heuristic_patch(code_snippet)
    except Exception as e:
        print(f"OLLAMA EXCEPTION: {e}")
        return heuristic_patch(code_snippet)


def heuristic_patch(code_snippet: str) -> str:
    patched = code_snippet
    patched = patched.replace("== None", " is None")
    patched = patched.replace("!= None", " is not None")
    patched = patched.replace(".iteritems()", ".items()")
    if "range(len(" in patched and "for i in range(len(" in patched:
        patched = patched.replace("for i in range(len(", "for i, _ in enumerate(")
        patched = patched.replace(")):", "):")
    return patched


def extract_lesson(error_text: str, description: str) -> str:
    if "NameError" in error_text:
        return "Ensure all variables/functions are defined before use and imported correctly."
    if "TypeError" in error_text:
        return "Validate function argument types and guard against None inputs."
    if "AssertionError" in error_text:
        return "Align implementation output with test expectations and edge-case behavior."
    return f"Bug insight: {description[:120]}"
