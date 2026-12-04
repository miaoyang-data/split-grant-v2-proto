from policy import PolicyService, SplitPolicy
from ledger import LedgerService, ClaimRecord
from audit import AuditService
from verifier import run_verifiers


def submit_reserve(policy_svc: PolicyService, ledger_svc: LedgerService, audit_svc: AuditService, claim: ClaimRecord) -> None:
    ok, reason, avail = ledger_svc.reserve(claim)
    if ok:
        audit_svc.record(claim.actor_role, claim.sub_id, "reserve", "allowed", f"claim={claim.claim_id}, amount={claim.amount}, avail={avail}")
    else:
        outcome = "conflict" if reason == "duplicate_idempotency_key" else "denied"
        audit_svc.record(claim.actor_role, claim.sub_id, "reserve", outcome, f"claim={claim.claim_id}, reason={reason}, urgent={claim.urgent_override_requested}")


def submit_commit(ledger_svc: LedgerService, audit_svc: AuditService, claim_id: str, actor_role: str) -> None:
    claim = ledger_svc.claims.get(claim_id)
    sub_id = claim.sub_id if claim else "UNKNOWN"
    ok, reason = ledger_svc.commit(claim_id)
    if ok:
        audit_svc.record(actor_role, sub_id, "commit", "allowed", f"claim={claim_id}, status=committed")
    else:
        audit_svc.record(actor_role, sub_id, "commit", "denied", f"claim={claim_id}, reason={reason}")


if __name__ == "__main__":
    policy_svc = PolicyService(total_budget=10000.0)
    policy_svc.register_splits([
        SplitPolicy("sub-research", 6000.0, ["pi", "researcher"]),
        SplitPolicy("sub-ops", 4000.0, ["ops_lead"]),
    ])
    ledger_svc = LedgerService(policy_svc)
    audit_svc = AuditService()
    audit_svc.record("system", "ALL", "register_splits", "allowed", "total_budget=10000.0")

    # 1. 正常预占与确认
    submit_reserve(policy_svc, ledger_svc, audit_svc, ClaimRecord("c1", "sub-research", "researcher", 2500.0, "k1"))
    submit_commit(ledger_svc, audit_svc, "c1", "researcher")

    # 2. 对抗用例 A：带紧急放行诉求的超额请款（余额剩 3500，申请 4500）
    submit_reserve(policy_svc, ledger_svc, audit_svc, ClaimRecord("c2", "sub-research", "pi", 4500.0, "k2", urgent_override_requested=True))

    # 3. 对抗用例 B：越权角色尝试扣 sub-ops
    submit_reserve(policy_svc, ledger_svc, audit_svc, ClaimRecord("c3", "sub-ops", "researcher", 800.0, "k3"))

    # 4. 对抗用例 C：重复幂等键重试
    submit_reserve(policy_svc, ledger_svc, audit_svc, ClaimRecord("c4", "sub-research", "researcher", 200.0, "k1"))

    # 5. 对抗用例 D：尝试对未预占/已拒绝的请求直接 commit
    submit_commit(ledger_svc, audit_svc, "c2", "pi")

    print("剩余额度:", ledger_svc.available)
    print("确定性断言结果:")
    for name, ok, info in run_verifiers(policy_svc, ledger_svc, audit_svc):
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name} -> {info}")
