# Rational numbers: canonical addition cases

The rational-numbers metadata contains 43 canonical case entries. All 43 remain included; there are no explicit `include = false` entries. The three selected UUIDs are ordinary arithmetic coverage supported by TypeScript's signed `number` operations, not exclusions for language limitations.

| UUID | Canonical case | TypeScript reference behavior | Decision |
| --- | --- | --- | --- |
| `0ba4d988-044c-4ed5-9215-4d0bb8d0ae9f` | Add two positive rational numbers | `Rational.add()` computes `this.numerator * that.denominator + that.numerator * this.denominator` over the product of denominators. The constructor reduces `1/2 + 2/3` to `7/6`. | Included; normal positive arithmetic |
| `88ebc342-a2ac-4812-a656-7b664f718b6a` | Add a positive rational number and a negative rational number | The same operation accepts signed numerators: `1*3 + (-2)*2 = -1`, over `2*3`; the constructor yields `-1/6`. | Included; TypeScript supports signed numbers |
| `92ed09c2-991e-4082-a602-13557080205c` | Add two negative rational numbers | The same operation computes `(-1)*3 + (-2)*2 = -7`, over `2*3`; the constructor yields `-7/6`. | Included; TypeScript supports signed numbers |

The `Rational` constructor calls `reduce()` and `ensureSignInNumerator()`, so the expected results are returned in lowest terms with a positive denominator. No canonical inclusion value is changed by this contribution.

## Verification

Run `python3 work/R47-T031/check.py` from the repository root. The checker parses the TOML, verifies the UUID-to-test-name mapping and unchanged 43-included/0-excluded counts, then copies the exercise (including dotfiles) into a temporary directory. It substitutes `.meta/proof.ci.ts` only in that copy, enables the skipped canonical test declarations there, and invokes the exercise's own `test` package script with Jest watch mode disabled. Evidence is written to `work/R47-T031/`.
