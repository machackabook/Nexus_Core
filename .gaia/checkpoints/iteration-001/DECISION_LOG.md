# DECISION_LOG — Nexus Governed Iteration 001

- **Classification:** USER_DIRECTIVE / VERIFIED / PROPOSED
- **Revision:** 1
- **Recorded:** 2026-12-03T16:30:00-06:00

| Decision | Classification | Rationale |
|---|---|---|
| GitHub is the only execution and persistence target | USER_DIRECTIVE | Explicit instruction: “No more local. Only github RUN”. |
| machackabook/Nexus_Core is the execution repository | USER_DIRECTIVE | User confirmed the recommended target with “All clear”. |
| NEXUS-SENTINEL-LEDGER remains the provenance destination | PROPOSED | Preserve separation between executable code and provenance records. |
| Work occurs on an isolated branch | PROPOSED | Protect main while CI verifies changes. |
| Unknown admittance evidence maps to YELLOW | PROPOSED | Unknown must not be treated as successful evidence. |
| Hamiltonian integrator is KDK for separable H=T(p)+V(q) | PROPOSED | Explicit, testable symplectic baseline. |
| Receipt chain is an in-memory primitive | PROPOSED | Durable storage remains a host responsibility. |
| No automatic merge or deployment | PROPOSED | Promotion remains gated on CI and explicit approval. |

No existing implementation is overwritten; this iteration is additive.
