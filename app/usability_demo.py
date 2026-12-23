"""Offline walk-through using the real inbox, outbox and callback dispatcher."""

import asyncio
import sys
from datetime import UTC, datetime

from . import db, telegram, worker
from .config import Settings
from .demo import fixture


class Chat:
    def __init__(self, conn):
        self.conn = conn
        self.cfg = Settings(
            telegram_user_id=1001, projects="Aurora", ai_processing_mode="local"
        )
        self.ref = 0
        self.mid = 0
        self.options = {}
        self.calls = []
        self.text = ""

    async def call(self, method, **kwargs):
        self.calls.append(method)
        if method == "answerCallbackQuery":
            return True
        assert method in ("sendMessage", "editMessageText")
        if method == "sendMessage":
            self.mid += 1
        self.text = kwargs["text"]
        self.options = {
            b["text"]: b["callback_data"]
            for row in kwargs.get("reply_markup", {}).get("inline_keyboard", [])
            for b in row
        }
        return {"message_id": kwargs.get("message_id", self.mid)}

    async def turn(self, text="", data=None, mid=None, stamp=None):
        self.ref += 1
        owner = {"id": 1001}
        message = {"chat": {"type": "private", **owner}, "message_id": mid or self.mid}
        if text.startswith(">"):
            data = self.options[text[1:]]
        update = {"update_id": self.ref}
        if data:
            update["callback_query"] = {
                "from": owner,
                "message": message,
                "data": data,
                "id": str(self.ref),
            }
        else:
            update["message"] = {
                **message,
                "from": owner,
                "message_id": 10000 + self.ref,
                "date": int((stamp or datetime.now(UTC)).timestamp()),
                "text": text,
            }
        with db.transaction(self.conn, self.cfg) as c:
            telegram.ingest(c, [update], self.cfg)
        assert await worker.process(self.conn, self)
        self.text = ""
        await worker.deliver(self.conn, self)
        return self.text


async def demo():
    with fixture() as conn:
        bot = Chat(conn)
        print("Aurora · private disposable demonstration")

        async def send(text):
            print("\nYou ·", text)
            print(await bot.turn(text))
            print("   ".join("[" + label + "]" for label in bot.options))

        for message in [
            "Show me my options",
            ">🕓 Timeline",
            ">Today",
            ">‹ Back",
            ">⌂ Home",
            "Spent 45 minutes walking the dog.",
            "What haven't I assigned a time to?",
            ">Review activities",
            ">Just finished",
            ">Change time",
            "07:15 08:00",
            "Spent the last hour working on Aurora.",
            "Show my timeline",
            "Undo that",
            "Spent 30 minutes reporting",
            "That was actually yesterday afternoon.",
            "Timeline yesterday",
            "Use minimal buttons",
            "Spent 20 minutes reading",
            "Use interactive buttons",
        ]:
            await send(message)
        if sys.stdin.isatty():
            print("Type a message or >button label. Enter alone finishes.")
            while True:
                try:
                    message = input("You › ")
                except EOFError:
                    break
                if not message:
                    break
                if message.startswith(">") and message[1:] not in bot.options:
                    print("Choose a displayed label.")
                    continue
                await send(message)


if __name__ == "__main__":
    asyncio.run(demo())
