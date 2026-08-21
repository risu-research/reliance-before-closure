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
    adverseConsumption: {
        kind: "FINITE";
        value: string;
    } | {
        kind: "UNKNOWN";
    };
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
export type Reason = "WITHIN_STABILITY_MARGIN" | "STABILITY_MARGIN_EXCEEDED" | "SEMANTIC_IDENTITY_MISMATCH" | "CERTIFICATE_NOT_RELIANCE_GRADE" | "ACTION_BOUND_UNQUALIFIED" | "MALFORMED_SCALAR" | "INVALID_STABLE_VIOLATION_MARGIN";
export interface RelyResult {
    applicability: Applicability;
    reason: Reason;
    authorizationInferred: false;
    reservationInferred: false;
}
/**
 * Semantic applicability only.
 *
 * Precondition: certificate and action-bound authenticity / issuer trust were
 * already verified by an upstream mechanism.
 */
export declare function rely(certificate: VerifiedStabilityCertificate, action: QualifiedActionBound, context: RelyingContext): RelyResult;
