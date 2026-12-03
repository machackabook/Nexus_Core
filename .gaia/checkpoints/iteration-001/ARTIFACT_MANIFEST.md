# ARTIFACT_MANIFEST — Nexus Governed Iteration 001

- **Classification:** PROPOSED
- **Revision:** 1
- **Recorded:** 2026-12-03T16:30:00-06:00
- **Checksum status:** PENDING REMOTE CI. Hashes must be computed from exact committed bytes by GitHub Actions.

| Artifact | Purpose | Verification |
|---|---|---|
| gaia/nexus/governance/__init__.py | Public exports | Compile and import tests |
| gaia/nexus/governance/admittance.py | A/C/V/B/P gate | Unit tests |
| gaia/nexus/governance/dualtrace.py | Four-lane pair-local traversal | Unit tests |
| gaia/nexus/governance/hamiltonian.py | KDK phase-space integrator | Unit tests |
| gaia/nexus/governance/inverse.py | Generic inverse verification | Unit tests |
| gaia/nexus/governance/residue.py | Factorization, totient, modular stride | Exact arithmetic tests |
| gaia/nexus/governance/receipts.py | Canonical SHA-256 receipt chain | Tamper-detection tests |
| tests/test_governed_iteration.py | Deterministic test suite | GitHub Actions |
| .github/workflows/governed-iteration.yml | Remote verification workflow | GitHub Actions run |
| .gaia/checkpoints/iteration-001/*.md | Five checkpoint documents | Review and approval gate |

## Runtime boundary
The receipt chain is in-memory. It does not claim durable append-only persistence by itself. Git history and the uploaded Actions evidence artifact are the remote records for this iteration.
