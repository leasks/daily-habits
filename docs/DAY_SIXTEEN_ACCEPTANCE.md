# Day 16 acceptance register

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
