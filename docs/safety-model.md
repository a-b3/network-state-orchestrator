# Safety Model

This project uses preview-then-commit thinking:

1. Load intended state.
2. Collect observed state.
3. Detect drift.
4. Produce a preview plan.
5. Require explicit confirmation for mutation.
6. Commit through a narrow adapter.
7. Re-collect and verify observed state.

## Mutation Boundary

Any code that writes to NetBox, Docker, Containerlab, files outside local reports, or network devices must use an explicit confirmation gate.

REVIEW-NOTE: Keep source-of-truth writes and device writes in separate adapters so a NetBox update cannot accidentally become a device config push.

REVIEW-HIGH: Commit adapters must log target, action, and payload summary before execution and must avoid logging secrets.

REVIEW-CRITICAL: Real SSH, NAPALM, Ansible, or API write paths must fail closed when confirmation is absent, credentials are missing, or verification cannot run.
