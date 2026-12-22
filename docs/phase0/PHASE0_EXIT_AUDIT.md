# Phase 0 — repository audit and exit disposition

**Audit date:** 2026-12-18  
**Audited baseline:** `main` at `89fbffc2c5fd855f9d9864cc35938266b5b8ee5a`

## Exit decision

**Repository inventory/gap-identification: INVENTORY COMPLETE; FORMAL PHASE 0 EXIT PENDING the validator-backed requirement crosswalk, review resolution and exact-head required checks.**  
**Product/release readiness: NOT READY.** No feature is promoted to END-TO-END-VERIFIED or PILOT-APPROVED by this audit.

Phase 0 is repository audit and dependency-ordered planning, not implementation of every product feature. Exit requires inventory, evidence mapping, explicit gap/contradiction disposition, and assignment of remaining work to Phases 1–6. This document does not replace `AGENTS.md`, `docs/PRODUCT_REQUIREMENTS.md`, `docs/requirements/TRACEABILITY_MATRIX.md`, architecture/ADRs, `docs/testing/QUALITY_GATES.md`, or live acceptance issue #27.

## 1. Repository baseline

At audit time: 108 branches (including main), 102 PR records (91 merged, 11 closed-unmerged, 0 open), and 205 tracked files on the audited main baseline. All dispositions below are relative to `89fbffc2c5fd855f9d9864cc35938266b5b8ee5a`.

### Merged / already integrated
Merged PRs are already in main and must not be re-merged merely because their source branches remain. Relevant history includes foundation/runtime #1–#4; capture/audio/evidence #12–#27; mail/OAuth/security changes; authenticated Vexa #62; roster/report work #66–#93; acceptance preflight #96/#100; transcript artifact import #103; dashboard integration #106/#107/#109. PR #109 is merged; main is merge commit `89fbffc2c5fd855f9d9864cc35938266b5b8ee5a`. Older statements that #109 remains draft/unmerged are stale.

### Closed without merge — disposition

| PR | Branch / subject | Disposition |
|---|---|---|
| #28 | `feat/hostinger-mail-readonly-speaker-attribution` | Superseded by merged replacement #29. |
| #72 | `feat/local-report-library-dashboard` | Superseded by merged #74. |
| #83 | `feat/private-report-downloads-v2` | Superseded by merged #84. |
| #85 | `feat/safe-dashboard-report-downloads-reconciled` | Superseded by merged same-origin hardening #88. |
| #87 | `feature/report-download-same-origin` | Superseded by merged #88. |
| #89 | `feature/report-download-same-origin-reconciled` | Superseded by merged #88. |
| #92 | `feature/scheduled-private-report-output` | Superseded by merged rebased #99. |
| #94 | `feat/founder-acceptance-preflight` | Superseded by current-mainline replacement #100. |
| #95 | `feat/founder-acceptance-preflight-v2` | Superseded by current-mainline replacement #100. |
| #98 | `fix/founder-acceptance-preflight-reconcile-main` | Superseded by merged rebased #100. |
| #104 | `feat/quantum-ai-full-operations-voice` | Stacked on #103, closed unmerged; branch now behind main with no unique diff. Its dashboard refresh work was carried into #106/#107/#109. Dashboard browser voice is navigation/acknowledgement, not participant-facing meeting conversation. |

### Branches without a PR record at audit time

| Branch | Compare to main | Disposition |
|---|---|---|
| `feat/live-meet-roster-capture-context` | Diverged, 25 ahead / 348 behind; capture/roster/report changes. | Preserve; historical overlap with merged roster work. Inspect unique commit delta before cherry-pick. |
| `feat/meeting-participant-intelligence` | Diverged, 2 ahead / 369 behind; adds meeting_interaction module/tests. | Unique candidate; Phase 4 policy/authorization review before adoption. |
| `feat/private-report-downloads` | Behind, 0 ahead / 350 behind. | No unique diff; already integrated/superseded. |
| `feat/vexa-local-preflight` | Behind, 0 ahead / 448 behind. | No unique diff; already integrated/superseded. |
| `feature/connected-google-calendar-identity` | Behind, 0 ahead / 415 behind. | No unique diff; already integrated/superseded. |
| `fix/founder-acceptance-fixture-privacy` | Diverged, 23 ahead / 285 behind; CLI/tests/docs. | Preserve; exact unique delta needs current-main rebase, tests and privacy review. |
| `fix/scheduled-report-directory-permissions` | Diverged, 5 ahead / 336 behind; scheduler/report/tests. | Compare with merged #99; retain only if a unique missing fix is proven. |

