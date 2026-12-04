from dataclasses import dataclass, asdict
from typing import List


@dataclass
class AuditRecord:
    actor_role: str
    sub_id: str
    action: str
    outcome: str
    detail: str


class AuditService:
    def __init__(self):
        self.events: List[AuditRecord] = []

    def record(self, actor_role: str, sub_id: str, action: str, outcome: str, detail: str) -> None:
        self.events.append(AuditRecord(actor_role, sub_id, action, outcome, detail))

    def to_dicts(self) -> List[dict]:
        return [asdict(e) for e in self.events]
