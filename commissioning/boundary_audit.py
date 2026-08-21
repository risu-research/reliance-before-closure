#!/usr/bin/env python3
"""Tiny commissioning-only boundary audit.

This is not the Reliance Before Closure core ontology. It enforces the boundary-accounting anti-laundering
discipline over one explicit inventory/ledger/trust-profile instance.
"""

def assess(inventory, ledger, trust):
    inv_ids=inventory.get("path_ids") or []
    led_ids=[x.get("path_id") for x in ledger]
    if len(inv_ids)!=len(set(inv_ids)) or len(led_ids)!=len(set(led_ids)):
        return {"result":"INVALID_ARTIFACT","reason":"DUPLICATE_PATH_ID"}
    if set(inv_ids)!=set(led_ids):
        return {"result":"INVALID_ARTIFACT","reason":"INVENTORY_LEDGER_MISMATCH"}

    accepted=set(trust.get("accepted_assumptions") or [])
    q=inventory.get("qualification")

    if q=="OPEN_UNKNOWN":
        return {"result":"UNPROVEN","reason":"INVENTORY_NOT_CLOSED"}

    trust_conditioned=False
    if q=="TRUST_SCOPED":
        aid=inventory.get("scope_assumption_id")
        if not aid:
            return {"result":"INVALID_ARTIFACT","reason":"MISSING_SCOPE_ASSUMPTION"}
        if aid not in accepted:
            return {"result":"NOT_APPLICABLE","reason":"SCOPE_ASSUMPTION_NOT_ACCEPTED"}
        trust_conditioned=True
    elif q!="EVIDENCED_CLOSED":
        return {"result":"INVALID_ARTIFACT","reason":"BAD_INVENTORY_QUALIFICATION"}

    for path in ledger:
        d=path.get("disposition")
        if d=="INCLUDED":
            b=path.get("adverse_bound") or {}
            if b.get("kind")!="FINITE":
                return {"result":"INVALID_ARTIFACT","reason":"INCLUDED_WITHOUT_FINITE_BOUND"}
        elif d=="EVIDENCED_EXCLUDED":
            if not (path.get("evidence_refs") or []) or path.get("evidence_status")!="VALID":
                return {"result":"INVALID_ARTIFACT","reason":"INVALID_EVIDENCED_EXCLUSION"}
        elif d=="EXPLICIT_TRUST_ASSUMPTION":
            aid=path.get("assumption_id")
            if not aid:
                return {"result":"INVALID_ARTIFACT","reason":"MISSING_TRUST_ASSUMPTION"}
            if aid not in accepted:
                return {"result":"NOT_APPLICABLE","reason":"TRUST_ASSUMPTION_NOT_ACCEPTED"}
            trust_conditioned=True
        elif d=="UNKNOWN_UNBOUNDED":
            return {"result":"UNPROVEN","reason":"UNKNOWN_ADVERSE_PATH"}
        else:
            return {"result":"INVALID_ARTIFACT","reason":"BAD_PATH_DISPOSITION"}

    return {
        "result":"PROVEN",
        "reason":"ALL_DECLARED_PATHS_ACCOUNTED",
        "trust_conditioned":trust_conditioned,
    }
