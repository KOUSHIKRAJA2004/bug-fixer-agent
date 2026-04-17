import subprocess
import tempfile
from pathlib import Path


def run_in_sandbox(code: str, test_code: str = None):
    """Executes code and optional tests in isolated temp workspace."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir)
        bug_file = base / "bug.py"
        with bug_file.open("w", encoding="utf-8") as f:
            f.write(code)
        if test_code:
            tests_dir = base / "tests"
            tests_dir.mkdir(exist_ok=True)
            with (tests_dir / "test_bug.py").open("w", encoding="utf-8") as tf:
                tf.write(test_code)

        try:
            target = str(base / "tests") if test_code else str(bug_file)
            result = subprocess.run(
                ["python", "-m", "pytest", "-q", target],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=tmpdir,
            )
            return {
                "output": result.stdout,
                "error": result.stderr,
                "success": result.returncode == 0,
            }
        except Exception as e:
            return {"error": str(e), "success": False}
