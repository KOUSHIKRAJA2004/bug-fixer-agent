from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["phase"] == "full-project"


def test_fix_bug_sync():
    payload = {
        "bug": {
            "title": "None comparison style issue",
            "description": "Fix the bug and pass tests",
            "code_snippet": "def is_empty(x):\n    return x == None\n",
            "failing_test": (
                "from bug import is_empty\n\n"
                "def test_is_empty():\n"
                "    assert is_empty(None) is True\n"
                "    assert is_empty(1) is False\n"
            ),
        },
        "max_attempts": 2,
        "use_llm": False,
    }
    response = client.post("/fix-bug", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "patch" in body
    assert body["attempts"] >= 1
