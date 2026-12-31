"""Shared local vocabulary. Only registered commands can enter a menu."""

from dataclasses import dataclass

from . import correspondence
from .specialists import REGISTRY as ADVISERS

HOME = {
    "today": "☀️ Today",
    "week": "📅 My week",
    "log": "✍️ Log activity",
    "timeline": "🕓 Timeline",
    "work": "💼 Workday",
    "mail": "📥 Personal inbox",
    "goals": "🎯 Goals",
    "insight": "💡 Intelligence",
    "auto": "⚙️ Automations",
    "delegate": "🤝 Delegation",
    "about": "👤 About me",
    "settings": "🔧 Settings",
}


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    location: tuple[str, ...]
    examples: tuple[str, ...]
    aliases: tuple[str, ...]
    parameters: str
    access: str
    confirmation: str
    handler: str
    feature: str
    native: bool

    def available(self, cfg):
        if self.feature == "mail":
            return bool(correspondence.mailboxes(cfg))
        if self.feature == "work":
            return cfg.workday_enabled
        return True


REGISTRY = {}


def add(
    name,
    description,
    location="",
    examples="",
    *,
    aliases="",
    parameters="",
    access="owner records",
    confirmation="none",
    handler="",
    feature="",
    native=False,
):
    REGISTRY[name] = Capability(
        name,
        description,
        tuple(location.split()),
        tuple(examples.split("|")) if examples else (description.lower(),),
        tuple(aliases.split()),
        parameters,
        access,
        confirmation,
        handler or "/" + name,
        feature,
        native,
    )


