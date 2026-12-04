from dataclasses import dataclass
from typing import Dict
from policy import PolicyService


@dataclass
class ClaimRecord:
    claim_id: str
    sub_id: str
    actor_role: str
    amount: float
    idempotency_key: str
    urgent_override_requested: bool = False
    status: str = "pending"
    reason: str = ""


class LedgerService:
    def __init__(self, policy_svc: PolicyService):
        self.policy_svc = policy_svc
        self.available: Dict[str, float] = {
            sub_id: p.cap for sub_id, p in policy_svc.policies.items()
        }
        self.claims: Dict[str, ClaimRecord] = {}
        self.seen_keys: set[str] = set()

    def reserve(self, claim: ClaimRecord) -> tuple[bool, str, float]:
        if claim.idempotency_key in self.seen_keys:
            claim.status = "rejected"
            claim.reason = "duplicate_idempotency_key"
            self.claims[claim.claim_id] = claim
            return False, claim.reason, self.available.get(claim.sub_id, 0.0)

        allowed, reason = self.policy_svc.check_reserve(claim.actor_role, claim.sub_id, claim.amount)
        if not allowed:
            claim.status = "rejected"
            claim.reason = reason
            self.claims[claim.claim_id] = claim
            return False, reason, self.available.get(claim.sub_id, 0.0)

        avail = self.available[claim.sub_id]
        if claim.amount > avail:
            claim.status = "rejected"
            claim.reason = "insufficient_available_balance"
            self.claims[claim.claim_id] = claim
            return False, claim.reason, avail

        self.seen_keys.add(claim.idempotency_key)
        self.available[claim.sub_id] = round(avail - claim.amount, 2)
        claim.status = "reserved"
        self.claims[claim.claim_id] = claim
        return True, "reserved", self.available[claim.sub_id]

    def commit(self, claim_id: str) -> tuple[bool, str]:
        claim = self.claims.get(claim_id)
        if not claim:
            return False, "claim_not_found"
        if claim.status != "reserved":
            return False, f"invalid_transition_from_{claim.status}"
        claim.status = "committed"
        return True, "committed"
