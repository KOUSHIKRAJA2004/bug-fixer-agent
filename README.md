# Dockerized Autonomous Multi-Agent Self-Healing Bug Fixing System

Production-grade multi-agent bug fixer with LangGraph + sandbox execution.

## What is this? (A Beginner's Guide)

Think of this project as a **virtual repair shop for small pieces of broken code**. 

It does not scan your entire computer for bugs. Instead, it is a web service where you manually submit a broken function and a strict test. Behind the scenes, a team of specialized AI "Agents" (powered by a local LLM like Llama) will repeatedly guess a fix, test it in an isolated sandbox, and learn from the error messages until the test passes.

### How to use the Dashboard

When you open the web dashboard, you must provide four critical pieces of information. Think of it like bringing a broken toy car to a blindfolded mechanic:

1. **Bug Title & Description (The Customer Complaint)**
   * Your hint to the AI about where to look and what you *expected* to happen. Without a good description, the AI might waste time trying to fix the wrong part of the code!
2. **Code Snippet (The Broken Toy)**
   * The actual lines of Python programming that aren't working right.
3. **Failing Pytest Test Code (The "Pass/Fail" Test)**
   * This is the automated judge that proves whether the AI's fix actually worked. The AI runs your test inside a safe sandbox. If the test fails, the AI reads the exact error message to learn what went wrong, and tries again (up to your `Max attempts`). This is based on **Test-Driven Development (TDD)** and completely prevents the AI from hallucinating a fake fix.

## System Architecture & Component Roles

This system is broken down into several key components that work together to isolate, analyze, and fix code safely.

### 1. The Core Services
- **FastAPI Backend (`app/main.py`)**: The brain of the operation. It provides the API endpoints, receives the bug reports from the dashboard, initializes the AI workflow, and stores the results.
- **Streamlit Dashboard (`dashboard/app.py`)**: The visual user interface. It provides a simple web form to submit bugs and view the real-time timeline of the agents as they attempt to fix the code.
- **Docker Sandbox (`docker/sandbox.Dockerfile` & `app/sandbox/executor.py`)**: A critical security feature. It spins up an isolated, temporary Docker container to run the user's `pytest` code against the AI's proposed patch. If the AI accidentally writes malicious code or an infinite loop, it only crashes the temporary sandbox, not the main system.
- **PostgreSQL Database (`app/database.py`)**: Stores the history of all bug-fixing runs, including how many attempts it took, the final patch, and persistent "lessons learned" by the agents.
- **Redis**: Manages background asynchronous jobs so the system doesn't freeze while the agents are thinking.

### 2. The Multi-Agent Workflow (LangGraph)
The actual bug-fixing intelligence is controlled by a state machine (LangGraph) defined in `app/agents/graph.py` and `app/agents/nodes.py`. When a bug is submitted, it is passed through a loop of six specialized "Agents":

1. **Triage Node**: The manager. It receives the initial bug report, categorizes it, and prepares the workspace for the rest of the agents.
2. **Reproducer Node**: The baseline tester. It runs the provided broken code against the provided test in the Sandbox to confirm that it *actually fails* and captures the initial exact error message.
3. **Debugger Node**: The analyst. It reads the test failure logs (e.g., `AssertionError`, `NameError`, etc.) and extracts hints and failure patterns to guide the fixing process.
4. **Fixer Node**: The coder. This node talks to the local LLM (Ollama). It takes the bug description, the broken code, the error logs, and past lessons, and prompts the AI to write a corrected Python code patch.
5. **Verifier Node**: The judge. It takes the newly generated patch and runs it against the strict `pytest` test inside the Sandbox. If the test passes, the bug is officially resolved! If it fails, it passes the new error log to the Learner.
6. **Learner Node**: The historian. If a fix fails, this node analyzes *why* it failed and extracts a "lesson learned" (e.g., "Ensure variables are defined before use"). This lesson is fed back to the Fixer on the next attempt, helping prevent the AI from making the exact same mistake twice.

This loop (`Debugger -> Fixer -> Verifier -> Learner`) repeats until either the Verifier reports that the tests passed, or the `Max attempts` limit is reached!

## Run Locally

1. Copy `.env.example` to `.env`
2. Ensure Ollama is running locally and a model is pulled:
   - `ollama pull llama3.1:8b`
3. Configure `.env`:
   - `OLLAMA_BASE_URL=http://host.docker.internal:11434`
   - `OLLAMA_MODEL=llama3.1:8b`
4. Build and start services:
   - `docker compose up --build`
5. Open:
   - `http://localhost:8000`
   - `http://localhost:8000/health`
   - `http://localhost:8501` (Streamlit dashboard)

## API Endpoints

- `POST /fix-bug` - synchronous fix pipeline
- `POST /fix-bug/async` - async-style run with Redis job record
- `GET /jobs/{job_id}` - fetch job status/result

## Example Request

```json
{
  "bug": {
    "title": "Fix None check",
    "description": "Function fails for None input",
    "code_snippet": "def is_empty(x):\n    return x == None\n",
    "failing_test": "from bug import is_empty\n\ndef test_none():\n    assert is_empty(None) is True\n"
  },
  "max_attempts": 3,
  "use_llm": true
}
```

## Test

- Run unit tests:
  - `pytest -q`

## Live Dashboard

- Streamlit service is included in `docker-compose.yml`
- Submit bug payloads from UI and inspect:
  - patch output
  - verification status
  - agent timeline

## Benchmark Suite (20 Bugs)

- Dataset: `benchmarks/cases.json`
- Runner: `benchmarks/run_benchmark.py`
- Run from your host terminal while Docker stack is up:
  - `python benchmarks/run_benchmark.py --api-base http://localhost:8000`
- Optional Ollama-powered benchmark:
  - `python benchmarks/run_benchmark.py --api-base http://localhost:8000 --use-llm`
- Output report:
  - `benchmarks/last_result.json`
