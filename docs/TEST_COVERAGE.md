# Ujuzi.Space Test Coverage

Coverage policy and how to measure it. Per-app percentages change with every merge, so generate a fresh report rather than relying on numbers in this document.

---

## Configuration

Coverage is configured in `pyproject.toml`:

- **`[tool.coverage.run] source`** — `accounts admin_portal ai_assistant api bookings workrooms community common content documents identity integrations jobs marketplace messaging payments profiles retainers security services sitewide users`
- **omit** — `*/migrations/*`, `*/tests/*`, `*/tests.py`, `manage.py`
- **`[tool.coverage.report]`** — `fail_under = 66`, `skip_empty`, `show_missing`

## Policy

| Scope | Requirement | Enforced by |
|-------|-------------|-------------|
| Full suite | `fail_under` ratchet (baseline 67% as of 2026-07). Raise it as coverage improves; never lower it. | `coverage report` |
| `retainers` / `security` | 80% | `tools/run_quality_gate.py` (focused report) |
| Money paths (payments, bookings, jobs escrow, security) | Target 95%+ | Review |

Wave targets for the overall floor: 70% → 75% → 80% → 85%.

The required quality gate runs a subset of suites under coverage and reports with `--fail-under=0` (so the subset does not trip the full-suite floor), then applies the focused retainers/security threshold. See [TESTING_STRATEGY.md](TESTING_STRATEGY.md#quality-gate).

## Generating a Report

```bash
coverage erase
coverage run -m pytest
coverage report            # applies fail_under
coverage html              # htmlcov/index.html
```

## Where Coverage Is Thinnest

When adding tests, prioritise:

- View permission checks for role-specific pages (creator dashboard, agency dashboard, admin portal).
- Payment, escrow (`JobMilestone`) and payout flows.
- Data migrations that map legacy values (e.g. document/AI categories mapped to `OTHER`).

---

## Related Documentation

- [Testing Strategy](TESTING_STRATEGY.md)
- [Performance Testing](PERFORMANCE_TESTING.md)
