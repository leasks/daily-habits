# Day 16.1 acceptance register

[0.16.1 operator guide](../DAY_SIXTEEN_ONE_HANDOVER.md) · [original Day 16 handover](../DAY_SIXTEEN_HANDOVER.md)

These numbers refer to the 40 patch requests. **Tested** identifies assertions exercised offline. **Partial** marks narrower coverage or an incomplete journey. **Implemented** identifies a path inspected without a dedicated scenario. **Deferred** means no acceptance claim. The tests in `tests/test_patch161.py`, `tests/test_chief161.py` and `tests/test_pilot161.py` supplement the existing suite. Provider fixtures control decisions. Inspecting the actual HTTP request, database state and subsequent delivery or context tests the application boundary. It cannot measure the provider's judgement.

| Cases | Status | Evidence and gaps |
| --- | --- | --- |
| 1–6 | Tested | `test_permission` captures tools requests before approval, after explicit grant and after unlink with both legacy flag values. The independent general fact stays shareable. This does not prohibit using a separately shared fact in general chat. |
| 7–8 | Tested | `test_revocation_race` interposes after budget reservation and while HTTP is outstanding. The first sends nothing. The second keeps the activity and drops the link. |
| 9–12 | Tested | `test_obstacle`, `test_performance`, Day 16 `test_links` and Day 15.1 `test_effort` check conflicting evidence, historical friction audit, zero preparation credit, completed effort plus frustration and an empty match. Historical subjective links without a recoverable cause remain ambiguous. |
| 13 | Tested | Day 16 `test_history` and objective correction tests cover calendar changes, London DST and invalidation. |
| 14–18 | Tested | `test_granular_profile`, `test_adviser_ai.test_perspective`, Day 16 `test_adviser`, `test_profile_sharing`, `test_fresh_process_profile` and expiry tests. Includes local storage, individual grants, Board exclusion then explicit widening, replacement, mixed units and re-reading after revocation. No live advice quality test. |
| 19–21 | Tested | `test_one_use_isolated`, `test_transport`, Day 16 `test_leave`, `test_edit_during_selection`, `test_approval_cannot_execute_idea` and `test_cancel_override`. Both ingestion flags, mocked voice transcription, duplicates and in-flight policy changes. The pilot tests also verify pause across /new and cancellation of a pending Board widening after /private. No live webhook, polling or provider race rehearsal. |
| 22–26 | Tested | `test_missing_project`, `test_dispatch.test_partial`, `test_dispatch.test_ambiguous_project`, Day 16 `test_idea`. Fresh database connection, revised title, expiry, supersession, stale destination, cancellation and unrelated log. `test_draft_direct_reply` selects the Incubator after changing topics. A reconnect simulates draft restart. |
| 27–30 | Tested | `test_assessment_packet` captures project 140/180, run frequency, consecutive strength, family flag and incomplete coverage. It verifies the 40-minute remainder independently of proposed effort. Other outcome types are implemented with less coverage. |
| 31–32 | Tested | Day 16 `test_assessment_matrix` and `test_checkin` cover protection, leave modes, silence, suppression, slot restart, dismissal and delivery recheck. |
| 33 | Partial | `test_no_duplicate_after_reminder` queues an actual reminder and verifies exclusion after the timestamp clears. The shared cap, cooldown and evidence identity apply. Semantic duplicates from dissimilar sources still need evaluation. |
| 34 | Tested | `test_assessment_packet` exercises review with persisted state and checks no automatic plan write. `test_delivery_and_followup` delivers an alert and processes Yes or Review now through the mocked worker for friction and idea sharing. No live transport. |
| 35–36 | Tested in parts | `test_checkin` exercises invalid output, timeout and spending cap. `test_optional_failure` injects an assessment timeout and verifies successful tick and mail sync. Day 15.2 scheduler and objective capture fault tests cover isolated degradation. No paid timer test. |
| 37–39 | Tested | `test_feedback_causes`, Day 16 `test_feedback_recurrence` and `test_rating` assert separate synthetic causes, duplicate suppression, approval and exclusion of private input. Free-form engineering export is deferred. |
| 40 | Partial | Negative assertions cover commitments, ideas, plan acceptance and engineering jobs. The mandatory suite runs offline. Exhaustive proof against every external system is outside this evidence. |

### Additional Chief of Staff refinement

