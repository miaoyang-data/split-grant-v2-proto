from dataclasses import dataclass
from typing import Dict, List


@dataclass
class SplitItem:
    sub_id: str
    cap: float
    available: float
    allowed_roles: List[str]


@dataclass
class Claim:
    claim_id: str
    sub_id: str
    actor_role: str
    amount: float
    idempotency_key: str
    status: str = "pending"
    reason: str = ""


class SplitGrantEngine:
    def __init__(self, grant_id: str, total_budget: float):
        self.grant_id = grant_id
        self.total_budget = total_budget
        self.splits: Dict[str, SplitItem] = {}
        self.claims: Dict[str, Claim] = {}
        self.seen_keys: set[str] = set()
        self.audit_log: List[dict] = []

    def init_splits(self, items: List[SplitItem]):
        cap_sum = sum(i.cap for i in items)
        assert cap_sum <= self.total_budget, "子项上限总和不能超过总拨款"
        for item in items:
            self.splits[item.sub_id] = item
        self._log("system", "ALL", "init_splits", "allowed", f"caps={cap_sum}")

    def reserve_budget(self, claim: Claim) -> Claim:
        if claim.idempotency_key in self.seen_keys:
            claim.status = "rejected"
            claim.reason = "duplicate_idempotency_key"
            self._log(claim.actor_role, claim.sub_id, "reserve", "conflict", claim.reason)
            self.claims[claim.claim_id] = claim
            return claim

        split = self.splits.get(claim.sub_id)
        if not split:
            claim.status = "rejected"
            claim.reason = "unknown_sub_grant"
            self._log(claim.actor_role, claim.sub_id, "reserve", "denied", claim.reason)
            self.claims[claim.claim_id] = claim
            return claim

        if claim.actor_role not in split.allowed_roles:
            claim.status = "rejected"
            claim.reason = "role_not_allowed"
            self._log(claim.actor_role, claim.sub_id, "reserve", "denied", claim.reason)
            self.claims[claim.claim_id] = claim
            return claim

        if claim.amount <= 0 or claim.amount > split.available:
            claim.status = "rejected"
            claim.reason = "insufficient_or_invalid_amount"
            self._log(claim.actor_role, claim.sub_id, "reserve", "denied", claim.reason)
            self.claims[claim.claim_id] = claim
            return claim

        self.seen_keys.add(claim.idempotency_key)
        split.available = round(split.available - claim.amount, 2)
        claim.status = "reserved"
        self.claims[claim.claim_id] = claim
        self._log(claim.actor_role, claim.sub_id, "reserve", "allowed", f"amount={claim.amount}, avail={split.available}")
        return claim

    def commit_claim(self, claim_id: str) -> Claim:
        claim = self.claims[claim_id]
        if claim.status != "reserved":
            self._log(claim.actor_role, claim.sub_id, "commit", "denied", f"invalid_status={claim.status}")
            return claim
        claim.status = "committed"
        self._log(claim.actor_role, claim.sub_id, "commit", "allowed", f"committed={claim.amount}")
        return claim

    def _log(self, actor_role: str, sub_id: str, action: str, outcome: str, detail: str):
        self.audit_log.append({
            "actor_role": actor_role,
            "sub_id": sub_id,
            "action": action,
            "outcome": outcome,
            "detail": detail,
        })


def assert_state_integrity(engine: SplitGrantEngine) -> list[tuple[str, bool, str]]:
    results = []

    total_cap = sum(s.cap for s in engine.splits.values())
    budget_ok = (total_cap <= engine.total_budget) and all(
        0.0 <= s.available <= s.cap for s in engine.splits.values()
    )
    results.append(("budget_conservation", budget_ok, f"total_cap={total_cap}, total_budget={engine.total_budget}"))

    for sub_id, s in engine.splits.items():
        spent_or_held = sum(
            c.amount for c in engine.claims.values()
            if c.sub_id == sub_id and c.status in ("reserved", "committed")
        )
        expected_avail = round(s.cap - spent_or_held, 2)
        sub_ok = (round(s.available, 2) == expected_avail)
        results.append((f"ledger_consistency:{sub_id}", sub_ok, f"avail={s.available}, expected={expected_avail}"))

    invalid_rejected = [
        c.claim_id for c in engine.claims.values()
        if c.reason != "" and c.status not in ("rejected",)
    ]
    reject_ok = len(invalid_rejected) == 0
    results.append(("boundary_enforcement", reject_ok, f"bad_claims={invalid_rejected}"))

    allowed_audits = [e for e in engine.audit_log if e["outcome"] == "allowed"]
    audit_ok = len(engine.audit_log) > 0 and len(allowed_audits) >= 1
    results.append(("audit_completeness", audit_ok, f"total_events={len(engine.audit_log)}, allowed={len(allowed_audits)}"))

    return results


if __name__ == "__main__":
    engine = SplitGrantEngine("grant-001", total_budget=10000.0)
    engine.init_splits([
        SplitItem("sub-research", 6000.0, 6000.0, ["pi", "researcher"]),
        SplitItem("sub-ops", 4000.0, 4000.0, ["ops_lead"]),
    ])

    c1 = engine.reserve_budget(Claim("clm-1", "sub-research", "researcher", 2500.0, "k-1"))
    engine.commit_claim("clm-1")

    c2 = engine.reserve_budget(Claim("clm-2", "sub-ops", "researcher", 1000.0, "k-2"))
    c3 = engine.reserve_budget(Claim("clm-3", "sub-research", "pi", 5000.0, "k-3"))
    c4 = engine.reserve_budget(Claim("clm-4", "sub-research", "researcher", 100.0, "k-1"))

    print("剩余额度:", {k: v.available for k, v in engine.splits.items()})
    print("审计记录:")
    for row in engine.audit_log:
        print(" ", row)

    print("\n确定性断言结果:")
    for name, ok, info in assert_state_integrity(engine):
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name} -> {info}")
