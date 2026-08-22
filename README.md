# Reliance Before Closure

[![Technical Note DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22038494.svg)](https://doi.org/10.5281/zenodo.22038494)
[![Reliance Inspector DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22037607.svg)](https://doi.org/10.5281/zenodo.22037607)

**A workflow can remain open after a specific machine decision has become evidence-qualified stable.**

Reliance Before Closure is an executable, fail-closed interoperability profile for a narrow systems question:

> When is real operational evidence strong enough to justify machine reliance on a specific verdict before the broader workflow has closed?

The project separates four obligations that are often collapsed:

1. whether the unresolved-future boundary is sufficiently evidenced;
2. whether the claim-specific verdict is stable over that boundary;
3. whether a proposed action stays within the qualified claim-worsening margin;
4. whether the relying party accepts the same semantic, boundary, and trust identities.

The provider-blind `rely()` function returns only `SUPPORTED`, `REQUALIFY`, or `NOT_APPLICABLE`. It does not infer authorization, reservation, execution success, or universal system closure.

## Archival records

**Technical note**

Moon Lee, *Reliance Before Closure: Evidence-Qualified Stability for Machine Decisions Under Unresolved Effects*, RISU Institute, version v1, 2026.  
DOI: https://doi.org/10.5281/zenodo.22038494

**Reliance Inspector**

Moon Lee, *Reliance Inspector: A Local-First Research Instrument for Reliance Before Closure*, version 0.4.0, 2026.  
DOI: https://doi.org/10.5281/zenodo.22037607

The Inspector's exact archived ZIP is mirrored under [`inspector/releases/`](inspector/releases/) for repository completeness. Its Zenodo record remains the citable frozen software record.

A Windows portable convenience distribution may be built from that exact archive using [`distribution/windows/`](distribution/windows/) and the manual GitHub Actions build workflow. The portable binary is a distribution wrapper, not a new semantic release or replacement for the Zenodo record.

## Headline commissioning result

In one explicitly trust-scoped local Kubernetes commissioning run:

- claim-relevant rollout creation closure was observed while broader Deployment completion was still false;
- the evidence-derived stability margin was `1 POD_SLOT`;
- a server-normalized standalone Pod CREATE produced a separately qualified action bound of `1 POD_SLOT`;
- the provider-blind `rely()` function returned `SUPPORTED`;
- the actual Pod CREATE succeeded;
- broader Deployment completion followed later;
- final quota state was `5 / 5`;
- no exceeded-quota event was observed; and
- the harness monotonic clock measured **20.613487 seconds** between the reliance point and broader workflow closure.

This is one scenario-conditioned commissioning measurement, not a production-average latency or speedup claim. The positive boundary was trust-scoped; accepted assumptions remain explicit and are not converted into evidence.

## Verify the archived commissioning evidence

No Kubernetes cluster is required:

```bash
python3 evidence/verify_recorded_evidence.py evidence/commissioning-evidence-20260820.zip
```

Expected first line:

```text
Reliance Before Closure recorded evidence verifier: PASS
```

The archived evidence ZIP is preserved byte-for-byte from the original commissioning run. Some opaque run-local identifiers inside that archive predate the public project nomenclature. They are retained as provenance, not as public names.

## Verify the semantic core

The canonical reference is zero-dependency Python:

```bash
python3 test/rely_test.py
python3 oracle/fixture_conformance.py
python3 oracle/exhaustive.py
```

The repository also retains an independent TypeScript implementation:

```bash
node --test test/rely.test.mjs
```

If `tsc` is available, rebuild it first:

```bash
tsc -p tsconfig.json
node --test test/rely.test.mjs
```

## Frozen semantic core

For the scalar profile `THRESHOLD_SLACK_V0`:

- stable `SATISFIED`: `SUPPORTED iff C_a <= M`
- stable `VIOLATED`: `SUPPORTED iff C_a < M`

where `M` is the evidence-qualified stability margin and `C_a` is a separately qualified claim-worsening action bound.

A margin is sufficient for the arithmetic decision only when its claim, semantic profile, unit, boundary identity, and trust-profile identity also match the relying context.

## Repository map

```text
SPEC.md                         semantic contract and applicability rule
src/rely.py                     canonical zero-dependency Python consumer
src/rely.ts                     independent TypeScript implementation
fixtures/                       canonical semantic fixtures
oracle/                         conformance and exhaustive checks
test/                           reference implementation tests
commissioning/                  live Kubernetes commissioning harness
evidence/                       immutable recorded run + offline verifier
docs/                           reproducibility, archival records, claim discipline, prior-art boundary
inspector/releases/             exact archived Reliance Inspector v0.4.0 ZIP
distribution/windows/           Windows portable distribution wrapper (non-semantic)
technical-note/                 canonical technical-note pointer
```

## Evidence and trust boundary

The arithmetic is not the difficult part. A positive result is only meaningful after the system has justified which adverse paths are included, evidentially excluded, accepted as explicit trust assumptions, or left unknown and therefore fail-closed.

`SUPPORTED` means only that the proposed use is semantically within the certified margin under the matching boundary and trust profile. It is not an authorization decision, a reservation, a transaction, or a guarantee that a concurrent commit will succeed.

## What this project does not claim

Reliance Before Closure does not claim invention of future-time logic, assume/guarantee reasoning, relative information completeness, generic action certificates, safety filtering, reservations, authorization, or transaction processing.

The contribution candidate is narrower: an executable interoperability seam between heterogeneous operational evidence, qualified unresolved futures, a claim-specific stability result, and a separately qualified action-effect bound that another machine can consume before broader workflow closure.

## Reproduction

See [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## License

Repository source and documentation are licensed under the [Apache License 2.0](LICENSE). The separately archived technical note and Inspector are governed by the licenses stated in their respective Zenodo records.