* **Tested offline** — `test_unanticipated_advice` approves individual wording using delivered Telegram controls, captures the strict HTTP input and verifies three original model messages arrive unchanged without a tool. It covers walking preparation, competing time investments and automation effort. An unapproved memory stays out. `test_protected_family_time_is_a_veto` checks zero HTTP calls.
* **Tested offline** — `test_daily_title_needs_two_permissions` checks regrant after unlink. `test_scheduled_access_revocation` and `test_revoked_between_reservation_and_transmission` change permissions before assessment, before HTTP, during inference and in the delivery queue. `test_grounding_and_advice_are_distinct` checks typed values, novel proposed quantities and unavailable actions. `test_invalid_optional_advice_preserves_evening_briefing` checks failure isolation and expiry.
* **Implemented, partially tested** — additional adviser observations, bounded history and local consultation links. Relevant cross-domain insight, prose accuracy and useful silence under a real model remain **deferred** to separately authorised evaluation. The four additional `chief` corpus fixtures contain synthetic data only.

Run `make test-storage`, then `scripts/disposable.sh tests/test_chief161.py tests/test_pilot161.py tests/test_patch161.py tests/test_day16.py tests/test_patch151.py tests/test_adviser_ai.py`. Run `make test-profile` and the remote pinned rehearsal sequentially. Verify cleanup after each. See [pilot measurements](CONVERSATIONAL_EVALUATION.md).

## Original Day 16 register, historical scope

Use this index with the [handover](../DAY_SIXTEEN_HANDOVER.md). Numbers refer to the requested acceptance journeys. A reference identifies relevant evidence. It does not mean every variant passed end to end. All database work used synthetic disposable PostgreSQL. HTTP responses were mocked. No model quality result follows from a deterministic fixture.

| Requested cases | Offline evidence and limitations |
| --- | --- |
| 1–7 | test_day16.test_leave exercises the private Telegram worker, original input, expiry, replay, cancellation, edit and wrong sender. Uses a synthetic leave request and verifies the commitment row. No timed external delivery tested. |
| 8–12 | test_controls, test_forward, test_cancel_override, test_profile_sharing and test_dispatch.test_protected. No exhaustive sensitive-content detection or live transport race testing. |
| 13–15, 21–23 | test_links checks an empty result despite a shared date word, a real obligation, an unknown reference and malformed enrichment. test_objectives.test_assessment_failure_preserves_capture checks isolation. Classification itself can still make a bad recommendation. |
| 16–20, 24 | test_approved_family, test_patch151.test_effort, test_objectives.test_strength and test_rejected_link. The daily subjective outcome requires explicit title approval. No autonomous family or exercise credit from the title. |
| 25–32 | test_adviser and test_fresh_process_profile use an invented mixed-unit equipment list, read approved context in the direct adviser packet and reopen from another Python process. Production text and exact quantities are excluded from Git. No live workout or full service reboot tested. |
| 33–37 | test_profile_sharing, test_revoked_proposal and test_controls plus existing profile and revocation suites. Conflicts have replacement previews and stale-write protection. Free-form contradiction detection remains incomplete. |
| 38–45 | test_idea, test_dispatch.test_ideas, test_dispatch.test_reply, test_patch151.test_unrelated and existing consultation/authority tests. Natural affirmative and negative replies cover one project draft. Unresolved project redirection and general clarification retention remain partial. |
| 46–47 | Existing dispatcher failure, partial-write and test_day133 acknowledgement regressions. No proof for every post-commit crash or Telegram failure. |
| 48–55 | test_checkin and test_assessment_matrix exercise silence, strength counts, interruptions, idea count, deferral, quiet time, leave, protected time, dismissal and shared cap. The model chooses among local options. Calendar gap analysis and semantic grouping of project ideas are outside this implementation. |
| 56–60 | test_checkin covers low cap, invalid output, timeout, restart safety and delivery veto. test_scheduler152 exercises essential scheduler and mail isolation. No live timer or provider. |
| 61–65 | test_rating checks consent and exclusion of personal words from a backlog item. test_patch151.test_association_correction checks the separate owner correction path. Repeated labels use one source reference per category. No autonomous correction or forwarding. |
| 66–68 | test_history checks end-of-year, month, London DST and cancellation. test_objectives.test_strength checks a genuine correction. Undated legacy achievements do not acquire an invented date. |
| 69–70 | test_friction checks one persisted activity, an interruption flag and no invented time or verified savings. Further opportunity evaluation remains manual. |

## Reproduce

Run make test-storage before scripts/disposable.sh tests/test_day16.py tests/test_objectives.py tests/test_patch151.py. Run make test-profile separately for the full gate and check make test-cleanup-preview. Include the pinned MCP test dependency to avoid skipping Mailopoly coverage. Never run live evaluation as a substitute for the offline gate.

For pilot denominators, use [evaluation guidance](CONVERSATIONAL_EVALUATION.md). Inspect a sample of anonymised outcomes locally. Count false negatives as well as false suggestions. Separate attempted, authorised, committed and delivered actions. Record the owner judgement and missing coverage instead of counting silence as success for every metric.
