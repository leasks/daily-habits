# Conversational dispatch pilot

## Day 16.1 catalogue

The scheduled [Chief of Staff](PROACTIVE_ENGINE.md) receives a separate read-only tool catalogue. The response can omit a tool. An action contains a tool and an exact argument drawn from the supplied catalogue. The owner must open the review before any handler runs.

| Tool | Available arguments and effect |
| --- | --- |
| plan | today or tomorrow opens the existing plan view |
| objectives | today, week or all opens local progress |
| friction | 1 or 7 opens the corresponding period in days |
| consult | an enabled listed specialist opens a local consultation |
| portfolio | active opens the local project register when project attention is enabled |
| idea_permissions | a cited eligible idea or the supplied ideas group previews sharing for one item |

The model proposes a review. No generic command string or arbitrary parameter can execute. A delivered suggestion with no action has feedback controls only.

* Single matching input `objectives` with ephemeral R indices, versioned title consent and no legacy G projection. Conflicting duplicate relationship references are discarded. A resumed cached selection cannot bind old relationship indices to a new list.
* `profile_access(adviser, field, choice, value)` previews an additional, exclusive, revoked or local specialist scope. `correct_weight(adviser, field, choice, quote, value)` requires verbatim old and new weights.
* `revise_idea(choice, ordinal, quote)` selects a displayed project or Incubator, edits the title or cancels. A delivered preview still controls persistence.
* `diagnose_feedback(choice, kind)` uses closed cause and category lists. `engineering_feedback()` reads local seven-day patterns. Fingerprints combine the cause, category, selected catalogue tool, bounded execution outcome and stage. Only a confirmed template enters the local backlog. No external execution.

For 0.15.0 read [the new handover](../DAY_FIFTEEN_HANDOVER.md). The Day 14 instructions below apply to schema 20. Schema 21 adds define_objective, complete_objective and objective_review. A definition is a proposal. The model cannot install a rule or execute its own calculation. Before 0.16.1, optional related_goal referred to a screened, approved candidate. The application chooses the eligible source, applies the rule and renders numbers locally. The existing paid commentary switches can apply to eligible project and frustration receipts. A progress decision takes precedence.

Use [Stephen’s handover](../DAY_FOURTEEN_HANDOVER.md) for the exact installation and rollback steps. Schema 20, services and dependencies stay unchanged.

## Activation

In the existing protected environment file, set `COS_DISPATCH_MODE=tools`. The default is `legacy`. The worker reads this at startup. Restart the worker in the maintenance window. Use `/ai` to see the configured dispatcher and effective processing mode. Only AI First uses tool selection. An existing owner preference overrides AI_PROCESSING_MODE. Select `/ai first` only if intended. `/ai local` disables model interpretation. Voice transcription has a separate switch and can still incur cost. Switch the environment setting back to legacy and restart to revert selection without converting records.

Start with local acknowledgements and no new sharing. If the public project name Aurora may be included even when absent from the message, set `COS_PROJECT_LABELS=Aurora`. Separate additional approved names or aliases with commas. A blank list permits only screened names already present in the owner's current message. Choose short, unambiguous labels. This option doesn't approve any idea wording, grant access to a repository or turn an activity label into a registered project.

## Selection and control

The classifier uses the configured classification model or LLM default through ai.request and the Responses JSON schema interface. The provider sees available names grouped by identical parameter shapes, descriptions, a bounded packet and one current message. It returns structured calls and optional wording. The union excludes unregistered operations and extra fields. Dispatch adapters construct the validated data objects used by existing handlers. They never invoke a second intent classifier. Fixed views use the server's own constant. No generated slash command, function path, SQL or script runs.

| Policy | Execution |
|---|---|
| read | Existing private owner view or agenda. Local factual text stays local. Some views update selection, refresh local aggregates or propose a plan. |
| capture | Evidence-checked log or timer. Durations must match whole source spans. An elapsed running timer uses a backdated start and no second activity. |
| verify | Current owner evidence plus separate AuthorityCheck, followed by revision and policy checks in chief or portfolio. A failed check cannot save the proposal. |
| confirm | Propose an edit or Incubator save. Use current delivered selection and existing confirmation controls. |
| consult | Invoke the existing adviser coordinator. Separate feature, context, role, budget and per-idea gates still apply. |
| dialogue | Ask a focused question or use screened chat. No authority to report business success. |

