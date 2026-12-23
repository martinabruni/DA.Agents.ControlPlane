---
description: Build and verify the smallest useful MVP.
applyTo: "**"
---

# MVP Development

- Identify the core user outcome and a concrete acceptance criterion. Ask only about decisions that change that outcome. Make reasonable, reversible assumptions for the rest.
- Implement the simplest complete vertical slice from the entry point to the observable result. Reuse existing code and standard library or framework features where practical.
- Handle the normal flow and common failures expected from actual use. Keep the implementation focused on the required functionality and defer speculative features, architecture, scaling, concurrency and optimization until justified by real requirements.
- Keep basic protections appropriate to real data and credentials. Use simple, local development infrastructure and representative test data where feasible.
- Verify through the normal entry point using the smallest practical build, smoke test or direct check that demonstrates the acceptance criterion. Add focused tests when they materially help verify the feature or prevent a relevant regression.
- Fix failures that prevent the intended flow. Finish when the product satisfies the acceptance criterion and report what was verified.
