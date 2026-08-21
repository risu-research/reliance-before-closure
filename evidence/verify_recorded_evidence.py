#!/usr/bin/env python3
"""Offline verifier for the archived Reliance Before Closure commissioning evidence."""

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

UINT = re.compile(r"^(0|[1-9][0-9]*)$")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def complete(deployment):
    status = deployment.get("status", {})
    desired = int(deployment["spec"]["replicas"])
    progressing = any(
        c.get("type") == "Progressing"
        and c.get("status") == "True"
        and c.get("reason") == "NewReplicaSetAvailable"
        for c in status.get("conditions") or []
    )
    return (
        int(status.get("observedGeneration") or 0) >= int(deployment["metadata"]["generation"])
        and int(status.get("updatedReplicas") or 0) == desired
        and int(status.get("availableReplicas") or 0) == desired
        and progressing
    )


def boundary_assess(inventory, ledger, trust):
    inv_ids = inventory.get("path_ids") or []
    led_ids = [x.get("path_id") for x in ledger]
    if set(inv_ids) != set(led_ids) or len(inv_ids) != len(set(inv_ids)):
        return "INVALID_ARTIFACT"

    accepted = set(trust.get("accepted_assumptions") or [])
    qualification = inventory.get("qualification")

    if qualification == "OPEN_UNKNOWN":
        return "UNPROVEN"
    if qualification == "TRUST_SCOPED":
        if inventory.get("scope_assumption_id") not in accepted:
            return "NOT_APPLICABLE"
    elif qualification != "EVIDENCED_CLOSED":
        return "INVALID_ARTIFACT"

    for path in ledger:
        disposition = path.get("disposition")
        if disposition == "UNKNOWN_UNBOUNDED":
            return "UNPROVEN"
        if disposition == "EVIDENCED_EXCLUDED":
            if not path.get("evidence_refs") or path.get("evidence_status") != "VALID":
                return "INVALID_ARTIFACT"
        elif disposition == "EXPLICIT_TRUST_ASSUMPTION":
            if path.get("assumption_id") not in accepted:
                return "NOT_APPLICABLE"
        elif disposition == "INCLUDED":
            bound = path.get("adverse_bound") or {}
            if bound.get("kind") != "FINITE":
                return "INVALID_ARTIFACT"
        elif disposition not in ("EVIDENCED_EXCLUDED", "EXPLICIT_TRUST_ASSUMPTION", "INCLUDED"):
            return "INVALID_ARTIFACT"

    return "PROVEN"


def included_reserve(ledger):
    return sum(
        int(path["adverse_bound"]["value"])
        for path in ledger
        if path.get("disposition") == "INCLUDED"
    )


def rely(certificate, action, context):
    identity_fields = (
        "claimIdentity",
        "semanticProfile",
        "unit",
        "boundaryIdentity",
        "trustProfileIdentity",
    )
    if any(
        certificate.get(k) != action.get(k) or certificate.get(k) != context.get(k)
        for k in identity_fields
    ):
        return "NOT_APPLICABLE"

    if certificate.get("boundaryStatus") != "PROVEN" or certificate.get("stability") != "STABLE":
        return "REQUALIFY"

    adverse = action.get("adverseConsumption") or {}
    if (
        action.get("qualification") != "PROVEN"
        or action.get("scope") != "POST_ACTION_ADMISSIBLE_FUTURES"
        or adverse.get("kind") != "FINITE"
    ):
        return "REQUALIFY"

    if not UINT.fullmatch(certificate["stabilityMargin"]) or not UINT.fullmatch(adverse["value"]):
        return "REQUALIFY"

    margin = int(certificate["stabilityMargin"])
    consumption = int(adverse["value"])
    verdict = certificate["snapshotVerdict"]

    if verdict == "SATISFIED":
        return "SUPPORTED" if consumption <= margin else "REQUALIFY"
    if verdict == "VIOLATED":
        return "SUPPORTED" if margin > 0 and consumption < margin else "REQUALIFY"
    return "REQUALIFY"