One log batch can pair with one idea, goal achievement or outstanding review. A linked idea needs a single matching registered activity project and independent link approval before persistence. The owner transaction covers both. Independent operations can have separate receipts. Up to three distinct compatible reports can run together. Other combinations require a simpler request. No arbitrary action chains. A failed model selection or privacy block in the tools path leaves no pending activity. One metered repair is possible for selected quantity, category, completion and timer failures. It cannot change the selected commands. A successful log uses safe wording from the selection or a local receipt. The legacy optional commentary call does not run again.

## Controls and diagnostics

- `/new` starts a fresh subject, fences reusable chat history and retires pending idea capture offers. It doesn't delete saved records or revoke sharing grants. Explicit replies can still identify an earlier delivered turn.
- `/context` describes the local subject without repeating stored prose. An unrelated personal request can pass a narrow local standalone check after protected mail or work. Use `/new` when in doubt. Explicit replies and ambiguous fragments remain protected.
- Confirm a discussion with the supplied button or “just capture that”. A proposal uses its original owner turn, expiry of two hours within the same local date, delivered message identifiers and a one-use source key. Reply directly if there are several. Redirection uses the new message for verification. For an unknown project, open it locally with `/portfolio NAME` and restate the idea. No silent Incubator fallback.
- Ask for an Engineering assessment on an open idea. `IDEA_ADVICE_ENABLED`, `ADVISER_AI_ENABLED`, approved personal context, screened personal questions, enabled specialist and professional questions must all permit it. Use the offered one-time approval to resume. `/assessment` remains local. Use `/idearevoke ID` to withdraw prior grants.
- Use `/why` immediately after a request. Selection, authority, application receipt, model result and delivery describe different events. Check `/today`, `/backlog`, `/goals` or `/timer` before resubmitting a partial request. Never resubmit an entire combined request just to retry the failed part.
- Run `make dispatcher-report` as the service user from the installation. It groups retained tool turns over seven days by execution label, with repair counts, first-stage and verification usage, token totals, estimated or held USD and mean latency. Specialist, transcription, planning and chat calls need the ordinary billing report as well. Counts depend on retention. These labels alone cannot establish correctness.

## Known boundaries

The [inventory](CAPABILITY_REGISTRY.md) is the pilot scope. Explicit commands, recovery controls, local family projection and manual pending retries retain their previous paths. Unavailable mail views are omitted. Disabled specialist requests can still be selected to explain the restriction locally. Full project lists, private goal text and promise wording aren't exported for discovery. Projects use at most 16 approved or mentioned labels from the first 100 active rows. Goal and commitment snapshots are bounded to 32 each, running timers to eight. Other subjects use displayed references and local lookup. Topic switching is deliberately conservative. Activities marked ongoing_effort remain visible as elapsed effort and are excluded from completed objective evidence. General retrieval is local. Existing synthesis remains available for authorised specialist, planning and conversation paths. A model may still misunderstand intent or omit an action. The response is the record of what actually happened.


## Day 15.1

The Work contract carries one effort classification per item in the normal request. Optional evidence errors default to uncertain. The local measurement engine validates participation and completion, reads source revisions and computes time. No per-objective provider request or historical sweep is scheduled. The existing standalone guard allows a narrow, local elapsed activity fallback if selection is unavailable. For other observations use /log and /evidence ID.

A selection can propose a filtered objective review, identify a displayed ordinal, refine a typed draft field, propose a completion choice or change an estimate policy. These tools do not accept arbitrary record queries. Review [continuity](CONVERSATION_CONTINUITY.md) and [measurement](GOAL_MEASUREMENT.md) before enabling the pilot.

## Day 16

The tools catalogue adds show_adviser_profile(adviser), adviser_memory(adviser, field, choice, quote) and response_feedback(choice). Choices for memory are replace, append, remove and forget. Only delivered owner confirmation writes a proposed fact. A capture_idea verdict of confirm for a single identified project now stages a revision-bound save.

Optional relationships contain an opaque R reference, type, confidence, rationale and confirmation flag. An empty list is normal. A local map ties the reference to a screened title, native revision and measurement policy version. Invalid enrichment is discarded. Numerical contribution and closure remain in objectives.calculate and analyse. See [privacy](PRIVACY.md) for the separate title grants.
