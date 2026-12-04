from dataclasses import dataclass
from typing import Dict, List


@dataclass
class SplitPolicy:
    sub_id: str
    cap: float
    allowed_roles: List[str]


class PolicyService:
    def __init__(self, total_budget: float):
        self.total_budget = total_budget
        self.policies: Dict[str, SplitPolicy] = {}

    def register_splits(self, policies: List[SplitPolicy]) -> None:
        cap_sum = round(sum(p.cap for p in policies), 2)
        if cap_sum > round(self.total_budget, 2):
            raise ValueError(f"cap_sum={cap_sum} exceeds total_budget={self.total_budget}")
        self.policies = {p.sub_id: p for p in policies}

    def check_reserve(self, actor_role: str, sub_id: str, amount: float) -> tuple[bool, str]:
        policy = self.policies.get(sub_id)
        if not policy:
            return False, "unknown_sub_grant"
        if actor_role not in policy.allowed_roles:
            return False, "role_not_allowed"
        if amount <= 0:
            return False, "invalid_amount"
        if amount > policy.cap:
            return False, "exceeds_sub_cap"
        return True, "ok"
