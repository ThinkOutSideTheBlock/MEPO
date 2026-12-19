# ADR-0001: One Repository, Versioned Research Kernel

- **Status:** Accepted
- **Date:** 2026-12-19

## Context

MEPO has evolved across 0.1-G, 0.2.0, and 0.3.1. Separate downloadable directories make it difficult to preserve a single authoritative history, compare model versions, reproduce experiments, and distinguish code changes from model changes.

## Decision

Maintain one Git repository named `MEPO`. Treat 0.3.1 as the initial baseline imported into this repository. Develop subsequent work in feature branches and tag validated releases. Store experiment inputs/outputs and audit evidence under the repository's standard directory conventions, subject to privacy and size rules.

## Consequences

- One authoritative governance document and one canonical project mission.
- Historical model specifications and outputs remain versioned.
- Each release is reproducible from a commit/tag.
- Large/private real data are not committed; only schemas, templates, hashes, and approved de-identified samples are.
- A research model is not promoted to a business recommendation without empirical calibration and decision-readiness review.
