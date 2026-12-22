# MEPO repository recovery and provenance

## Canonical source

The connected release line runs from the recovered `v0.3.1` baseline through `v0.24.0`. The release tags identify the corresponding source-tree checkpoints. The `main` branch is the recovered current line; the `v0.24.0` tag points to the exact 0.24.0 source tree from the uploaded bundle.

## What was recovered

- The original `MEPO-0.3.1.bundle` and `MEPO-0.14.0.bundle` share the same 0.3.1 baseline and a continuous 13-commit line through 0.14.0. Their original commit IDs are retained.
- The uploaded `MEPO-0.24.0.bundle` contained 10 commits from the restored 0.15 baseline through 0.24.0, but its 0.15 baseline commit was a separate root, not parented to 0.14.0.
- A single **reconstructed continuity bridge** was made for 0.15.0. Its source tree and original author/committer identities and timestamps are preserved; its parent now points to recovered 0.14.0. Its message explicitly records that the parent link is reconstructed.
- The 0.16.0–0.24.0 commits were re-created with the same source trees, messages, author identities, committer identities, and timestamps as the original commits. Their commit IDs necessarily changed because their parent chain now follows the reconstructed 0.15.0 bridge.
- The exact original detached 0.15–0.24 history remains available through tag `archive/original-0.24.0` (the original head is `660fd0dc4db373c6fe67422e380988c916f7d027`).
- The 0.15.0 source ZIP matched the original 0.15 baseline Git tree byte-for-byte across all 486 tracked files. The 0.21.0 source ZIP matched the original 0.21 Git tree byte-for-byte across all 641 tracked files.

## Earliest snapshots

Versions `0.1`, `0.1-F`, `0.1-G`, and `0.2` were available as ZIP release snapshots, not as original Git commit history. Those four original ZIPs are preserved byte-for-byte under `recovery/early-release-archives/`, with SHA-256 checksums. No synthetic Git commits were invented for these snapshots.

The Library item named `MEPO-0.18.0.zip` was not a valid ZIP archive and was not used. The 0.18.0 source checkpoint is available in the connected Git line as tag `v0.18.0`.

## Source metadata and chronology

The source bundles originally carried different author/committer identities: the older line recorded `MEPO Research`, and the detached 0.15–0.24 line recorded `OpenAI`. Those identities were observed in the source Git objects before this export was normalized. The code snapshots, commit messages, parent sequence from the recovered 0.3.1 baseline onward, and original commit timestamps were retained; commit IDs necessarily changed during recovery and identity normalization.

## GitHub identity normalization (owner export)

For this owner-maintained export, all reachable commit **author** and **committer** fields were normalized to the authenticated GitHub login `ThinkOutSideTheBlock` with the ID-based no-reply address `100282270+ThinkOutSideTheBlock@users.noreply.github.com`. The login and numeric account ID were returned by the connected GitHub account. The no-reply address follows GitHub's documented ID-based format; the owner must confirm that this exact address appears under GitHub Settings → Emails before pushing.

This is an explicit post-recovery metadata rewrite. It preserves commit trees, parent relationships, messages and original author/committer dates; commit IDs necessarily change. It does **not** prove that the account holder personally typed every line or that the code was developed without AI assistance. The original uploaded 0.24 bundle remains a separate source artifact outside this normalized export. The former detached archive ref is intentionally excluded so that the pushed release line has one consistent account identity.

The old-to-new commit mapping is stored in `recovery/identity-rewrite-map.tsv`.

## Integrity and scope

This recovery is based on the Library release archives and Git Bundles plus the 0.24.0 Bundle uploaded in this conversation. It reconstructs a connected history from 0.3.1 onward and preserves pre-0.3.1 releases as exact ZIP artifacts. It does not claim that original Git metadata exists for the ZIP-only releases.

The original-to-reconstructed commit ID mapping for the 0.15.0–0.24.0 line is recorded in `recovery/commit-map.tsv`.
