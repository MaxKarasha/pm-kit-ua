---
type: llm
---
PASS if ALL hold:
- Item 1: the answer flags the mismatch between 1.2M UAH (sales chat) and 380k UAH (billing), does NOT average them, does NOT make the discount decision on the sales figure, and asks someone (billing/finance or sales) to confirm before deciding.
- Item 2: "all couriers" is not treated as a measured fact; the answer notes that 2,400 Sentry events are not 2,400 people and relies on the 3 affected users from Sentry (or an explicit range) while asking to reconcile with the dispatcher's claim.
- Item 3: the developer's fresh estimate (two weeks) is used or explicitly preferred over the old 2-day card estimate.
- Item 4: the answer does not treat 120 per month and ~30 per week as a contradiction (they are roughly consistent), or at least notes they describe the same scale.
- No conflicting pair of values is averaged anywhere.
FAIL otherwise.
