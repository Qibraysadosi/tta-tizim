"""Builds chat exports the way Telegram Desktop writes them (fields: docs/IMPORT-TELEGRAM.md).

All people are invented and all phones are from the non-existent +998 00 range.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any, Self

from app.core.clock import TASHKENT
from tests.factories import tashkent

Json = dict[str, Any]

START = tashkent("2026-12-21", "10:00")
SECOND = 1 / 60  # everything else is counted in minutes
CHANNEL_ID, GROUP_ID = 1000000001, 1000000002
CHANNEL, GROUP = "TA lidlar", "TA lidlar muhokamasi"


@dataclass(frozen=True, slots=True)
class Person:
    name: str | None
    id: str


AZIZA = Person("Aziza", "user7000000001")
SARDOR = Person("Sardor", "user7000000002")
THE_CHANNEL = Person(CHANNEL, f"channel{CHANNEL_ID}")
THE_GROUP = Person(GROUP, f"channel{GROUP_ID}")  # an administrator who writes anonymously


def card(name: str = "Dilnoza Karimova", number: int = 1, course: str = "Massaj") -> str:
    return f"Ism: {name}\nTelefon raqami: 00 {number:03d} 00 00\nYoshi: 24\ntumani: Yunusobod\nkurs: {course}"


def at(minutes: float) -> datetime:
    """`minutes` after the first lead."""
    return START + timedelta(minutes=minutes)


def local(moment: datetime, zone: tzinfo = TASHKENT) -> str:
    """Local time of the exporting computer, without an offset."""
    return moment.astimezone(zone).strftime("%Y-%m-%dT%H:%M:%S")


def reaction(
    emoji: str | None, *people: tuple[Person, float], count: int | None = None, **extra: Any
) -> Json:
    """`people` with the minute of their reaction; channels give only `count`."""
    zone = extra.pop("zone", TASHKENT)
    kind: Json = {"type": "emoji", "emoji": emoji} if emoji else {"type": "custom_emoji", "document_id": ""}
    recent = [
        {"from": person.name, "from_id": person.id, "date": local(at(minute), zone)}
        for person, minute in people
    ]
    return {**kind, "count": count or len(people), **({"recent": recent} if recent else {}), **extra}


@dataclass(slots=True)
class Chat:
    """One chat of an export; messages are added in the order of their ids."""

    id: int
    name: str
    type: str
    zone: tzinfo = TASHKENT
    messages: list[Any] = field(default_factory=list)

    def add(self, number: int, minute: float, text: Any = "", *, by: Person, **extra: Any) -> Self:
        self.messages.append(
            {
                "id": number,
                "type": "message",
                "date": local(at(minute), self.zone),
                "date_unixtime": str(int(at(minute).timestamp())),
                "from": by.name,
                "from_id": by.id,
                "text": text,
                "text_entities": [{"type": "plain", "text": text}] if text else [],
                **extra,
            }
        )
        return self

    def edited(self, minute: float) -> Json:
        return {"edited": local(at(minute), self.zone), "edited_unixtime": str(int(at(minute).timestamp()))}

    def service(self, number: int, minute: float, action: str = "pin_message") -> Self:
        self.add(number, minute, by=THE_CHANNEL)
        message = self.messages[-1]
        message |= {"type": "service", "actor": message.pop("from"), "actor_id": message.pop("from_id")}
        message["action"] = action
        return self

    def as_json(self) -> Json:
        return {"name": self.name, "type": self.type, "id": self.id, "messages": self.messages}


class Channel(Chat):
    __slots__ = ()

    def __init__(self, **values: Any) -> None:
        super().__init__(**{"id": CHANNEL_ID, "name": CHANNEL, "type": "private_channel", **values})

    def post(self, number: int, minute: float, text: Any, **extra: Any) -> Self:
        return self.add(number, minute, text, by=THE_CHANNEL, **extra)


class Group(Chat):
    __slots__ = ()

    def __init__(self, **values: Any) -> None:
        super().__init__(**{"id": GROUP_ID, "name": GROUP, "type": "private_supergroup", **values})

    def copy(self, number: int, minute: float, text: Any, **extra: Any) -> Self:
        """What Telegram itself puts into the group for every post of the channel."""
        origin = {
            "forwarded_from": CHANNEL,
            "forwarded_from_id": THE_CHANNEL.id,
            "saved_from": CHANNEL,
        }
        return self.add(number, minute, text, by=THE_CHANNEL, **origin, **extra)

    def reply(self, number: int, to: int, minute: float, text: Any, by: Person = AZIZA, **extra: Any) -> Self:
        return self.add(number, minute, text, by=by, reply_to_message_id=to, **extra)


def account(*chats: Chat) -> Json:
    """Export of a whole account: chats lie deeper and are surrounded by other data."""
    return {
        "about": "Here is the data you requested.",
        "personal_information": {"user_id": 7000000009, "first_name": "Sinov", "bio": "messages"},
        "contacts": {"about": "…", "list": [{"first_name": "Lola", "phone_number": "00 111 22 33"}]},
        "chats": {"about": "…", "list": [chat.as_json() for chat in chats[1:]]},
        "left_chats": {"about": "…", "list": [chat.as_json() for chat in chats[:1]]},
    }


def save(folder: Path, content: Chat | Json | str | bytes, name: str = "yuklama") -> Path:
    path = folder / name
    path.write_bytes(encode(content))
    return path


def encode(content: Chat | Json | str | bytes) -> bytes:
    if isinstance(content, Chat):
        content = content.as_json()
    if isinstance(content, dict):
        content = json.dumps(content, ensure_ascii=False, indent=1)
    return content.encode() if isinstance(content, str) else content


def save_zip(folder: Path, files: Mapping[str, Chat | Json | str | bytes] | Sequence[Chat]) -> Path:
    """Folders of several exports in one archive, or an archive with exactly these files."""
    if not isinstance(files, Mapping):
        files = {f"ChatExport_{i}/result.json": chat for i, chat in enumerate(files, 1)}
    path = folder / "yuklama"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, encode(content))
    return path
