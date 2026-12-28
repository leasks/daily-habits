# Telegram navigation and operator controls

**0.12.0 candidate** · Try asking about the current version, outstanding promises, learning time or advice. See [supported operations](CAPABILITY_REGISTRY.md). /familyforget ID removes a confirmed private family note. There is no automatic menu installation. [Day 12 guide](../DAY_TWELVE_HANDOVER.md). Earlier release notes follow.

**0.11.2** · Use /planning to inspect grants, /progress to review activity links and /board reconsider to request a new deliberation. Accept day and Reject proposal apply only to the displayed day. /plan tomorrow checks the saved result. See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** Use /board resume, /board details, /goals, /monitor ID stop, /monitor ID snooze 3, /monitor ID every 7 and /familycommit next week. Natural requests for planning use optional intelligence. /tomorrow remains a free factual view. See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

Say **Menu**, **Show me my options** or **What can you do?** for the inline home screen. It works independently of Telegram’s native command menu. The [user guide](USER_GUIDE.md) covers common journeys.

## Native command menu

The preview reads the local capability registry. It loads no server credentials and makes no API request.

```bash
cd ~/aurora-source
make telegram-menu-preview
```

The deliberately small list is /menu, /today, /timeline, /log, /workday, /ask, /review, /week, /settings and /help. An unavailable Workday or AI feature explains its requirements. Advanced commands remain available by typing them. See /help for the locally available command descriptions.

After upgrading the managed installation, use the existing service account and its normal configuration. The following commands **contact Telegram**. Use the intended bot and a positive private TELEGRAM_USER_ID. First open the bot’s private chat as its owner. Check any pre-existing owner-specific command or Web App customisations before replacing them. Status prints counts and a comparison, without tokens or message contents.

```bash
sudo -u aurora make -C /opt/aurora telegram-menu-status
sudo -u aurora make -C /opt/aurora telegram-menu-install
sudo -u aurora make -C /opt/aurora telegram-menu-status
```

Expect **10 commands · commands button True · matches preview True**. Reopen the private chat if the client caches the previous list. A more specific language list can override the language-neutral list. Installation sets the owner chat scope, sets the commands button and reads both back. The two writes are independent. If interrupted, review status and retry the same installation. Nothing registers on startup, migration, upgrade, webhook delivery or polling.

To remove the owner override while this version is still installed, run the following command. It deletes this chat’s language-neutral command list and resets its button to default. Global lists and language-specific overrides may still apply. Restore previous custom settings separately if required.

```bash
sudo -u aurora make -C /opt/aurora telegram-menu-remove
```

## Official API checks

Checked the official [Bot API 10.5 server implementation](https://github.com/tdlib/telegram-bot-api/blob/5df614c91dab8662cfbb24a501ec89949fdcfebb/telegram-bot-api/Client.cpp) and its pinned [TDLib interface documentation](https://github.com/tdlib/td/blob/f10611ee1f03f91ddae8185483a1ccfd3d664668/td/generate/scheme/td_api.tl). The public core.telegram.org reference returned HTTP 403 from the development environment. The checks covered API names and mapping, documented user scope, language fallback and menu types. Registration tests use a simulated transport. Client display and actual bot permissions require an operator check.

| [Bot API reference](https://core.telegram.org/bots/api) | Aurora request |
|---|---|
| [setMyCommands](https://core.telegram.org/bots/api#setmycommands), getMyCommands, deleteMyCommands | BotCommandScopeChat with type chat and chat_id equal to the owner. Commands omit the slash. No global or group changes. |
| [setChatMenuButton](https://core.telegram.org/bots/api#setchatmenubutton), getChatMenuButton | Explicit private chat_id. Type commands to install and default to remove. |
| [InlineKeyboardButton](https://core.telegram.org/bots/api#inlinekeyboardbutton) | Callback data stays below 64 bytes and contains no activity text. The worker answers callback queries after committing. |
| [editMessageText](https://core.telegram.org/bots/api#editmessagetext) | Reuse a delivered menu for navigation when the reply fits. Fall back to a new reply on a rejected edit. |

## Local controls and safety

app/capabilities.py supplies the vocabulary, alias expansion, descriptions, examples, parameters, access and confirmation metadata, feature gates, menu locations and fixed handler routes. Additional free-form capture and domain-specific follow-ups stay with their existing handlers. A model cannot create an executable command. Optional correspondence reads require verified, selected Mailopoly accounts. Status remains available to explain missing configuration. Notification and integration settings show operator-controlled configuration.

Polling requests messages and callback queries. If using a separately managed webhook, include both types in its allowed updates and keep the existing webhook secret. The private sender and chat must match the configured owner. A menu press carries an opaque nonce and index. Aurora checks the exact delivered message, age, stored action and current records inside the owner transaction. A keyboard expires after two hours or its first valid press. A later edit invalidates record-specific actions. The Undo button checks the latest eligible event again. Text remains usable when a keyboard expires. Workday retains its own dated nonce and feature checks.

Use **Settings → Button preferences** to change optional shortcuts. Choose **Response style** separately. Enabling external AI through **AI processing** asks for confirmation. Local navigation, reconciliation, reports and settings do not use paid routing.

## Day 5 additions

Open **Today** for the plan, tomorrow, attention, preparation, decisions, experiments, commitments and proactive settings. **Settings** also offers proactive settings. The ten native commands remain unchanged. No registration is needed for the new inline routes. A plan action checks the date, current outcome list and revision. Attention actions refresh eligibility and compare the revision. A typed decision answer retires its draft keyboard. A schedule can offer fewer buttons in Minimal mode. See [the conversation guide](USER_GUIDE.md).

Engineering appears under Automations, Delegation and Settings. Holiday Mode is under Settings and Workday. /builder, /assignments, /commission and /holiday are optional text commands. No native command registration changes. Execution approval uses the nonce of the final delivered review, the current user, the exact revision and policy. Stale and repeated actions cannot authorise another paid attempt.