The active branch `testing/quantum-ai-employee` had three documentation commits ahead and one behind at audit time. Its canonical Phase 0–6 roadmap/status/decision-log updates were copied into this PR so they can land together with the audit record; they were not present in the audited main SHA.

**Branch rule:** do not bulk merge, delete, reset or force-push stale branches. Move only proven unique changes through reviewed current-main-based PRs with exact-head CI/security checks.

## 2. Requirements and evidence inventory

The PRD and traceability matrix were inspected. Matrix coverage includes FR-01–FR-27 and FR-30–FR-72; FR-28 and FR-29 are reserved gaps, not inferred requirements. NFRs in the source PRD have no stable IDs. The matrix includes a positive/negative test crosswalk and distinguishes CI/unit evidence from live acceptance.

### Identifier/traceability issues
- FR-42–FR-48 are reused across ADR-0023 mail/calendar and ADR-0025 authenticated Vexa browser contexts. Keep section-qualified references; do not silently renumber. A controlled PRD normalization decision is required before bare IDs are used as unique keys.
- FR-28/29 are reserved gaps; FR-30 is also treated as reserved in the current matrix disposition. Confirm authoritative PRD numbering before assigning it.
- The source PRD still expresses NFRs without stable identifiers; the traceability matrix assigns controlled working IDs (NFR-REL-01, NFR-PRIV-01, NFR-SEC-01–12, NFR-OBS-01, NFR-MAINT-01, NFR-COST-01, NFR-ACC-01). These IDs must be promoted into the PRD through a controlled requirements change before they are treated as canonical.
- FR-11 conflict: older crosswalk says evidence classification is not implemented; newer 2026-12-18 entry records conservative participant_assertion classification/evidence references. Reconcile: raw assertion classification is implemented/unit-tested; objective truth and decision/commitment promotion remain restricted and founder-reviewed.
- FR-19 now has a source-driven founder review workflow in the existing Reports tab: private JSON sources, native-proof-protected detail/correction/export routes, evidence-reference-bound founder notes, immutable owner-only corrected artifacts, and reviewed-only DOCX/PDF export. This is implemented and deterministically tested; production Mac signing and founder usability acceptance remain separate.
- FR-20 negative API-surface tests are not network-egress proof.
- FR-36 deterministic capture-only/no-inference checks are not call-graph/egress or Mac acceptance.
- FR-51 installer tests do not prove real macOS launchctl/login/sleep-wake behavior.
- The matrix now includes an exact PRD source-line map and a deterministic crosswalk validator. The validator must prove that every non-reserved PRD FR has a mapped crosswalk row, each referenced test function exists in the current Python test tree, and the FR-42–FR-48 duplicate contexts are both represented. Any test gap remains explicitly owned; live provider/Mac acceptance remains out of scope for Phase 0.

### Evidence vocabulary
DESIGNED → IMPLEMENTED → UNIT-TESTED → INTEGRATION-TESTED → END-TO-END-VERIFIED → PILOT-APPROVED. A green CI run cannot prove live Google OAuth, Hostinger access, same-profile browser restore, actual Meet admission, consent, transcript, remote leave, physical audio, deletion/retention, egress or cost acceptance.

## 3. Security and CI findings

Latest observed push workflows on audited main SHA `89fbffc2c5fd855f9d9864cc35938266b5b8ee5a` succeeded: Foundation #50320849985, Vexa #50320849999, CodeQL Advanced #50320849859.

Issue #110 records a prior CodeQL high alert and SARIF processing error. Latest successful CodeQL workflow does not alone prove the exact alert was identified/remediated. Keep #110 open until exact alert/rule/file/dataflow and current alert inventory are verified; do not suppress or weaken CodeQL. Issue #108 remains open pending its acceptance criteria and founder-Mac checks. Issue #27 remains the founder-side live acceptance tracker.

`AGENTS.md` remains binding: ₹0 incremental spend, no unauthorized model/provider, no outbound email or Calendar mutations, exact-event founder delegation, consent, single-checkout workflow, preserve local data, and no merge/deploy without reviewed gates.

## 4. Dependency-ordered carry-forward backlog

