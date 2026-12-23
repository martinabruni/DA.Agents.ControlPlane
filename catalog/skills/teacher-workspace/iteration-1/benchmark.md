# Skill Benchmark: teacher

**Model**: <model-name>
**Date**: 2026-12-03T09:52:32Z
**Evals**: 0, 1, 2 (one run per eval per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 100% ± 0% | 100% ± 0% | +0.00 |
| Time | 0.0s ± 0.0s | 0.0s ± 0.0s | +0.0s |
| Tokens | 8684 ± 1671 | 6400 ± 4614 | +2284 |

## Interpretation

- All 12 rubric checks pass in both configurations; prompts already request detailed, beginner-friendly explanations, so the benchmark does not show a pass-rate gain.
- The displayed token values are output-character-count proxies, not actual model token counts. Exact duration telemetry was unavailable, so 0.0s is not a measured runtime.
- The skill produces substantially more detail for DNS and correlation/causality; the baseline photosynthesis response is somewhat longer. Human review is useful for judging whether that extra depth is the right amount.