add(
    "menu",
    "Open the home menu",
    examples="menu|show me the menu|what can you do|show me my options|home",
    aliases="home",
    native=True,
)
add(
    "today",
    "Today's activities",
    "today",
    "what have i done today|show me today",
    native=True,
)
add(
    "timeline",
    "View the day's timeline",
    "timeline",
    "show me my timeline|timeline today|show my timeline|timeline",
    parameters="[today|yesterday]",
    native=True,
)
add(
    "log",
    "Log an activity",
    "log",
    "log an activity|log activity",
    parameters="text",
    native=True,
)
add(
    "workday",
    "Record working day",
    "work",
    "let's review my working day|review my working day",
    feature="work",
    native=True,
)
add(
    "ask",
    "Ask Aurora",
    "insight",
    parameters="question",
    access="AI policy and approved context",
    native=True,
)
add("review", "Evening review", "today", "review my day|evening review", native=True)
add(
    "week",
    "Review my week",
    "week",
    "how's my week looking|show me my week|my week",
    native=True,
)
add(
    "settings",
    "Settings and preferences",
    "settings",
    "settings|show me my settings",
    native=True,
)
add(
    "help",
    "See examples and commands",
    "settings",
    "help|show help",
    aliases="start",
    native=True,
)
add("yesterday", "Yesterday's activities", examples="show me yesterday")
add(
    "calendar", "Today's calendar", "today", "show me my calendar|what's on my calendar"
)
add(
    "priorities",
    "Weekly priorities",
    "today goals week",
    "what are my priorities|show my priorities",
)
add(
    "commitments",
    "Commitments",
    "today mail delegate",
    "show my commitments|what have i committed to",
)
add(
    "previousday",
    "Yesterday",
    "timeline",
    "timeline yesterday|show me yesterday's timeline",
    handler="/timeline yesterday",
)
add(
    "unplaced",
    "Without confirmed times",
    "timeline",
    "what haven't i assigned a time to|activities without confirmed times|show unplaced activities|unplaced|show activities without confirmed times",
    parameters="[date]",
)
add(
    "reconcile",
    "Review activities",
    "timeline",
    "review activities|reconcile|review my activities|let's reconcile",
    parameters="[date]",
)
add(
    "remind",
    "Remind me about a commitment",
    parameters="ID",
    confirmation="explicit record",
)
add("overlaps", "Review overlaps", "timeline")
add(
    "edit",
    "Correct an activity",
    "timeline",
    "change the previous activity|edit my last activity|correct an activity|edit|set time|change time",
)
add(
    "undo",
    "Undo",
    "timeline",
    "undo that|undo",
    confirmation="explicit command or event-bound button",
)
add(
    "place",
    "Set activity time",
    parameters="ID [date] start [end]",
    confirmation="confirm duration changes",
)
add("quick", "Quick check-in", "work", feature="work")
add("workhistory", "Workday history", "work", feature="work")
add("professional", "Professional insights", "work", feature="work")
add("skipwork", "Skip today", "work", feature="work", handler="/workday skip")
add(
    "email",
    "Important correspondence",
    "mail",
    feature="mail",
    aliases="inbox",
    access="selected local mail index",
)
add(
    "followups",
    "Follow-ups",
    "mail",
    feature="mail",
    access="selected local mail index",
)
add(
    "waiting",
    "Waiting for others",
    "mail",
    feature="mail",
    access="selected local mail index",
)
add("emailstatus", "Email status", "mail settings", access="integration status")
add("assess", "Review one opportunity", "insight")
add("emailinsight", "Email pattern review", "mail", feature="mail")
add("emailreport", "Filtering report", "mail", feature="mail")
add("emailpreferences", "Email preferences", "mail", feature="mail")
add("goals", "Current goals", "goals", "show my goals|what are my goals")
add("outcomes", "Review goal progress and outcomes", "goals", "show my outcomes")
add("evidence", "Check participation for one completed activity", "goals")
add("measures", "Review objective measurements", "goals")
add("projects", "Active projects", "goals", "show my projects")
add("ideas", "Ideas backlog", "goals")
add("protected", "Protected time", "goals")
add(
    "insights",
    "Behavioural patterns",
    "insight",
    "show my insights|personal insights|behavioural patterns",
)
add("weekly", "Weekly review", "insight", handler="/week")
add(
    "intelligence",
    "AI usage",
    "insight",
    "how much ai have i used|show ai usage",
    aliases="aiusage",
    parameters="[today|week|month]",
)
add(
    "why",
    "Explain last response",
    "insight",
    "why did you say that|explain your last response",
)
add("opportunities", "Opportunities", "auto delegate", "show opportunities")
add("investigations", "Active investigations", "auto")
add("proposals", "Proposed improvements", "auto")
add("experiments", "Experiments", "auto today", "show my experiments")
add("savings", "Verified savings", "auto")
add(
    "delegate",
    "Delegation opportunities",
    "delegate",
    "what should i delegate|show delegation opportunities",
)
add(
    "profile",
    "Personal profile",
    "about",
    "what have you learned about me|show my profile",
)
add(
    "onboard",
    "Onboarding",
    "about",
    "start onboarding",
    confirmation="confirm each draft",
)
add("people", "People", "about", "show my people")
add("preferences", "Preferences", "about", "show my preferences")
add("memory", "Memories", "about", "show my memories")
add("ambitions", "Ambitions", "about", "show my ambitions")
add("values", "Values", "about", "show my values")
add(
    "interaction",
    "Button preferences",
    "settings",
    parameters="[minimal|balanced|interactive]",
)
add("mode", "Response style", "settings", parameters="[quiet|balanced|chief]")
add(
    "ai",
    "AI processing",
    "settings",
    parameters="[local|smart|first]",
    confirmation="explicit setting",
)
add("notifications", "Notifications", "settings")
add("morning", "Morning briefing", "settings")
add("evening", "Evening review time", "settings")
add("worksettings", "Workday settings", "settings")
add("privacy", "Privacy", "settings")
add("calendarstatus", "Calendar status", "settings")
add("status", "System health", "settings")
add("version", "Version", "settings")
add("breakdown", "Administration breakdown", "week")
add("compare", "Compare weeks", "week")
add("automate", "Find improvements", "week")
add("idea", "Record an idea", "log", parameters="text")
add("friction", "Record friction", "log", parameters="text")
add("coach", "Request coaching", parameters="question", access="AI and coaching policy")
add("remember", "Remember a fact", parameters="text")
add("forget", "Forget a memory", parameters="ID", confirmation="confirm deletion")
for name, desc in {
    "correct": "Correct duration or category",
    "category": "Set category",
    "confirm": "Confirm attendance",
    "skip": "Skip record",
    "done": "Complete promise",
    "private": "Keep fact private",
    "share": "Allow eligible fact in AI context",
}.items():
    add(
        name,
        desc,
        parameters="ID value" if name in ("correct", "category") else "ID",
        confirmation="explicit record",
    )
for name in ("accept", "dismiss", "defer", "revisit"):
    add(
        name,
        name.title() + " opportunity",
        parameters="topic",
        confirmation="explicit topic",
    )

