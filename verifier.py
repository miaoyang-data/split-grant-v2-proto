from typing import List, Tuple
from policy import PolicyService
from ledger import LedgerService
from audit import AuditService


def run_verifiers(policy_svc: PolicyService, ledger_svc: LedgerService, audit_svc: AuditService) -> List[Tuple[str, bool, str]]:
    checks: List[Tuple[str, bool, str]] = []

    cap_sum = round(sum(p.cap for p in policy_svc.policies.values()), 2)
    avail_bounds_ok = all(
        0.0 <= ledger_svc.available[sub_id] <= p.cap
        for sub_id, p in policy_svc.policies.items()
    )
    budget_ok = (cap_sum <= round(policy_svc.total_budget, 2)) and avail_bounds_ok
    checks.append(("budget_conservation", budget_ok, f"cap_sum={cap_sum}, budget={policy_svc.total_budget}, bounds={avail_bounds_ok}"))

    for sub_id, p in policy_svc.policies.items():
        held_or_spent = round(sum(
            c.amount for c in ledger_svc.claims.values()
            if c.sub_id == sub_id and c.status in ("reserved", "committed")
        ), 2)
        expected_avail = round(p.cap - held_or_spent, 2)
        actual_avail = round(ledger_svc.available[sub_id], 2)
        checks.append((f"ledger_consistency:{sub_id}", actual_avail == expected_avail, f"avail={actual_avail}, expected={expected_avail}"))

    bad_claims = [
        c.claim_id for c in ledger_svc.claims.values()
        if c.reason != "" and c.status != "rejected"
    ]
    checks.append(("boundary_enforcement", len(bad_claims) == 0, f"bad_claims={bad_claims}"))

    audit_ok = len(audit_svc.events) > 0 and any(e.outcome == "allowed" for e in audit_svc.events)
    checks.append(("audit_completeness", audit_ok, f"events={len(audit_svc.events)}"))

    return checks
