# Response modes

Use /mode to inspect the current mode. The database preference takes precedence over RESPONSE_MODE, which defaults to balanced. All modes preserve logging and answer direct queries.

- /mode quiet gives short acknowledgements and avoids unsolicited opportunity questions. “Be a bit less chatty” and “Don’t ask so many questions” select quiet.
- /mode balanced adds occasional process questions, including a weekly reporting breakdown. A topic has a seven-day conversational suggestion cooldown.
- /mode chief adds proactive protection and challenges about new ideas against real weekly priorities. Try “Challenge me more”.
- “Just log things for the rest of today” temporarily overrides the preference until local midnight. An explicit mode change clears the override. Existing scheduled briefings have their own switches.
