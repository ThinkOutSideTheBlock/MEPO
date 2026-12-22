# MEPO repository recovery and provenance

## Maintained release line

The recovered release line is maintained under `ThinkOutSideTheBlock`. The `main` branch contains the connected source history from `v0.3.1` through `v0.24.0`; version tags identify the corresponding release checkpoints.

## Recovery record

- The original `MEPO-0.3.1.bundle` and `MEPO-0.14.0.bundle` share the same 0.3.1 baseline and a continuous 13-commit line through 0.14.0.
- The uploaded 0.24.0 bundle contained a separate 0.15 baseline. A documented continuity bridge connects that baseline to the recovered 0.14.0 checkpoint.
- The 0.15.0 source ZIP matched its baseline Git tree across all 486 tracked files. The 0.21.0 source ZIP matched its Git tree across all 641 tracked files.
- The 0.16.0–0.24.0 source trees, commit messages, parent sequence after the bridge, and original timestamps were retained while the connected history was assembled.
- The original detached 0.15–0.24 history is represented in `recovery/commit-map.tsv`; the connected line is the canonical publication history.

## Early release snapshots

Versions `0.1`, `0.1-F`, `0.1-G`, and `0.2` were available as ZIP snapshots rather than original Git commit history. They are retained under `recovery/early-release-archives/`. Their original source checksums are recorded separately from the checksums of the cleaned archive copies. Only captured machine-specific environment paths and environment-freeze noise were removed from the public copies; project source files and examples were not rewritten as part of this cleanup.

## Git identity normalization

All reachable commit author and committer fields in the publication line are normalized to the authenticated GitHub account `ThinkOutSideTheBlock` using the ID-based no-reply address `100282270+ThinkOutSideTheBlock@users.noreply.github.com`. The normalization preserves source trees, parent relationships, messages, and original author/committer timestamps; commit IDs therefore differ from some source bundles. The owner should confirm this address in GitHub Settings → Emails before pushing.

The 0.15 continuity bridge is explicitly documented in its commit message. The root recovery record and commit maps retain the source-to-publication mapping. No original Git history is fabricated for the ZIP-only 0.1–0.2 snapshots.

## Development assistance

AI-assisted tools supported parts of implementation, documentation, testing, and repository recovery. `ThinkOutSideTheBlock` is the project owner and maintainer and is responsible for technical decisions, integration, review, and releases.

## Scope and integrity

This recovery is based on the Library release archives, Git Bundles, and the 0.24.0 Bundle supplied for this recovery. The source-code tree at `v0.24.0` is preserved. The repository has not been pushed to GitHub by this recovery process.
