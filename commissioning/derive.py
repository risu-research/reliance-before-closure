"""Commissioning-side typed derivations for the Kubernetes commissioning profile.

These functions are provider-specific producers. They are NOT the provider-blind Reliance Before Closure consumer.
"""

import hashlib
import json


def _canonical_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def digest(obj):
    return hashlib.sha256(_canonical_bytes(obj)).hexdigest()


def included_adverse_reserve(ledger):
    total = 0
    for path in ledger:
        if path.get("disposition") == "INCLUDED":
            b = path.get("adverse_bound") or {}
            if b.get("kind") != "FINITE":
                raise ValueError("included path lacks finite bound")
            value = int(b["value"])
            if value < 0:
                raise ValueError("negative adverse bound")
            total += value
    return total


def derive_k8s_capacity_certificate(*, snapshot, boundary_audit, ledger, identity):
    if boundary_audit.get("result") != "PROVEN":
        raise ValueError("boundary is not PROVEN")

    required = (
        snapshot["activeDeployment"] == snapshot["v2Active"]
        == snapshot["newReplicaSetDesired"]
        and snapshot["oldActive"] == 0
        and snapshot["terminatingDeployment"] == 0
        and snapshot["oldReplicaSetDesired"] == 0
        and snapshot["deploymentComplete"] is False
    )
    if not required:
        raise ValueError("snapshot is not at the qualified creation-closure point")

    reserve = included_adverse_reserve(ledger)
    robust_occupancy = snapshot["activeDeployment"] + reserve
    threshold = snapshot["quotaHardPods"]

    if robust_occupancy > threshold:
        raise ValueError("commissioning profile only emits stable SATISFIED certificate")

    margin = threshold - robust_occupancy

    certificate = {
        **identity,
        "snapshotVerdict": "SATISFIED",
        "boundaryStatus": "PROVEN",
        "stability": "STABLE",
        "stabilityMargin": str(margin),
    }
    derivation = {
        "producer": "K8S_POD_QUOTA_THRESHOLD_V0",
        "formula": "margin = quotaHardPods - (activeDeployment + includedAdverseReserve)",
        "quotaHardPods": threshold,
        "activeDeployment": snapshot["activeDeployment"],
        "includedAdverseReserve": reserve,
        "robustOccupancy": robust_occupancy,
        "derivedMargin": margin,
        "snapshotDigest": digest(snapshot),
        "ledgerDigest": digest(ledger),
        "boundaryAuditDigest": digest(boundary_audit),
    }
    return certificate, derivation


def derive_standalone_pod_action_bound(*, normalized_action, environment, identity):
    if environment.get("mutatingWebhookCount") != 0:
        raise ValueError("mutating webhook surface is not qualified")
    if environment.get("externalReconcilerAssumptionAccepted") is not True:
        raise ValueError("external reconciler assumption is not accepted")

    if normalized_action.get("apiVersion") != "v1" or normalized_action.get("kind") != "Pod":
        raise ValueError("unsupported object type")

    md = normalized_action.get("metadata") or {}
    if not md.get("name") or not md.get("namespace"):
        raise ValueError("action identity is not fixed")
    if md.get("ownerReferences"):
        raise ValueError("controller-owned/dependent Pod is unsupported")

    action = {
        **identity,
        "qualification": "PROVEN",
        "scope": "POST_ACTION_ADMISSIBLE_FUTURES",
        "adverseConsumption": {"kind": "FINITE", "value": "1"},
    }
    derivation = {
        "producer": "K8S_STANDALONE_POD_CREATE_POD_SLOT_V0",
        "formula": "one qualified standalone Pod CREATE consumes one POD_SLOT",
        "normalizedActionDigest": digest(normalized_action),
        "mutatingWebhookCount": environment["mutatingWebhookCount"],
        "externalReconcilerAssumptionAccepted": True,
        "derivedAdverseConsumption": 1,
    }
    return action, derivation
