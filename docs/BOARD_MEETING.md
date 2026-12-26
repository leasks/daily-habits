# Weekly personal board · 0.9.1

Send **/board preview** for a fresh local read. It records an ordinary private turn and route counter. It creates no meeting, uses no inference and leaves scheduled capacity intact.

**/board** saves the first meeting for the local week. The week starts on BOARD_DAY. Opening it early fixes the evidence for that week. Reopen to refresh buttons, or preview after changing records. Use /board details for supporting observations and alternatives, /board previous for the last earlier meeting, /board history for up to eight meetings and /board review to find outstanding intentions. Try “Why did you choose that?”, “Challenge that recommendation” or “Is there a simpler option?” immediately after a review. Follow-ups use the adviser subjects and current evidence. They do not replay private turns to an adviser model.

## How the Chair chooses

Each enabled adviser can supply one local candidate. No supported candidate means no proposal. Within the next seven days a dated commitment due in the first two days ranks highest, followed by calendar clashes. Confirmed objective context and administration on three or more recorded days come before routine maintenance. Open improvement cases, recorded enjoyment, reduced exercise records or shorter repeated patterns can outrank routine consistency. Equal bands use stable identifiers, independent of declaration order. A local adviser objective raises that domain to the objective band. Its wording is not interpreted as a rule. Missing evidence never proves inactivity.

Deferral lowers routine priority. An outstanding accepted or started intention occupies its domain until reviewed. Completion, rejection and withdrawal suppress the same evidence basis. The basis uses bounded references or aggregate metrics when references are unavailable, plus local objective context. Changes in source coverage can change it. Decisions from 0.9.0 lack this fingerprint.

**BOARD_AI_ENABLED** independently permits one coordinator assessment at first creation through the typed /board command or scheduled first delivery. Opening from the button menu stays local. No repeat on reopening or provider failure. [The approved subset](AI_ROUTING.md) may be smaller than the local list. The model recommends an order for eligible items with a leading approach and qualitative challenge. The first message shows this separately. Original numbers, buttons, evidence and saved local order remain stable. Reopening shows the saved decisions and whether AI was consulted. No charge for reviewing history.

## Your decisions

- Accept, defer or reject by number. Acceptance records intention only. Start, complete or withdraw using the new buttons. /board previous and /board review can update progress on older accepted decisions. Marking an item complete never adds measured savings.
- Modify toggles a suggested alternative. For your own words, reopen /board then send /board revise 1 Compare two preparation methods. Confirm the revision, then accept it separately. A fitness proposal also understands “Make that two runs rather than three, and review it in a fortnight.” The review date is displayed, with no reminder or booking. Revision clears any current link and review date unless specified anew.
- Reopen /board after acceptance and use /board link 1 #42 with the correct open manual commitment. Confirm the link. One link per priority, no duplicate link in this meeting. There is no creation, scheduling, automatic progress inference, experiment or build. Use existing separate controls for those choices.
- Current accepted or started text can appear in private daily briefings. Action buttons bind to the owner, delivered message, nonce and version and expire after two hours. Use /menu to leave.

## Scheduling and storage

BOARD_ENABLED=false keeps the existing weekly briefing. True substitutes the board in its weekly slot. BOARD_DAY=6 means Sunday, Monday is 0. BOARD_TIME=18:00 uses the configured timezone, normally Europe/London. BOARD_MAX_PRIORITIES=3 permits 1–3. The existing two-hour catch-up window, quiet hours, quiet mode and shared daily cap apply. Scheduling and reservation are serialised in one transaction. An existing meeting or quiet mode skips reservation. A first delivery refused by policy returns the slot. Ambiguous sends retain their allowance. The normal weekly schedule resumes on disabling the board. Leave omits work.

Schema 14 retains up to 52 meeting documents under owner-scoped user_preferences keys starting with :board: and the week date. They include aggregate reports, references, decision events and revisions. Backups and historical reports can outlive source edits or deletions. Keep them private. Ledger receives only fixed topic and adviser labels, dates, evidence status, decision states and an assistance indicator.
