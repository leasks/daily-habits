# Holiday Mode

Use /holiday from Settings or Workday. Say “I'm off work next week”, “I'm taking Friday off” or “Pause workday check-ins until Monday”. The named weekday is the next occurrence. Next week is Monday to the following Monday. “I'm on holiday until 4 January” asks whether 4 January is your return. Choose Last day off to return on 5 January. Confirm a mode to save.

- Pause Workday only suppresses the scheduled debrief and retains normal capacity, notifications and approved jobs.
- Full Holiday Mode suppresses Workday prompts and extra proactive alerts, drops work recommendations from scheduled summaries, frees ordinary working hours for personal planning and pauses new engineering starts. Calendar blocks, protected periods, explicit reminders, quiet hours and caps remain.
- Adjust settings can retain normal working-hour restrictions or move an enabled morning to at least 09:00 and pause or continue starts. The short holiday digest contains planned items and due commitments. On-demand reports remain available.

Use /holiday status to see IDs and possible calendar suggestions. A calendar title never activates leave. /holiday cancel 2 removes just that range. To change the return, cancel that ID and enter /holiday 24/12/2026 05/01/2027 with your actual start and return. For active leave start the replacement today. “I'm back at work” cancels active ranges. /holiday cancel cancels active and upcoming periods. A holiday ends automatically at the start of the return day.

Overlapping periods combine each enabled option. Any pause wins. Dates are whole local days. No SSH edit is needed. Existing WORKDAY_EXCLUDE and WORKDAY_INCLUDE resume unchanged. A prompt queued before confirmation is checked again before sending. A message already in flight can still arrive.
