# Claim / Evidence Matrix

This file is a public-claim firewall. Empirical, universal, or novelty-sounding statements should map to a row before publication.

| ID | Public claim | Evidence in this repository | Allowed wording | Do not say |
|---|---|---|---|---|
| C01 | Boundary sufficiency is separate from verdict stability | `SPEC.md`, `commissioning/boundary_audit.py` | "The profile separates..." | "The project invented future-time logic." |
| C02 | The threshold profile compresses a stable verdict to a margin for the relying decision | `oracle/exhaustive.py`, fixtures | "Decision-sufficient for `THRESHOLD_SLACK_V0` under matching identities." | "A margin is universally sufficient." |
| C03 | Margin entitlement also requires boundary/trust identity | `SPEC.md`, identity tests | "The margin alone is not sufficient for entitlement." | "A number alone proves safety." |
| C04 | One real workflow exhibited claim-relevant creation closure before broader Deployment closure | recorded evidence ZIP + offline verifier | "The commissioned trace exhibited a separation." | "All Kubernetes workflows have this gap." |
| C05 | One run measured 20.613487 s between the reliance point and broader closure | recorded evidence `timing.json` | "The harness measured 20.613487 s in this trace." | "The project speeds Kubernetes up by 20.6 s." |
| C06 | The archived evidence derives `M = 1 POD_SLOT` | raw objects + certificate derivation + verifier | "Derived from archived evidence." | "One slot is universally safe." |
| C07 | A qualified standalone Pod action produced `C_a = 1 POD_SLOT` | normalized action + action-bound derivation | "For this qualified standalone Pod CREATE..." | "The project infers arbitrary action effects." |
| C08 | The provider-blind consumer returned `SUPPORTED` before actual commit | relying result + create response | "The consumer returned `SUPPORTED`." | "`SUPPORTED` authorized the action." |
| C09 | `SUPPORTED` infers neither authorization nor reservation | `SPEC.md`, tests | Exact bounded wording | "`SUPPORTED` guarantees commit." |
| C10 | Trust assumptions remain distinct from evidence | boundary ledger, trust profile, verifier | "The positive boundary was trust-scoped." | "Assumed absence was proven." |
| C11 | Final evidence can be verified offline without Kubernetes | `evidence/verify_recorded_evidence.py` | "The verifier reconstructs headline evidence." | "The verifier reproduces the live run." |
| C12 | The project is an existence/architecture result, not a production-prevalence result | total release scope | "Commissioning result" / "existence result" | "Production prevalence established." |

If a proposed public sentence cannot map cleanly to this matrix, weaken the sentence or add evidence before publishing it.
