export type Applicability = "SUPPORTED" | "REQUALIFY" | "NOT_APPLICABLE";

export type Verdict = "SATISFIED" | "VIOLATED";

export interface VerifiedStabilityCertificate {
  claimIdentity: string;
  semanticProfile: "THRESHOLD_SLACK_V0";
  unit: string;
  snapshotVerdict: Verdict;
  boundaryStatus: "PROVEN" | "UNPROVEN" | "STALE" | "CONFLICTED" | "OUT_OF_MODEL";
  stability: "STABLE" | "FLIPPABLE" | "UNDECIDABLE";
  stabilityMargin: string;
  boundaryIdentity: string;
  trustProfileIdentity: string;
}

export interface QualifiedActionBound {
  claimIdentity: string;
  semanticProfile: "THRESHOLD_SLACK_V0";
  unit: string;
  qualification: "PROVEN" | "UNKNOWN";
  scope: "POST_ACTION_ADMISSIBLE_FUTURES" | "UNKNOWN";
  adverseConsumption:
    | { kind: "FINITE"; value: string }
    | { kind: "UNKNOWN" };
  boundaryIdentity: string;
  trustProfileIdentity: string;
}

export interface RelyingContext {
  claimIdentity: string;
  semanticProfile: "THRESHOLD_SLACK_V0";
  unit: string;
  boundaryIdentity: string;
  trustProfileIdentity: string;
}

export type Reason =
  | "WITHIN_STABILITY_MARGIN"
  | "STABILITY_MARGIN_EXCEEDED"
  | "SEMANTIC_IDENTITY_MISMATCH"
  | "CERTIFICATE_NOT_RELIANCE_GRADE"
  | "ACTION_BOUND_UNQUALIFIED"
  | "MALFORMED_SCALAR"
  | "INVALID_STABLE_VIOLATION_MARGIN";

export interface RelyResult {
  applicability: Applicability;
  reason: Reason;
  authorizationInferred: false;
  reservationInferred: false;
}

const CANONICAL_UINT = /^(0|[1-9][0-9]*)$/;

function scalar(value: string): bigint | null {
  return CANONICAL_UINT.test(value) ? BigInt(value) : null;
}

function sameIdentity(
  c: VerifiedStabilityCertificate,
  a: QualifiedActionBound,
  r: RelyingContext,
): boolean {
  return (
    c.claimIdentity === a.claimIdentity &&
    c.claimIdentity === r.claimIdentity &&
    c.semanticProfile === a.semanticProfile &&
    c.semanticProfile === r.semanticProfile &&
    c.unit === a.unit &&
    c.unit === r.unit &&
    c.boundaryIdentity === a.boundaryIdentity &&
    c.boundaryIdentity === r.boundaryIdentity &&
    c.trustProfileIdentity === a.trustProfileIdentity &&
    c.trustProfileIdentity === r.trustProfileIdentity
  );
}

function out(applicability: Applicability, reason: Reason): RelyResult {
  return {
    applicability,
    reason,
    authorizationInferred: false,
    reservationInferred: false,
  };
}

/**
 * Semantic applicability only.
 *
 * Precondition: certificate and action-bound authenticity / issuer trust were
 * already verified by an upstream mechanism.
 */
export function rely(
  certificate: VerifiedStabilityCertificate,
  action: QualifiedActionBound,
  context: RelyingContext,
): RelyResult {
  if (!sameIdentity(certificate, action, context)) {
    return out("NOT_APPLICABLE", "SEMANTIC_IDENTITY_MISMATCH");
  }

  if (
    certificate.boundaryStatus !== "PROVEN" ||
    certificate.stability !== "STABLE"
  ) {
    return out("REQUALIFY", "CERTIFICATE_NOT_RELIANCE_GRADE");
  }

  if (
    action.qualification !== "PROVEN" ||
    action.scope !== "POST_ACTION_ADMISSIBLE_FUTURES" ||
    action.adverseConsumption.kind !== "FINITE"
  ) {
    return out("REQUALIFY", "ACTION_BOUND_UNQUALIFIED");
  }

  const margin = scalar(certificate.stabilityMargin);
  const consumption = scalar(action.adverseConsumption.value);

  if (margin === null || consumption === null) {
    return out("REQUALIFY", "MALFORMED_SCALAR");
  }

  if (certificate.snapshotVerdict === "VIOLATED" && margin === 0n) {
    return out("REQUALIFY", "INVALID_STABLE_VIOLATION_MARGIN");
  }

  const supported =
    certificate.snapshotVerdict === "SATISFIED"
      ? consumption <= margin
      : consumption < margin;

  return supported
    ? out("SUPPORTED", "WITHIN_STABILITY_MARGIN")
    : out("REQUALIFY", "STABILITY_MARGIN_EXCEEDED");
}
