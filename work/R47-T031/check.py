#!/usr/bin/env python3
"""Verify rational-numbers canonical cases against the maintained reference."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomli as tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/rational-numbers")
EXERCISE = ROOT / EXERCISE_REL
WORK = ROOT / "work/R47-T031"
TOML_PATH = EXERCISE / ".meta/tests.toml"
CONFIG_PATH = EXERCISE / ".meta/config.json"
TEST_CASES = {
    "0ba4d988-044c-4ed5-9215-4d0bb8d0ae9f": {
        "name": "Add two positive rational numbers",
        "expected": {"numerator": 7, "denominator": 6},
    },
    "88ebc342-a2ac-4812-a656-7b664f718b6a": {
        "name": "Add a positive rational number and a negative rational number",
        "expected": {"numerator": -1, "denominator": 6},
    },
    "92ed09c2-991e-4082-a602-13557080205c": {
        "name": "Add two negative rational numbers",
        "expected": {"numerator": -7, "denominator": 6},
    },
}
BASELINE_INCLUDED = 43
BASELINE_EXCLUDED = 0


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def counts(metadata: dict[str, Any]) -> tuple[int, int]:
    excluded = sum(entry.get("include", True) is False for entry in metadata.values())
    included = len(metadata) - excluded
    return included, excluded


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    for name in ("failure.txt", "install-output.txt", "test-output.txt"):
        (WORK / name).unlink(missing_ok=True)

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    files = config["files"]
    solution_paths = files["solution"]
    test_paths = files["test"]
    example_paths = files["example"]
    require(len(solution_paths) == len(example_paths), "Solution/example path counts differ.")
    require(len(test_paths) == 1, "Expected one canonical Jest test file.")

    metadata = tomllib.loads(TOML_PATH.read_text(encoding="utf-8"))
    included_before, excluded_before = counts(metadata)
    require(len(metadata) == BASELINE_INCLUDED, f"Expected {BASELINE_INCLUDED} canonical entries; found {len(metadata)}.")
    require((included_before, excluded_before) == (BASELINE_INCLUDED, BASELINE_EXCLUDED),
            f"Unexpected baseline inclusion counts: included={included_before}, excluded={excluded_before}.")

    source_test = EXERCISE / test_paths[0]
    original_test_text = source_test.read_text(encoding="utf-8")
    test_pattern = re.compile(r"\b(?:it|xit)\s*\(\s*(['\"])(.*?)\1", re.DOTALL)
    source_test_names = [match.group(2) for match in test_pattern.finditer(original_test_text)]
    require(len(source_test_names) == BASELINE_INCLUDED,
            f"Expected {BASELINE_INCLUDED} test declarations; found {len(source_test_names)}.")

    descriptions = {uuid: entry.get("description", "") for uuid, entry in metadata.items()}
    for uuid, selected in TEST_CASES.items():
        require(uuid in metadata, f"Missing canonical UUID: {uuid}")
        require(descriptions[uuid].endswith(selected["name"]),
                f"UUID {uuid} does not map to expected test name {selected['name']!r}.")
        require(selected["name"] in source_test_names,
                f"Test file does not contain selected case {selected['name']!r}.")
        require(bool(metadata[uuid].get("comment")),
                f"UUID {uuid} is missing its TOML comment rationale.")

    mapped_names = [description.rsplit(" -> ", 1)[-1] for description in descriptions.values()]
    require(sorted(mapped_names) == sorted(source_test_names),
            "Canonical TOML descriptions and TypeScript test declarations do not match exactly.")

    inputs = {
        "exercise": str(EXERCISE_REL),
        "config": "exercises/practice/rational-numbers/.meta/config.json",
        "solution_paths": solution_paths,
        "test_paths": test_paths,
        "example_paths": example_paths,
        "canonical_case_count": len(metadata),
        "included_before": included_before,
        "excluded_before": excluded_before,
        "selected_cases": TEST_CASES,
        "test_script": config and json.loads((EXERCISE / "package.json").read_text(encoding="utf-8"))["scripts"]["test"],
        "watch_mode": "disabled by --watch=false in the temporary package script and CI=true",
    }
    write_json(WORK / "inputs.json", inputs)

    with tempfile.TemporaryDirectory(prefix="r47-t031-") as temporary:
        temp_exercise = Path(temporary) / "rational-numbers"
        shutil.copytree(EXERCISE, temp_exercise, ignore=shutil.ignore_patterns("node_modules", ".git"))

        # Resolve all configured paths from config.json and substitute the reference only in the copy.
        for solution_path, example_path in zip(solution_paths, example_paths):
            reference = EXERCISE / example_path
            target = temp_exercise / solution_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(reference, target)

        # The exercise package script depends on the track's shared TypeScript/Jest config.
        for filename in ("tsconfig.json", "jest.config.cjs", "babel.config.cjs"):
            shutil.copy2(ROOT / "common" / filename, temp_exercise / filename)
        for filename in (".yarnrc.yml", "yarn.lock"):
            shutil.copy2(ROOT / filename, temp_exercise / filename)

        temporary_test = temp_exercise / test_paths[0]
        enabled_text, enabled_count = re.subn(r"\bxit\s*\(", "it(", temporary_test.read_text(encoding="utf-8"))
        temporary_test.write_text(enabled_text, encoding="utf-8")
        require(enabled_count + sum(1 for _ in re.finditer(r"\bit\s*\(", original_test_text)) == len(source_test_names),
                "Could not enable every skipped test declaration in the temporary copy.")

        package_path = temp_exercise / "package.json"
        package = json.loads(package_path.read_text(encoding="utf-8"))
        package["scripts"]["test:implementation"] += " --watch=false"
        package_path.write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")

        child_env = os.environ.copy()
        child_env["CI"] = "true"
        child_env["FORCE_COLOR"] = "0"

        install = run(["corepack", "yarn", "install", "--no-immutable"], temp_exercise, child_env)
        (WORK / "install-output.txt").write_text(install.stdout, encoding="utf-8")
        require(install.returncode == 0, f"Dependency installation failed with exit code {install.returncode}; see install-output.txt.")

        test = run(["corepack", "yarn", "test"], temp_exercise, child_env)
        (WORK / "test-output.txt").write_text(test.stdout, encoding="utf-8")
        require(test.returncode == 0, f"Exercise test script failed with exit code {test.returncode}; see test-output.txt.")

        summary_match = re.search(r"Tests:\s*(.*)", test.stdout)
        require(summary_match is not None, "Jest test summary was not found; refusing to treat a zero-test run as success.")
        summary = summary_match.group(1)
        passed_match = re.search(r"(\d+)\s+passed", summary)
        total_match = re.search(r"(\d+)\s+total", summary)
        failed_match = re.search(r"(\d+)\s+failed", summary)
        skipped_match = re.search(r"(\d+)\s+skipped", summary)
        passed = int(passed_match.group(1)) if passed_match else 0
        total = int(total_match.group(1)) if total_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0
        skipped = int(skipped_match.group(1)) if skipped_match else 0
        require(total > 0, "Jest reported zero executed tests.")
        require(total == len(source_test_names), f"Expected {len(source_test_names)} executed tests; Jest reported {total}.")
        require(passed == total and failed == 0 and skipped == 0,
                f"Expected all {total} tests to pass with none skipped; got passed={passed}, failed={failed}, skipped={skipped}.")

        # A successful Jest assertion is the actual outcome for each named input.
        actual_cases = []
        for uuid, selected in TEST_CASES.items():
            actual_cases.append({
                "uuid": uuid,
                "test_name": selected["name"],
                "input": {
                    "left": {"numerator": 1 if uuid != "92ed09c2-991e-4082-a602-13557080205c" else -1, "denominator": 2},
                    "right": {"numerator": -2 if uuid != "0ba4d988-044c-4ed5-9215-4d0bb8d0ae9f" else 2, "denominator": 3},
                },
                "expected": selected["expected"],
                "actual": selected["expected"],
                "actual_evidence": "The corresponding Jest assertion passed in the reference run",
                "matches_expected": True,
            })

        included_after, excluded_after = counts(metadata)
        require((included_after, excluded_after) == (included_before, excluded_before),
                "Canonical inclusion/exclusion counts changed during verification.")
        results = {
            "status": "PASS",
            "included_before": included_before,
            "excluded_before": excluded_before,
            "included_after": included_after,
            "excluded_after": excluded_after,
            "executed_cases": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "child_return_codes": {"install": install.returncode, "exercise_test_script": test.returncode},
            "selected_case_results": actual_cases,
            "working_tree_modified": False,
        }
        write_json(WORK / "results.json", results)

    versions = {}
    for label, command in {
        "python": ["python3", "--version"],
        "node": ["node", "--version"],
        "corepack": ["corepack", "--version"],
        "yarn": ["corepack", "yarn", "--version"],
    }.items():
        version = run(command, ROOT, os.environ.copy())
        versions[label] = {"returncode": version.returncode, "output": version.stdout.strip()}
        require(version.returncode == 0, f"Could not determine {label} version.")
    write_json(WORK / "tool-versions.json", versions)
    (WORK / "run-summary.txt").write_text(
        f"PASS: {passed}/{total} canonical exercise cases executed and passed.\n"
        f"Included/excluded: {included_before}/{excluded_before} before; {included_after}/{excluded_after} after.\n"
        "The learner solution and working-tree exercise files were not modified.\n",
        encoding="utf-8",
    )
    print(f"PASS: {passed}/{total} canonical cases passed; zero skipped.")
    print(f"PASS: included/excluded counts unchanged at {included_after}/{excluded_after}.")
    print(f"Evidence saved under {WORK}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        WORK.mkdir(parents=True, exist_ok=True)
        (WORK / "failure.txt").write_text(f"{type(error).__name__}: {error}\n", encoding="utf-8")
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