| Phase | Remaining work | Tracking/evidence |
|---|---|---|
| Phase 1 — architecture/security | Resolve FR ID collisions; reconcile FR-11/19/20/36/51; inspect CodeQL #110; complete trust-boundary/dataflow/threat-model and connector secret-isolation review. | PRD, traceability, ADRs, #110, #108, AGENTS.md. |
| Phase 2 — core integrations | Founder-Mac Hostinger IMAPS and Google OAuth/Calendar read-only acceptance; keyring lifecycle, identity/account validation and sync failure behavior. | #108 and #27; sanitized evidence only. |
| Phase 3 — meeting runtime | Authenticated Vexa profile/identity, exact-event delegation, manual host admission, disclosure/consent, STT network, actual join/reconnect/leave. | #27 and #58–#61; live Mac/Meet evidence. |
| Phase 4 — intelligence/conversation | Participant-facing reasoning/speech remains blocked until official zero-cost Go-plan authorization is proven; review interaction branch under authority policy. | ADR-0002 and Phase 4 gates; no model substitution/unofficial endpoints. |
| Phase 5 — reports/governance | Founder review/dashboard correction UX; data separation/redaction, retention/deletion, provenance and private-report acceptance. | FR-11/19/18/22/23; #27. |
| Phase 6 — full acceptance | Exact-head CI, adversarial/regression checks, Mac and real consented internal Meet acceptance, resource/egress/privacy/retention evidence and founder pilot approval. | Quality gates and #27. |

## 5. Phase 0 exit checklist

- [x] Repository baseline and tracked-file inventory recorded.
- [x] Branch/PR population inventoried; merged, superseded, stale and divergent branches classified.
- [x] PRD, traceability, roadmap/status, ADR, security and quality-gate sources identified.
- [x] Requirement-ID collisions/reserved gaps and contradictory traceability entries identified.
- [x] First-pass positive/negative test crosswalk and known gaps recorded.
- [ ] Exact PRD source-line map and AST-backed test-reference validator pass on the final PR head.
- [x] CI evidence recorded against exact main SHA; historical CodeQL alert not misrepresented as resolved.
- [x] Known unique unmerged workstreams assigned safe dispositions; no blind merge/deletion.
- [x] Remaining work assigned to dependency-ordered Phases 1–6 and existing tracking issues.
- [x] Product/live acceptance explicitly separated from Phase 0 audit exit.

## 6. Sign-off boundary and next sequence

**Phase 0 audit exit remains BLOCKED until the source-line map and AST-backed crosswalk validator pass, the P2 review thread is resolved on the corrected content, and exact-head required checks pass.** Only then may Phase 1 start.

This does not mean all branches are merged, all features are implemented, #110 is closed, live integrations work, or the product is client-ready. Unreviewed unique branch changes are intentionally preserved rather than force-merged.

1. Complete the matrix source-line map and run `scripts/check_requirement_traceability.py` in Foundation CI.
2. Fix every stale/missing function reference and mark genuine implementation/test gaps explicitly; do not inflate status.
3. Resolve the P2 review finding with evidence, then rerun exact-head Foundation and CodeQL checks.
4. Merge this PR only after all Phase 0 gates pass; carry the remaining Phase 1 security work into a separate current-main-based PR.
5. Re-fetch main and compare retained branches; preserve unique work. Sync the existing Mac checkout only after inspecting dirty/untracked state, using fast-forward-only semantics.



## Superseding Phase 0 exit record — 2026-12-19

This section supersedes the pending-exit statements above. Those statements describe the pre-merge review snapshot, not the final merged evidence.

- PR #111 is MERGED into main as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`.
- Exact PR #111 head `997265384154839de3312f2f3804a06076ff55c4` passed Foundation #891 and CodeQL Advanced #10. Foundation #891 ran the deterministic core suite and the PRD traceability validator; the validator confirmed 69 normative FR IDs, 70 source identifiers including duplicated contexts, 72 crosswalk rows and 203 cited test names resolved.
- Post-merge Foundation #892 and CodeQL Advanced #11 both passed on the PR #111 merge commit `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`.
- The follow-on Phase 1 PR #112 has since merged as `3fa2e7b318b1c9406d488fbd998b28e1f84855cb`. Post-merge Foundation #934 passed 494 deterministic tests and traceability validation (69 normative FR IDs, 72 crosswalk rows, 217 cited test names); CodeQL Advanced #53 passed for Python, JavaScript/TypeScript and Actions.
- Therefore **Phase 0 repository inventory, requirement crosswalk and deterministic validator exit is COMPLETE**. This is not feature-completion, live-integration acceptance or product-release approval.
- Issue #110 remains OPEN. The CodeQL workflow passing is not evidence that the historical alert inventory is empty or that the original alert has been classified.
- Phase 1 remains IN PROGRESS. Its remaining gates are listed in the current Phase 1 review and roadmap.

The original audit baseline and branch/PR counts above remain historical snapshots from the audit date; do not reinterpret them as current branch counts.
