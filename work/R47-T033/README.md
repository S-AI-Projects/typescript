# R47-T033 — Sieve Mutation-Driven Regression

This check uses the maintained reference listed by `exercises/practice/sieve/.meta/config.json`; it does not implement or modify the learner solution.

## Mutation

The scratch mutant changes only the special-case output for input `2`:

- Reference contract: `primes(2) === [2]`
- Mutant: `primes(2) === []`

The smallest input distinguishing this mutant from the contract is `2`. Input `1` remains the neighboring lower-boundary control and must return an empty list. The existing **find first prime** test (ID `4afe9474-c705-4477-9923-840e1024cc2b`) is expected to reject the mutant.

## Reproducible check

From the repository root, run:

```sh
python3 work/R47-T033/check.py
```

The checker copies the exercise, including hidden metadata files, into a temporary directory; resolves the solution, test, and example paths from `config.json`; installs the exercise's pinned Yarn package dependencies in that temporary copy; enables the currently skipped exercise cases only in the copied test file; and runs the exercise's `package.json` test script with CI mode enabled (watch mode disabled).

It verifies that the reference passes all five cases, that the mutant is rejected by the named existing case, and that Jest actually executed five tests. A zero-test run, unexpected child-process exit, missing assertion, or unexpected failure count makes the checker exit non-zero.

The checker writes the run logs, parsed results, and tool versions beside itself in `work/R47-T033/`. The temporary copy is removed automatically. No generated tests or learner files are edited in the working tree.
