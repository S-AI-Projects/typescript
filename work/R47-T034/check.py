import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(__file__).resolve().parent
EXERCISE = ROOT / "exercises/practice/collatz-conjecture"
CONFIG = EXERCISE / ".meta/config.json"


def run_command(command, cwd, env=None):
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return result.returncode, result.stdout


def parse_cases(test_source):
    pattern = re.compile(
        r"\b(?:it|xit)\(\s*(['\"])(.*?)\1\s*,\s*\(\)\s*=>\s*\{",
        re.DOTALL,
    )
    matches = list(pattern.finditer(test_source))
    cases = []

    for index, match in enumerate(matches):
        body_start = match.end()
        body_end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(test_source)
        )
        body = test_source[body_start:body_end]

        input_match = re.search(
            r"steps\(\s*(-?\d+(?:\.\d+)?)\s*\)", body
        )
        expected_match = re.search(r"const expected = (.+)", body)

        if not input_match or not expected_match:
            raise AssertionError(
                f"Could not read input and expected value for: {match.group(2)}"
            )

        raw_expected = expected_match.group(1).strip()
        if raw_expected.startswith(("'", '"')):
            expected = raw_expected[1:-1]
        else:
            expected = (
                float(raw_expected)
                if "." in raw_expected
                else int(raw_expected)
            )

        raw_input = input_match.group(1)
        cases.append({
            "name": match.group(2),
            "input": float(raw_input) if "." in raw_input else int(raw_input),
            "expected": expected,
            "expects_error": "toThrow(expected)" in body,
        })

    if not cases:
        raise AssertionError("No exercise test cases were found.")

    return cases


def main():
    WORK.mkdir(parents=True, exist_ok=True)

    config = json.loads(CONFIG.read_text())
    solution_path = config["files"]["solution"][0]
    test_path = config["files"]["test"][0]
    reference_path = config["files"]["example"][0]

    reference = EXERCISE / reference_path
    test_file = EXERCISE / test_path
    original_tests = test_file.read_text()
    cases = parse_cases(original_tests)

    enabled_tests, enabled_count = re.subn(
        r"\bxit\s*\(", "it(", original_tests
    )
    expected_disabled_count = len(
        re.findall(r"\bxit\s*\(", original_tests)
    )
    if enabled_count != expected_disabled_count:
        raise AssertionError("Not all disabled exercise tests were enabled.")

    (WORK / "inputs.json").write_text(json.dumps(cases, indent=2))

    versions = {}
    for name, command in [
        ("python", ["python3", "--version"]),
        ("node", ["node", "--version"]),
        ("corepack", ["corepack", "--version"]),
        ("yarn", ["corepack", "yarn", "--version"]),
    ]:
        code, output = run_command(command, ROOT)
        if code != 0:
            raise RuntimeError(f"Could not read {name} version:\n{output}")
        versions[name] = output.strip()

    (WORK / "tool-versions.json").write_text(
        json.dumps(versions, indent=2)
    )

    env = os.environ.copy()
    env.update({
        "CI": "1",
        "JEST_WATCH": "false",
        "FORCE_COLOR": "0",
        "YARN_ENABLE_IMMUTABLE_INSTALLS": "false",
    })

    with tempfile.TemporaryDirectory(prefix="collatz-check-") as temp:
        temp_exercise = Path(temp) / "collatz-conjecture"

        # copytree includes dotfiles such as .meta/config.json.
        shutil.copytree(EXERCISE, temp_exercise)

        # Replace only the temporary learner solution with the reference.
        shutil.copy2(reference, temp_exercise / solution_path)
        (temp_exercise / test_path).write_text(enabled_tests)

        install_code, install_output = run_command(
            ["corepack", "yarn", "install"], temp_exercise, env
        )
        (WORK / "install-output.txt").write_text(install_output)
        if install_code != 0:
            raise RuntimeError(
                f"Dependency installation failed (exit {install_code}):\n"
                + install_output
            )

        test_code, test_output = run_command(
            ["corepack", "yarn", "test"], temp_exercise, env
        )
        (WORK / "test-output.txt").write_text(test_output)
        if test_code != 0:
            raise AssertionError(
                f"Exercise test script failed (exit {test_code}):\n"
                + test_output
            )

        summary = re.search(
            r"Tests:\s+(\d+)\s+passed,\s+(\d+)\s+total",
            test_output,
        )
        if not summary:
            raise AssertionError(
                "Could not read Jest's passed/total test count. "
                "Inspect test-output.txt."
            )

        passed, total = map(int, summary.groups())
        if total == 0 or passed != total or total != len(cases):
            raise AssertionError(
                f"Expected {len(cases)} passing tests; got {passed}/{total}."
            )

        runner = temp_exercise / "verify.mjs"
        runner.write_text("""
import { steps as afterSteps } from './.meta/proof.ci.ts';
import { readFileSync } from 'node:fs';

const cases = JSON.parse(readFileSync(process.argv[2], 'utf8'));

function beforeSteps(n) {
  if (n <= 0 || !Number.isInteger(n)) {
    throw new Error('Only positive integers are allowed');
  }
  return calculateBefore(n, 0);
}

function calculateBefore(n, count) {
  if (n === 1) {
    return count;
  } else if (n % 2 === 0) {
    return calculateBefore(n / 2, ++count);
  } else {
    return calculateBefore(n * 3 + 1, ++count);
  }
}

function capture(fn, input) {
  try {
    return { value: fn(input), error: null };
  } catch (error) {
    return { value: null, error: error.message };
  }
}

const results = cases.map((test) => {
  const before = capture(beforeSteps, test.input);
  const after = capture(afterSteps, test.input);
  const matchesExpected = test.expects_error
    ? after.error === test.expected
    : after.error === null && after.value === test.expected;

  return {
    ...test,
    before: before.value,
    beforeError: before.error,
    after: after.value,
    afterError: after.error,
    matchesBeforeAfter:
      before.value === after.value && before.error === after.error,
    matchesExpected,
  };
});

console.log(JSON.stringify(results, null, 2));
""")

        cases_file = Path(temp) / "cases.json"
        cases_file.write_text(json.dumps(cases))
        verify_code, verify_output = run_command(
            [
                "node",
                "--experimental-strip-types",
                str(runner),
                str(cases_file),
            ],
            temp_exercise,
            env,
        )
        if verify_code != 0:
            raise RuntimeError(
                "Could not compare original and refactored implementations:\n"
                + verify_output
            )

        results = json.loads(verify_output)
        (WORK / "results.json").write_text(
            json.dumps(results, indent=2)
        )

        failures = [
            result for result in results
            if not result["matchesBeforeAfter"]
            or not result["matchesExpected"]
        ]
        if failures:
            raise AssertionError(
                "Before/after or expected-result comparison failed. "
                "See results.json."
            )

    (WORK / "run-summary.txt").write_text(
        f"Exercise tests: {passed}/{total} passed\n"
        f"Before/after comparisons: {len(results)}/{len(results)} matched\n"
        f"Expected-result comparisons: {len(results)}/{len(results)} matched\n"
    )
    print(f"PASS: {passed}/{total} exercise tests passed.")
    print(f"PASS: {len(results)} before/after results match.")
    print(f"PASS: {len(results)} results match the exercise expectations.")
    print(f"Evidence saved in: {WORK}")


if __name__ == "__main__":
    main()