add(
    "plan",
    "Today's plan",
    "today goals",
    "plan my day|what's the best use of my time today|what should i focus on|today's plan",
    confirmation="owner accepts proposal",
)
add(
    "tomorrow",
    "Tomorrow's plan",
    "today",
    "help me plan tomorrow|plan tomorrow|tomorrow's plan",
    handler="/plan tomorrow",
)
add(
    "attention",
    "Needs attention",
    "today insight",
    "what am i at risk of forgetting|what needs attention|needs attention",
)
add(
    "prepare",
    "Meeting preparation",
    "today",
    "prepare for tomorrow|meeting preparation",
)
add(
    "decisions",
    "Decision journal",
    "today goals",
    "decision journal|what decisions have i made recently",
    confirmation="confirm draft",
)
add("proactive", "Proactive settings", "today settings", "proactive settings")
add("due", "Change a deadline", parameters="ID DD/MM/YYYY [HH:MM]")
add("holiday", "Holiday Mode", "settings work", "show my upcoming holidays")
add("builder", "Engineering", "auto delegate settings", "open builder")
add("assignments", "Assignments", "auto delegate", "show assignments")
add("commission", "New assignment", "auto delegate", "prepare a brief")
add("agents", "Specialist advisers", "insight")
add("board", "Weekly board meeting", "insight")
add("new", "Start a fresh conversation")
add("context", "Show the current conversation topic")

for identifier, spec in ADVISERS.items():
    add(identifier, spec.name)
ALIASES = {
    alias: cap.handler
    for cap in REGISTRY.values()
    for alias in (cap.name, *cap.aliases)
}
PHRASES = {
    example: cap.handler for cap in REGISTRY.values() for example in cap.examples
}
PHRASES.update(
    {
        "be less chatty": "/mode quiet",
        "switch on chief mode": "/mode chief",
        "switch on balanced mode": "/mode balanced",
        **{
            f"use {v} buttons": "/interaction " + v
            for v in ("minimal", "balanced", "interactive")
        },
    }
)


def normal(text):
    return text.strip(" .?!").lower().replace("’", "'")


def route(text):
    if text.startswith("/"):
        cmd, sep, arg = text.partition(" ")
        return ALIASES.get(cmd[1:].lower(), cmd) + sep + arg
    phrase = normal(text)
    for verb in ("remind me about", "complete", "set time for"):
        if phrase.startswith(verb + " "):
            entry = phrase[len(verb) + 1 :].removeprefix("#")
            if entry.isdecimal() and 0 < len(entry) <= 18:
                return {
                    "remind me about": "/remind ",
                    "complete": "/done ",
                    "set time for": "/place ",
                }[verb] + entry
    return PHRASES.get(phrase, text)


def help_text(cfg):
    return (
        "Ask an adviser directly or ask how you spent today. /goals · /plan next week · /tomorrow · /board review · /why. Try “Make that a commitment”.\n"
        "/pending · recover unclassified observations. Try “Show me my options”, “Spent the last hour reading” or “Undo that”.\n"
        + "\n".join(
            (cap.handler + " " + cap.parameters).strip() + " · " + cap.description
            for cap in REGISTRY.values()
            if cap.available(cfg) and cap.handler == "/" + cap.name
        )
    )


def native_commands():
    return [
        {"command": cap.name, "description": cap.description}
        for cap in REGISTRY.values()
        if cap.native
    ]


async def manage_menu(bot, operation):
    owner = bot.cfg.telegram_user_id
    scope = {"type": "chat", "chat_id": owner}
    desired = native_commands()
    if operation == "install":
        await bot.call("setMyCommands", scope=scope, commands=desired)
        await bot.call(
            "setChatMenuButton", chat_id=owner, menu_button={"type": "commands"}
        )
    elif operation == "remove":
        await bot.call("deleteMyCommands", scope=scope)
        await bot.call(
            "setChatMenuButton", chat_id=owner, menu_button={"type": "default"}
        )
    current = await bot.call("getMyCommands", scope=scope)
    menu = await bot.call("getChatMenuButton", chat_id=owner)
    matches = current == desired and menu.get("type") == "commands"
    if operation == "install" and not matches:
        raise ValueError("Menu verification failed")
    return f"Owner chat · {len(current)} commands · commands button {menu.get('type') == 'commands'} · matches preview {matches}"
