# Sieve: Mutation-Driven Regression Check

## Contract

The exercise returns every prime number from 2 through the supplied limit, inclusive. In particular, 1 has no primes at or below it, while 2 is itself prime.

## Deliberate mutant

In a scratch copy of the maintained reference, change the special case for a limit of 2 from returning the one-element list containing the limit to returning an empty list.

- Mutated behavior: `primes(2)` returns `[]`.
- Contract behavior: `primes(2)` returns `[2]`.
- Smallest diagnostic input: `2`. The adjacent lower-boundary input `1` correctly returns `[]` and does not enter this special case.

## Existing rejecting case

The enabled version of **find first prime** rejects this mutant:

- Test ID: `4afe9474-c705-4477-9923-840e1024cc2b`
- Input: `2`
- Expected result: `[2]`
- Mutant result: `[]`

The checker runs the original reference and the mutant against the same complete set of exercise cases in a temporary copy. The learner stub and generated test files in the repository are not changed. No additional test is proposed because the existing case already detects this semantic mutation.
