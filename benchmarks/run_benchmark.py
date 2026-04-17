import argparse
import json
import time
from pathlib import Path
from statistics import mean

import requests


def run_case(api_base: str, case: dict, use_llm: bool, max_attempts: int) -> dict:
    payload = {"bug": case, "max_attempts": max_attempts, "use_llm": use_llm}
    start = time.perf_counter()
    response = requests.post(f"{api_base}/fix-bug", json=payload, timeout=180)
    elapsed = time.perf_counter() - start
    response.raise_for_status()
    body = response.json()
    return {
        "title": case["title"],
        "ok": bool(body.get("verification_passed")),
        "attempts": int(body.get("attempts", 0)),
        "status": body.get("status"),
        "elapsed_sec": round(elapsed, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run benchmark suite against bug-fixer API")
    parser.add_argument("--api-base", default="http://localhost:8000")
    parser.add_argument("--cases", default="benchmarks/cases.json")
    parser.add_argument("--use-llm", action="store_true")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--out", default="benchmarks/last_result.json")
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    results = []
    for index, case in enumerate(cases, start=1):
        try:
            result = run_case(args.api_base, case, args.use_llm, args.max_attempts)
            print(f"[{index:02d}] {case['title']}: {'PASS' if result['ok'] else 'FAIL'} ({result['elapsed_sec']}s)")
            results.append(result)
        except Exception as exc:
            print(f"[{index:02d}] {case['title']}: ERROR ({exc})")
            results.append(
                {
                    "title": case["title"],
                    "ok": False,
                    "attempts": 0,
                    "status": f"error: {exc}",
                    "elapsed_sec": 0.0,
                }
            )

    total = len(results)
    passed = sum(1 for item in results if item["ok"])
    report = {
        "total": total,
        "passed": passed,
        "pass_rate": round((passed / total) * 100, 2) if total else 0.0,
        "avg_latency_sec": round(mean([r["elapsed_sec"] for r in results]), 3) if results else 0.0,
        "results": results,
    }
    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nBenchmark Summary")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
