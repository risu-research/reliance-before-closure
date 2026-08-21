# Reliance Before Closure Minimal Reference — THRESHOLD_SLACK_V0

## Scope

This document defines the minimal provider-blind relying reference shipped with the public repository.

It answers exactly one question:

> Is this already-verified stable threshold result semantically applicable to this already-qualified proposed action under the relying party's accepted boundary and trust profile?

It does not establish authenticity of either object.

## Inputs

### VerifiedStabilityCertificate

Required semantic fields:

- `claimIdentity`
- `semanticProfile = THRESHOLD_SLACK_V0`
- `unit`
- `snapshotVerdict = SATISFIED | VIOLATED`
- `boundaryStatus`
- `stability`
- `stabilityMargin` as a canonical nonnegative integer string
- `boundaryIdentity`
- `trustProfileIdentity`

The word **Verified** is a caller-side precondition. This function performs no signature or issuer verification.

### QualifiedActionBound

Required fields:

- matching `claimIdentity`
- matching `semanticProfile`
- matching `unit`
- `qualification = PROVEN`
- `scope = POST_ACTION_ADMISSIBLE_FUTURES`
- finite canonical nonnegative integer `adverseConsumption`
- matching `boundaryIdentity`
- matching `trustProfileIdentity`

`adverseConsumption` must cover the direct action effect plus qualified action-induced future claim-worsening expansion.

### RelyingContext

The relying party independently states the semantic object it is willing to consume:

- `claimIdentity`
- `semanticProfile`
- `unit`
- `boundaryIdentity`
- `trustProfileIdentity`

This prevents two mutually matching artifacts from silently selecting a trust profile the relying party did not accept.

## Identity rule

Certificate, action bound, and relying context must match exactly on claim, semantic profile, unit, boundary identity, and trust-profile identity.

The public minimal reference deliberately does not infer compatibility or strengthening between different identities. Exact identity is conservative and reviewable.

## Applicability rule

First require:

- `boundaryStatus = PROVEN`
- `stability = STABLE`
- action `qualification = PROVEN`
- action scope = `POST_ACTION_ADMISSIBLE_FUTURES`

Then:

### SATISFIED

`SUPPORTED iff C_a <= M`

### VIOLATED

`SUPPORTED iff C_a < M`

The `VIOLATED` comparison is strict because consuming the whole violation margin reaches the non-strict threshold equality and flips `q <= B` to `SATISFIED`.

## Outputs

Exactly one applicability:

- `SUPPORTED`
- `REQUALIFY`
- `NOT_APPLICABLE`

with a narrow reason code.

Every output also explicitly states:

- `authorizationInferred = false`
- `reservationInferred = false`

`SUPPORTED` is not a commit guarantee.

## Scalar representation

The minimal profile uses canonical nonnegative integer strings. Real domains should normalize to an atomic unit such as cents, Pod slots, bytes, or another integer quota unit.

Arbitrary decimal arithmetic is intentionally not added before a real profile requires it.

## Language neutrality

The semantic contract is language-neutral.

The repository ships:

- canonical zero-dependency Python reference: `src/rely.py`;
- independent TypeScript implementation: `src/rely.ts`.

The Python implementation is used for live commissioning because Python is already required by the evidence harness and introduces no third-party runtime dependency.

A conforming implementation in any language must reproduce the same outputs for the canonical fixtures and exhaustive integer rules.
