# split-grant-v2-proto

Deterministic guardrail prototype for `split-grant` workflows, separating authorization, state accounting, audit logging, and invariant verification.

## Modules
- `policy.py` — Role and permission checks
- `ledger.py` — Budget and state mutation tracking
- `audit.py` — Append-only event/audit trail
- `verifier.py` — Deterministic state assertions (budget conservation, ledger consistency, audit completeness)
- `run_v2.py` / `run_demo.py` — Adversarial scenario runners and checks

## Quick Run
```bash
python run_v2.py
python run_demo.py