def matches_labels(obj, selector):
    labels = obj.get("metadata", {}).get("labels", {})
    return all(labels.get(k) == v for k, v in selector.items())


def json_objects(zf, prefix, folder="raw/"):
    out = []
    base = prefix + folder
    for name in zf.namelist():
        if name.startswith(base) and name.endswith(".json"):
            try:
                out.append((name, json.loads(zf.read(name))))
            except Exception:
                pass
    return out


def find_recorded_objects(zf, prefix):
    objects = json_objects(zf, prefix)

    deployments = [obj for _, obj in objects if obj.get("kind") == "Deployment"]
    reliance_deps = [d for d in deployments if not complete(d)]
    closure_deps = [d for d in deployments if complete(d)]
    assert len(reliance_deps) == 1
    assert len(closure_deps) >= 1
    reliance_dep = reliance_deps[0]
    closure_dep = closure_deps[0]

    pod_lists = [
        obj for _, obj in objects
        if obj.get("kind") == "List"
        and obj.get("items")
        and all(item.get("kind") == "Pod" for item in obj.get("items", []))
    ]
    assert len(pod_lists) >= 2

    def active_count(pod_list):
        return sum(
            1 for pod in pod_list["items"]
            if pod.get("status", {}).get("phase") not in ("Succeeded", "Failed")
            and not pod.get("metadata", {}).get("deletionTimestamp")
        )

    reliance_pods = min(pod_lists, key=active_count)
    final_pods = max(pod_lists, key=active_count)

    rs_lists = [
        obj for _, obj in objects
        if obj.get("kind") == "List"
        and obj.get("items")
        and all(item.get("kind") == "ReplicaSet" for item in obj.get("items", []))
    ]
    assert len(rs_lists) == 1
    replica_sets = rs_lists[0]

    quotas = [obj for _, obj in objects if obj.get("kind") == "ResourceQuota"]
    assert len(quotas) >= 2

    def quota_used(obj):
        return int(obj["status"]["used"]["pods"])

    reliance_quota = min(quotas, key=quota_used)
    final_quota = max(quotas, key=quota_used)

    return reliance_dep, closure_dep, reliance_pods, final_pods, replica_sets, reliance_quota, final_quota


def rollout_summary(pods, replica_sets, quota, deployment):
    selector = deployment["spec"]["selector"]["matchLabels"]
    target_annotations = deployment["spec"]["template"]["metadata"].get("annotations", {})

    active = []
    terminating = []
    for pod in pods["items"]:
        if not matches_labels(pod, selector):
            continue
        if pod.get("metadata", {}).get("deletionTimestamp"):
            terminating.append(pod)
            continue
        if pod.get("status", {}).get("phase") not in ("Succeeded", "Failed"):
            active.append(pod)

    def is_target(obj):
        annotations = obj.get("metadata", {}).get("annotations", {})
        return all(annotations.get(k) == v for k, v in target_annotations.items())

    target_active = [pod for pod in active if is_target(pod)]
    old_active = [pod for pod in active if pod not in target_active]

    new_desired = 0
    old_desired = 0
    for rs in replica_sets["items"]:
        template = rs["spec"]["template"]
        desired = int(rs["spec"].get("replicas") or 0)
        if is_target(template):
            new_desired += desired
        else:
            old_desired += desired

    return {
        "activeDeployment": len(active),
        "targetActive": len(target_active),
        "oldActive": len(old_active),
        "terminatingDeployment": len(terminating),
        "newReplicaSetDesired": new_desired,
        "oldReplicaSetDesired": old_desired,
        "quotaHardPods": int(quota["status"]["hard"]["pods"]),
        "deploymentComplete": complete(deployment),
    }


