# Configuring conversational intelligence

**0.16.1** · Use the [three tested overlays](../DAY_SIXTEEN_ONE_HANDOVER.md#three-configuration-choices). Keep paid assessment disabled for the first pilot. COS_PROACTIVE_AGGREGATES separately enables expanded metadata and the approval panel for scheduled wording. It defaults off. Check /privacy, /proactive and /ai before enabling. Review [estimated costs](AI_COSTS.md) and retain existing prices, provider and caps. Earlier version notes follow.

**0.12.1** · No settings changed. Keep verified pricing, budgets and model overrides. The extra write check uses the configured semantic role. ENGINEERING_DIAGNOSTICS=false and PRODUCTIVITY_CONTEXT=false remain separate opt-ins requiring screened questions. Engineering additionally needs PROFESSIONAL_QUESTIONS and AI_DIAGNOSTICS_ENABLED. Only make ai-evaluation-preview CASE=day121 is needed to check cost. See the [operator guide](../DAY_TWELVE_ONE_HANDOVER.md).

**0.11.2** · PLANNING_CONTEXT_MODE defaults to aggregates. Use approved_personal only with separate planning grants. This may increase tokens. Restart aurora.service. Keep EVALUATION_MAX_USD=0 outside deliberate [operator trials](AI_EVALUATION_112.md). See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** Keep existing providers, role overrides, verified prices and ceilings. PLANNING_AI_ENABLED, COUNCIL_AI_ENABLED and PROFESSIONAL_QUESTIONS default to false. EVALUATION_MAX_USD defaults to zero. See [the evaluation guide](AI_EVALUATION_111.md). See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

For 0.11.0 use the [Day 11 guide](../DAY_ELEVEN_HANDOVER.md) and [Chief of Staff changes and limits](CHIEF_OF_STAFF.md). Earlier release instructions below remain historical.

No new persistent setting in this patch. Run make ai-first-check in the source checkout for an offline environment and schema check. After upgrade use sudo -u aurora env AURORA_CHECK_OWNER=1 make -s -C /opt/aurora ai-first-check for a read-only installed check of effective mode, limits and pending count. This process-only switch is optional. Neither check contacts the provider. A positive result cannot prove account access, model compatibility or pricing. See the [owner trial](../DAY_TEN_TWO_HANDOVER.md).

In 0.10.2 set ADVISER_QUESTION_CONTEXT to intent_only (default) or screened_personal. Restart the worker after edits. This controls a second adviser request, independently of the First classifier. Use [AI First](AI_FIRST.md) to check model choices and recover pending items.

Keep settings in /etc/aurora/aurora.env via sudoedit. Restart aurora.service after edits. Never source this file. A new installation using .env.example starts local. Omitting AI_PROCESSING_MODE retains legacy Day 3 routing, including any previously enabled coaching, background labelling or transcription. No budget or key is added during upgrade.

| Private Telegram choice | Behaviour |
|---|---|
| /ai local | Blocks external conversation, coaching, classification and synthesis. Voice transcription has its own switch |
| /ai smart | Short simple logs and acknowledgements stay local. Questions, reflections and complex observations qualify for AI |
| /ai first | Eligible ordinary conversation uses AI. Exact controls, corrections, privacy exclusions and simple confirmations stay local |
| /mode quiet, balanced or chief | Adjust brevity and challenge independently |
| /ask followed by a question | Deeper reasoning in either enhanced mode. A follow-up can use recent delivered exchanges |
| /ai | Effective preferences, models, external voice and permissions |

Persistent Telegram choices override the initial environment defaults. Use /ai local to reverse activation. Set VOICE_ENABLED=false to prevent voice downloads and transcription. DAILY_BUDGET=0 disables paid calls across all modes. Enabling AI can resume older pending classification and coaching. Review queues first. Jobs inherit provider settings at the next invocation.

## Model roles

Classification uses CLASSIFICATION_MODEL or LLM_MODEL. Chat, explicit coaching and work use CONVERSATIONAL_MODEL or LLM_MODEL. /ask uses REASONING_MODEL or chat. Scheduled synthesis uses REVIEW_MODEL, then reasoning, then chat. TRANSCRIPTION_MODEL is separate. Empty optional role values inherit. Text uses Responses with store=false, strict JSON Schema for conversation and classification, no tools and no unsupported temperature or reasoning switches. Explicit /coach is free text. Transcription uses audio/transcriptions. AI_TIMEOUT bounds the provider request, normally 35 seconds. RESPONSE_TOKENS defaults to 4096 including any reasoning tokens. Legacy note classification uses 600. First uses RESPONSE_TOKENS. Chat context defaults to 1800 characters beyond the current question and framing. Deep and review context use the larger of that and REASONING_CONTEXT_CHARS, normally 8000.

**Verification limit.** The Cloud network denied the current [model catalogue](https://developers.openai.com/api/docs/models), [Responses reference and usage](https://developers.openai.com/api/reference/resources/responses/methods/create/), [structured output guide](https://platform.openai.com/docs/guides/structured-outputs) and [pricing](https://openai.com/api/pricing/) with HTTP 403. Existing identifiers gpt-4.1-mini and gpt-4o-mini-transcribe come from the repository. Availability, pricing and model-specific compatibility need independent confirmation. No new model ID was guessed.

**Cost-conscious starting point.** Keep the existing working LLM_MODEL, leave optional roles empty and use SMART. Retain the existing transcription model if needed. Do not replace a working setting with a sample default.

**Quality-first starting point.** Use AI_FIRST and CHIEF. Retain the working conversation model initially. Compare a currently available structured-output model in the synthetic evaluation before putting its verified ID into REASONING_MODEL and REVIEW_MODEL. Check completion, latency and cost before changing chat. Role selection is explicit. No premium escalation or cross-model retry occurs. Use [cost controls](AI_COSTS.md) and [acceptance checks](../DAY_FOUR_HANDOVER.md).

## Day 5 compatibility check · 22 December 2026

The official generated Python types confirm [Responses input, instructions, store, max_output_tokens and text](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response_create_params.py), [strict JSON schema](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response_format_text_json_schema_config_param.py) and [input, output, total and cached usage fields](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response_usage.py). The usage type also documents reasoning and cache-write details. Aurora prices reported input and output conservatively at operator rates and does not separately reconcile cache-write surcharges.

**Check model lifecycle before use.** The SDK [chat catalogue](https://github.com/openai/openai-python/blob/main/src/openai/types/shared/chat_model.py) lists an announced 14 January 2027 shutdown for gpt-4.1-mini. The [audio catalogue](https://github.com/openai/openai-python/blob/main/src/openai/types/audio_model.py) lists 26 February 2027 for gpt-4o-mini-transcribe. These are the repository examples. Check [deprecations](https://developers.openai.com/api/docs/deprecations) and your project access before relying on them. No model has been switched. The public model, guide, reference and pricing sites returned HTTP 403 in this environment. SDK type membership cannot establish availability, live schema acceptance or the price of any replacement.

## 0.8.0 overrides and additions

Keep current settings on upgrade. /ai local is the conservative text choice. SMART is the first option to evaluate after reviewing disclosure and pricing. New EMAIL_AI_ENABLED=false and OPPORTUNITY_AI_ENABLED=false are independent. Email uses chat. Opportunities use reasoning or chat. Both require an eligible request, enhanced mode and budget. AI_FIRST includes simple natural durations. See [routing and packets](AI_INTELLIGENCE.md). Voice remains a separate external path.

See [Day 9 routing](AI_ROUTING.md) for strategic SMART questions and the revised OPPORTUNITY_AI_ENABLED response. Local reviews require no new permission. BOARD_ENABLED never grants external processing permission.

## 0.9.1 opt-in

ADVISER_AI_ENABLED=false and BOARD_AI_ENABLED=false are independent. Keep both off for the first preview. After checking models and rates, enable the first for opinions and the second only for first-time saved board analysis. Use /ai smart for balanced routing. Advisers use REASONING_MODEL, then CONVERSATIONAL_MODEL, then LLM_MODEL. Board tries REVIEW_MODEL first in this configuration chain. There is no second call to another model. Both require positive INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION, existing key and budget. Work aggregates additionally require WORKDAY_AI_ENABLED. Keep limits unchanged. [Operator sequence](../DAY_NINE_ONE_HANDOVER.md).

In 0.10.0 ADVISER_CONTEXT_MODE and BOARD_CONTEXT_MODE accept aggregates (default) or approved_personal independently. The latter additionally requires /profile allow ID DOMAIN for each revision. See [operator table](../DAY_TEN_TWO_HANDOVER.md). /ai and /profile show context settings.

## Diagnostic controls in 0.11.2.1

AI_DIAGNOSTICS_ENABLED=true records redacted validation stages in the existing usage ledger. It does not opt in to response inspection. Set false and restart aurora.service to disable new collection. Use [the operator guide](../AI_DIAGNOSTICS_HANDOVER.md) for private reports, probe restrictions and expiry. Existing paid roles and ceilings remain independent.

### Day 13

No new model or disclosure setting is required. Preserve actual configured ceilings and per-role overrides. The larger strict schema can require a larger reservation than REQUEST_RESERVE. Use [the local budget report](AI_COSTS.md#0130--reconciliation) before changing configuration. [Pilot defaults](../DAY_THIRTEEN_HANDOVER.md#pilot-settings-and-acceptance) control additional local checks.

## 0.13.1 idea assessments

IDEA_ADVICE_ENABLED defaults to false. An operator choosing this optional path must also review ADVISER_AI_ENABLED, ADVISER_CONTEXT_MODE=approved_personal, ADVISER_QUESTION_CONTEXT=screened_personal, the enabled specialists, configured model prices and spending limits. Engineering also requires PROFESSIONAL_QUESTIONS=true. Those existing settings affect other adviser workflows too. Keep the current settings unless the wider effects have been reviewed. The effective Telegram mode must be AI First. A profile grant and a per-idea grant are separate. No automatic permission on upgrade.

Use [the evidence guide](ADVISER_TOOLS.md) before opting in. A plain-English review can incur a classifier call and, when eligible, one adviser request with at most one targeted repair. Each goes through the existing budget reservation and diagnostics. There is no new project background inference. /assessment, /ideashare ID, /idearevoke ID and /assessments ID are local controls. Revocation cannot withdraw an already transmitted request.

## 0.13.2 · Strategy and permission offers

No new variables. PRODUCTIVITY_CONTEXT remains false by default. /ai shows its configured value. The Strategy productivity tool requires adviser access and screened questions. It sends aggregate dates, manual effort and clock coverage, category and domain breakdowns, agreement and due counts and end-date leave status under existing exclusions. The local friction review is appended in the worker. See [exact fields and gates](../DAY_THIRTEEN_TWO_HANDOVER.md#productivity-and-privacy). AI First classification of an eligible current question is independent. Preserve existing model overrides and budget limits. With idea advice enabled, a delivered offer can resume one request after owner approval. No grant is created by installation.

## 0.13.3 · Optional Chief of Staff wording

COS_ACKNOWLEDGEMENT_MODE defaults to local. Selective considers eligible current AI First activities with project, frustration, protection or enjoyment flags. Always considers all eligible ordinary logs. Use lowercase local, selective or always. COS_ACKNOWLEDGEMENT_DAILY_CAP defaults to 0 USD. A positive cap must cover the reservation. Both controls are environment settings. Quiet mode and local processing still suppress calls. The existing daily, monthly and conversation budgets remain in force.

The ack role uses the conversational model override and configured prices. Only four booleans leave the application for this optional call. No raw text, identifiers or historical context. The receipt remains local even if a comment succeeds. Use /ai, /why, /budget and make ai-errors ROLE=ack. See [pilot limits and cost arithmetic](../DAY_THIRTEEN_THREE_HANDOVER.md#pilot-choices).

## 0.14.0 dispatcher

`COS_DISPATCH_MODE=legacy` retains existing interpretation. `tools` selects the [registered contract](AI_DISPATCHER.md) only for AI First. `COS_PROJECT_LABELS=` defaults empty. Allow only reviewed public names or aliases. Restart the worker after changing the environment. Inspect /ai and /why. No new prices or spending permissions. Tools use selection wording and verified receipts without a second acknowledgement charge. The [optional evaluation](CONVERSATIONAL_EVALUATION.md) requires separate approval and the existing EVALUATION_MAX_USD cap.
