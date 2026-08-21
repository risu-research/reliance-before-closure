# Reproducibility

The repository separates three levels of verification.

## Level 1 — Offline recorded-evidence verification

Goal: verify the headline commissioning evidence without running Kubernetes.

Requirements:

- Python 3
- `evidence/commissioning-evidence-20260820.zip`

Run:

```bash
python3 evidence/verify_recorded_evidence.py evidence/commissioning-evidence-20260820.zip
```

This rechecks:

- the evidence archive's internal SHA-256 manifest;
- boundary inventory/ledger accounting;
- accepted trust assumptions;
- raw reliance-point Deployment, Pod, ReplicaSet, and ResourceQuota objects;
- the derived stability margin;
- normalized action and action bound;
- the relying result;
- raw broader-closure Deployment;
- final quota state;
- quota-failure absence; and
- lead arithmetic.

It does not reproduce the live Kubernetes control-plane experiment.

The archived evidence is byte-for-byte preserved from the original run. Opaque run-local identifiers inside the archive are historical provenance rather than public project nomenclature.

## Level 2 — Core semantic conformance

```bash
python3 test/rely_test.py
python3 oracle/fixture_conformance.py
python3 oracle/exhaustive.py
```

Optional independent TypeScript check:

```bash
node --test test/rely.test.mjs
```

If TypeScript is installed:

```bash
tsc -p tsconfig.json
node --test test/rely.test.mjs
```

## Level 3 — Fresh live commissioning

Requirements:

- a local kind Kubernetes cluster;
- `kubectl`;
- Python 3.

Run:

```bash
bash commissioning/run.sh
```

The harness refuses a non-kind current context. A fresh run uses public project-local resource names and executes:

```text
boundary accounting
-> stability-margin derivation
-> server-side action normalization
-> action-bound derivation
-> provider-blind rely()
-> actual commit
-> broader closure
```

## Independent reproduction protocol

For an independent reproduction, record:

```text
repository release or commit:
environment:
offline verifier: PASS / REVIEW / FAIL
live reproduction: PASS / REVIEW / FAIL
generated evidence SHA-256:
semantic modifications required: none / describe
```

A clean independent reproduction is more valuable than adding another provider merely to increase feature count.
