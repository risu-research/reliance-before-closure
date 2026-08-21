"""Reliance Before Closure THRESHOLD_SLACK_V0 minimal semantic consumer.

No provider logic, evidence discovery, authorization, reservation, execution,
cryptography, or transaction state.

Inputs are already-verified semantic objects.
"""

import re

_CANONICAL_UINT = re.compile(r"^(0|[1-9][0-9]*)$")

_ID_FIELDS = (
    "claimIdentity",
    "semanticProfile",
    "unit",
    "boundaryIdentity",
    "trustProfileIdentity",
)


def _same_identity(certificate, action, context):
    return all(
        certificate.get(k) == action.get(k) == context.get(k)
        for k in _ID_FIELDS
    )


def _out(applicability, reason):
    return {
        "applicability": applicability,
        "reason": reason,
        "authorizationInferred": False,
        "reservationInferred": False,
    }


def _uint(value):
    if not isinstance(value, str) or not _CANONICAL_UINT.fullmatch(value):
        return None
    return int(value)


def rely(certificate, action, context):
    """Return semantic applicability only."""
    if not _same_identity(certificate, action, context):
        return _out("NOT_APPLICABLE", "SEMANTIC_IDENTITY_MISMATCH")

    if (
        certificate.get("semanticProfile") != "THRESHOLD_SLACK_V0"
        or certificate.get("boundaryStatus") != "PROVEN"
        or certificate.get("stability") != "STABLE"
    ):
        return _out("REQUALIFY", "CERTIFICATE_NOT_RELIANCE_GRADE")

    adverse = action.get("adverseConsumption") or {}
    if (
        action.get("qualification") != "PROVEN"
        or action.get("scope") != "POST_ACTION_ADMISSIBLE_FUTURES"
        or adverse.get("kind") != "FINITE"
    ):
        return _out("REQUALIFY", "ACTION_BOUND_UNQUALIFIED")

    margin = _uint(certificate.get("stabilityMargin"))
    consumption = _uint(adverse.get("value"))
    if margin is None or consumption is None:
        return _out("REQUALIFY", "MALFORMED_SCALAR")

    verdict = certificate.get("snapshotVerdict")
    if verdict not in ("SATISFIED", "VIOLATED"):
        return _out("REQUALIFY", "CERTIFICATE_NOT_RELIANCE_GRADE")

    if verdict == "VIOLATED" and margin == 0:
        return _out("REQUALIFY", "INVALID_STABLE_VIOLATION_MARGIN")

    supported = (
        consumption <= margin
        if verdict == "SATISFIED"
        else consumption < margin
    )
    return _out(
        "SUPPORTED" if supported else "REQUALIFY",
        "WITHIN_STABILITY_MARGIN"
        if supported
        else "STABILITY_MARGIN_EXCEEDED",
    )