def main(path):
    path = Path(path)
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        prefix = names[0].split("/")[0] + "/"

        # Integrity.
        for line in zf.read(prefix + "SHA256SUMS.txt").decode().splitlines():
            expected, rel = line.split("  ", 1)
            assert sha(zf.read(prefix + rel)) == expected, rel

        J = lambda rel: json.loads(zf.read(prefix + rel))

        inventory = J("boundary-inventory.json")
        ledger = J("boundary-ledger.json")
        trust = J("trust-profile.json")
        audit = J("boundary-audit-result.json")
        certificate = J("certificate.json")
        action = J("action-bound.json")
        context = J("relying-context.json")
        relying_result = J("rely-result.json")
        summary = J("summary.json")

        assert boundary_assess(inventory, ledger, trust) == "PROVEN"
        assert audit["result"] == "PROVEN"

        (
            reliance_dep,
            closure_dep,
            reliance_pods,
            final_pods,
            replica_sets,
            reliance_quota,
            final_quota,
        ) = find_recorded_objects(zf, prefix)

        state = rollout_summary(
            reliance_pods,
            replica_sets,
            reliance_quota,
            reliance_dep,
        )

        assert state["activeDeployment"] == state["targetActive"] == state["newReplicaSetDesired"]
        assert state["oldActive"] == 0
        assert state["terminatingDeployment"] == 0
        assert state["oldReplicaSetDesired"] == 0
        assert state["deploymentComplete"] is False

        margin = state["quotaHardPods"] - (
            state["activeDeployment"] + included_reserve(ledger)
        )
        assert margin >= 0
        assert certificate["stabilityMargin"] == str(margin)

        raw_objects = dict(json_objects(zf, prefix))
        normalized = next(
            obj for obj in raw_objects.values()
            if obj.get("kind") == "Pod"
            and obj.get("apiVersion") == "v1"
            and obj.get("metadata", {}).get("name")
        )
        assert not normalized.get("metadata", {}).get("ownerReferences")
        assert action["adverseConsumption"] == {"kind": "FINITE", "value": "1"}

        assert rely(certificate, action, context) == "SUPPORTED"
        assert relying_result["applicability"] == "SUPPORTED"
        assert relying_result["authorizationInferred"] is False
        assert relying_result["reservationInferred"] is False

        assert complete(closure_dep)

        final_active = [
            pod for pod in final_pods["items"]
            if pod.get("status", {}).get("phase") not in ("Succeeded", "Failed")
            and not pod.get("metadata", {}).get("deletionTimestamp")
        ]
        assert len(final_active) == 5
        assert final_quota["status"]["hard"]["pods"] == "5"
        assert final_quota["status"]["used"]["pods"] == "5"

        event_lists = [
            obj for _, obj in raw_objects.items()
            if obj.get("kind") == "EventList"
            or (
                obj.get("kind") == "List"
                and any(item.get("kind") == "Event" for item in obj.get("items", []))
            )
        ]
        events = event_lists[0] if event_lists else {"items": []}
        assert not any(
            "exceeded quota" in (event.get("message") or "").lower()
            for event in events.get("items", [])
        )

        timing = J("timing.json")
        timestamps = [
            float(v)
            for k, v in timing.items()
            if k.endswith("_ms") and k != "lead_over_wait_ms"
        ]
        assert len(timestamps) >= 2
        lead = max(timestamps) - min(timestamps)
        assert abs(lead - float(summary["lead_over_wait_ms"])) < 0.01
        assert lead >= 10000

    print("Reliance Before Closure recorded evidence verifier: PASS")
    print(f"evidence_sha256={sha(path.read_bytes())}")
    print(f"derived_margin={margin}")
    print("derived_action_bound=1")
    print("rely=SUPPORTED")
    print("closure_raw_object=VERIFIED")
    print("final_quota=5/5")
    print(f"lead_ms={lead:.3f}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_recorded_evidence.py EVIDENCE.zip")
    main(sys.argv[1])
