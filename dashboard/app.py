import json
import os
from typing import Any, Dict

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


def call_fix_bug(payload: Dict[str, Any]) -> Dict[str, Any]:
    response = requests.post(f"{API_BASE_URL}/fix-bug", json=payload, timeout=300)
    response.raise_for_status()
    return response.json()


st.set_page_config(page_title="Bug Fixer Dashboard", page_icon="🛠", layout="wide")
st.title("Dockerized Autonomous Multi-Agent Bug Fixing System")
st.caption("Live dashboard for bug submission and multi-agent fix reports.")

with st.sidebar:
    st.subheader("API Settings")
    api_url = st.text_input("API Base URL", value=API_BASE_URL)
    if api_url and api_url != API_BASE_URL:
        API_BASE_URL = api_url
    st.markdown("Use `http://api:8000` inside Docker dashboard container.")

col1, col2 = st.columns(2)
with col1:
    title = st.text_input("Bug title", value="None check issue")
    description = st.text_area("Bug description", value="Function logic fails for None inputs.")
    code_snippet = st.text_area(
        "Code snippet",
        value="def is_empty(x):\n    return x == None\n",
        height=200,
    )
with col2:
    failing_test = st.text_area(
        "Failing pytest test code",
        value=(
            "from bug import is_empty\n\n"
            "def test_is_empty():\n"
            "    assert is_empty(None) is True\n"
            "    assert is_empty(1) is False\n"
        ),
        height=240,
    )
    max_attempts = st.slider("Max attempts", min_value=1, max_value=8, value=3)
    use_llm = st.toggle("Use Ollama for patches", value=True)

if st.button("Run Fix Pipeline", type="primary"):
    payload = {
        "bug": {
            "title": title,
            "description": description,
            "code_snippet": code_snippet,
            "failing_test": failing_test,
        },
        "max_attempts": max_attempts,
        "use_llm": use_llm,
    }
    with st.spinner("Running agents..."):
        try:
            result = call_fix_bug(payload)
            st.success("Pipeline complete")
            st.json(result)
            st.subheader("Timeline")
            for item in result.get("report", {}).get("timeline", []):
                st.write(f"- {item}")
            st.subheader("Patched Code")
            st.code(result.get("patch", ""), language="python")
        except requests.RequestException as exc:
            st.error(f"API request failed: {exc}")
            st.code(json.dumps(payload, indent=2), language="json")
