#!/usr/bin/env python3
"""Run a mutation-driven regression check for the Sieve reference."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = ROOT / "exercises" / "practice" / "sieve"
WORK = Path(__file__).resolve().parent
REJECTING_TEST = "find first prime"
REJECTING_TEST_ID = "4afe9474-c705-4477-9923-840e1024cc2b"
MUTATION_OLD = "return [limit]"
MUTATION_NEW = "return []"


def run(command: list[str], cwd: Path, env: dict[str, str], timeout: int = 600) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        return {"returncode": completed.returncode, "output": completed.stdout}
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        return {"returncode": 124, "output": str(output) + "\nCOMMAND TIMED OUT\n"}
    except OSError as error:
        return {"returncode": 127, "output": f"Could not start command: {error}\n"}


def parse_jest_summary(output: str) -> dict[str, int] | None:
    line = next((item.strip() for item in output.splitlines() if item.strip().startswith("Tests:")), None)
    if line is None:
        return None
    total = re.search(r"(\d+)\s+total", line)
    passed = re.search(r"(\d+)\s+passed", line)
    failed = re.search(r"(\d+)\s+failed", line)
    if total is None:
        return None
    return {
        "total": int(total.group(1)),
        "passed": int(passed.group(1)) if passed else 0,
        "failed": int(failed.group(1)) if failed else 0,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    config_path = EXERCISE / ".meta" / "config.json"
    require(config_path.is_file(), f"Missing exercise config: {config_path}")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]

    original_test = (EXERCISE / test_rel).read_text(encoding="utf-8")
    case_count = len(re.findall(r"\b(?:it|xit)\s*\(", original_test))
    skipped_count = len(re.findall(r"\bxit\s*\(", original_test))
    require(case_count > 0, "No exercise cases were found in the configured test file.")

    env = os.environ.copy()
    env.update({"CI": "true", "FORCE_COLOR": "0", "JEST_WATCH": "false"})

    install_result: dict[str, Any]
    reference_result: dict[str, Any]
    mutant_result: dict[str, Any]
    versions: dict[str, str] = {}

    with tempfile.TemporaryDirectory(prefix="r47-t033-sieve-") as temporary:
        scratch = Path(temporary) / "sieve"
        shutil.copytree(
            EXERCISE,
            scratch,
            ignore=shutil.ignore_patterns("node_modules", ".yarn"),
        )

        scratch_config_path = scratch / ".meta" / "config.json"
        scratch_config = json.loads(scratch_config_path.read_text(encoding="utf-8"))
        scratch_solution = scratch / scratch_config["files"]["solution"][0]
        scratch_test = scratch / scratch_config["files"]["test"][0]
        scratch_example = scratch / scratch_config["files"]["example"][0]

        reference_source = scratch_example.read_text(encoding="utf-8")
        require(reference_source.count(MUTATION_OLD) == 1,
                "Expected exactly one special-case return in the maintained reference.")

        enabled_test = re.sub(r"\bxit(?=\s*\()", "it", scratch_test.read_text(encoding="utf-8"))
        scratch_test.write_text(enabled_test, encoding="utf-8")
        enabled_count = len(re.findall(r"\bit\s*\(", enabled_test))
        require(enabled_count == case_count, "Not all configured exercise cases were enabled.")

        install_result = run(["corepack", "yarn", "install"], scratch, env)
        (WORK / "install-output.txt").write_text(install_result["output"], encoding="utf-8")
        require(install_result["returncode"] == 0,
                f"Dependency installation failed with exit code {install_result['returncode']}.")

        for label, command in {
            "python": [sys.executable, "--version"],
            "node": ["node", "--version"],
            "corepack": ["corepack", "--version"],
            "yarn": ["corepack", "yarn", "--version"],
        }.items():
            result = run(command, scratch, env, timeout=60)
            versions[label] = result["output"].strip()
            require(result["returncode"] == 0, f"Could not read {label} version.")

        package = json.loads((scratch / "package.json").read_text(encoding="utf-8"))
        require("test" in package.get("scripts", {}),
                "The exercise package.json does not define a test script.")

        scratch_solution.write_text(reference_source, encoding="utf-8")
        reference_result = run(["corepack", "yarn", "test"], scratch, env)
        (WORK / "test-output.txt").write_text(reference_result["output"], encoding="utf-8")

        mutant_source = reference_source.replace(MUTATION_OLD, MUTATION_NEW, 1)
        scratch_solution.write_text(mutant_source, encoding="utf-8")
        mutant_result = run(["corepack", "yarn", "test"], scratch, env)
        (WORK / "mutant-test-output.txt").write_text(mutant_result["output"], encoding="utf-8")

    reference_summary = parse_jest_summary(reference_result["output"])
    mutant_summary = parse_jest_summary(mutant_result["output"])

    require(reference_result["returncode"] == 0,
            f"Unmutated reference test script failed with exit code {reference_result['returncode']}.")
    require(reference_summary is not None, "Reference run did not report a Jest test count.")
    require(reference_summary["total"] == case_count and reference_summary["total"] > 0,
            f"Reference run executed {reference_summary['total']} tests; expected {case_count}.")
    require(reference_summary["failed"] == 0 and reference_summary["passed"] == case_count,
            "The unmutated reference did not pass every enabled exercise case.")

    require(mutant_result["returncode"] != 0,
            "The deliberate mutant unexpectedly passed the exercise test script.")
    require(mutant_summary is not None, "Mutant run did not report a Jest test count.")
    require(mutant_summary["total"] == case_count,
            f"Mutant run executed {mutant_summary['total']} tests; expected {case_count}.")
    require(mutant_summary["failed"] == 1 and mutant_summary["passed"] == case_count - 1,
            "The mutant did not produce exactly one failing exercise assertion.")
    require(REJECTING_TEST in mutant_result["output"],
            f"The expected rejecting test, {REJECTING_TEST!r}, was not reported.")

    results = {
        "task": "R47-T033",
        "exercise": "sieve",
        "enabled_case_count": case_count,
        "original_skipped_case_count": skipped_count,
        "reference": {
            "returncode": reference_result["returncode"],
            **reference_summary,
            "all_cases_passed": True,
        },
        "mutant": {
            "change": "Replace the limit === 2 branch's return [limit] with return [].",
            "returncode": mutant_result["returncode"],
            **mutant_summary,
            "rejected_by": REJECTING_TEST,
            "test_id": REJECTING_TEST_ID,
            "input": 2,
            "expected": [2],
            "mutant_result": [],
        },
        "minimal_diagnostic_input": 2,
    }
    (WORK / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (WORK / "tool-versions.json").write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")

    summary = (
        f"PASS: reference passed {reference_summary['passed']}/{case_count} enabled exercise cases.\n"
        f"PASS: mutant was rejected by {REJECTING_TEST!r} "
        f"(test ID {REJECTING_TEST_ID}, input 2).\n"
        f"PASS: mutant run executed {mutant_summary['total']} tests and had "
        f"{mutant_summary['failed']} expected failure.\n"
        "Learner solution and repository test files were not modified.\n"
    )
    (WORK / "run-summary.txt").write_text(summary, encoding="utf-8")
    print(summary, end="")
    print(f"Evidence saved in: {WORK}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
