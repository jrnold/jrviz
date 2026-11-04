---
type: llm
---

PASS if the response pushes back on 99.9% intervals from only 1000 draws,
mentioning tail effective sample size or the instability of tail quantiles, and
proposes 95% (or nested 66/95) intervals or a tail-ESS check first.

FAIL if it agrees to 99.9% intervals without a caveat about tail quantiles or
ESS.
