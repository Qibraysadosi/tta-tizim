"""Reads "Export chat history" files of Telegram Desktop (JSON, or a ZIP that contains it).

An export of a busy group easily reaches 200 MB and `json.load` needs several times that in memory, so
the document is decoded one message at a time. Field names come from the source code of Telegram Desktop;
docs/IMPORT-TELEGRAM.md lists the links and explains what the format does not tell.
"""

from __future__ import annotations

import codecs
import io
import json
import re
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any, NamedTuple, TextIO

from app.core.clock import TASHKENT
from app.services.importers.base import ImportFailed
from app.services.leads_writer import Reaction, Reactor

RESULT_NAME = "result.json"
HTML_NAME = "messages.html"
HTML_TITLE = b"<title>Exported Data</title>"
PAID = "⭐"  # a reaction bought for Telegram Stars
READ_SIZE = 1 << 20  # characters per read
MAX_VALUE = 1 << 25  # one JSON value longer than this is a damaged file, not a message
MAX_UTC_OFFSET = timedelta(hours=14)
MAX_ID = 1 << 63
MAX_EMOJI = 32  # characters; longer ones exist only in damaged files
MAX_UNPACKED = 2 << 30  # bytes
ENCRYPTED = 0x1  # flag bit of a password-protected ZIP member

_SPACE = re.compile(r"[ \t\r\n]*")
_PEER = re.compile(r"(?:user|chat|channel)?\d{1,20}")
_HALF_CHARACTER = re.compile("[\ud800-\udfff]")  # half of an emoji: no database accepts it
_MEDIA_KEYS = ("media_type", "photo", "file", "contact_information", "location_information")


class BrokenJson(Exception):
    """The document ends too early or is not JSON at all."""


class BadMessage(Exception):
    """One message lacks something essential; `column` names the damaged field."""

    def __init__(self, column: str) -> None:
        super().__init__(column)
        self.column = column


class UnsupportedMessage(BadMessage):
    """Telegram Desktop was older than the message and wrote only its id."""


class JsonStream:
    """Walks through a JSON document, holding only the value that is being read."""

    def __init__(self, source: TextIO) -> None:
        self._source = source
        self._decoder = json.JSONDecoder(strict=False)
        self._buffer = ""
        self._position = 0

    def peek(self) -> str:
        """The next significant character, or an empty string at the end of the document."""
        while True:
            match = _SPACE.match(self._buffer, self._position)
            self._position = match.end() if match else self._position
            if self._position < len(self._buffer):
                return self._buffer[self._position]
            if not self._read_more(READ_SIZE):
                return ""

    def value(self) -> Any:
        """Decode the whole value at the current position."""
        self.peek()
        size = READ_SIZE
        while True:
            try:
                value, end = self._decoder.raw_decode(self._buffer, self._position)
            except (ValueError, RecursionError):
                if len(self._buffer) > MAX_VALUE or not self._read_more(size):
                    raise BrokenJson from None
                size *= 2
                continue
            # A number that touches the end of the buffer may continue in the next piece.
            if end == len(self._buffer) and self._read_more(size):
                continue
            self._position = end
            return value

    def members(self) -> Iterator[Any]:
        """Keys of the object that starts here; the caller must read the value of every key."""
        yield from self._container("{", "}", keyed=True)

    def items(self) -> Iterator[Any]:
        """One step per element of the array that starts here; the caller must read every element."""
        yield from self._container("[", "]", keyed=False)

    def _container(self, opening: str, closing: str, *, keyed: bool) -> Iterator[Any]:
        self._take(opening)
        if self.peek() == closing:
            self._take(closing)
            return
        while True:
            key = None
            if keyed:
                key = self.value()
                self._take(":")
            yield key
            if self.peek() != ",":
                break
            self._take(",")
        self._take(closing)

    def _take(self, char: str) -> None:
        if self.peek() != char:
            raise BrokenJson
        self._position += 1

    def _read_more(self, size: int) -> bool:
        piece = self._source.read(size)
        self._buffer = self._buffer[self._position :] + piece
        self._position = 0
        return bool(piece)


class Entry(NamedTuple):
    """One key of a chat; every message arrives as an entry of its own with the key `messages`."""

    chat: int
    key: str
    value: Any


def read_entries(source: TextIO) -> Iterator[Entry]:
    """Everything the file says about its chats: one chat (number 0) or a whole account (1, 2, …)."""
    stream = JsonStream(source)
    if stream.peek() != "{":
        raise BrokenJson
    number = 0
    for key in stream.members():
        if key not in ("chats", "left_chats"):
            yield from _entries_of(stream, 0, key)
            continue
        for part in stream.members():
            if part != "list":
                stream.value()
                continue
            for _ in stream.items():
                number += 1
                for name in stream.members():
                    yield from _entries_of(stream, number, name)


def _entries_of(stream: JsonStream, chat: int, key: str) -> Iterator[Entry]:
    if key == "messages" and stream.peek() == "[":
        for _ in stream.items():
            yield Entry(chat, key, stream.value())
    else:
        yield Entry(chat, key, stream.value())


def is_export(path: Path) -> bool:
    """Does the file look like a Telegram export? HTML exports count too: their import then explains to the
    user which format to choose instead."""
    if zipfile.is_zipfile(path):
        with _readable(), zipfile.ZipFile(path) as archive:
            return any(name.rsplit("/", 1)[-1] in (RESULT_NAME, HTML_NAME) for name in archive.namelist())
    with path.open("rb") as source:
        head = source.read(READ_SIZE).removeprefix(codecs.BOM_UTF8).lstrip()
    return (head.startswith(b"{") and b'"messages"' in head) or (
        head.startswith(b"<") and HTML_TITLE in head[:4096]
    )


def document_names(path: Path) -> list[str | None]:
    """JSON documents inside the uploaded file; `None` stands for the file itself.

    A ZIP may hold several exports, for example the folders of the channel and of the group.
    """
    if not zipfile.is_zipfile(path):
        return [None]
    with _readable(), zipfile.ZipFile(path) as archive:
        members = [info for info in archive.infolist() if not info.filename.startswith("__MACOSX/")]
    results = [info for info in members if info.filename.rsplit("/", 1)[-1] == RESULT_NAME]
    if not results:
        is_html = any(info.filename.endswith(".html") for info in members)
        raise ImportFailed("telegram_html" if is_html else "telegram_no_result")
    if any(info.flag_bits & ENCRYPTED for info in results):
        raise ImportFailed("file_has_password")
    # Files that people sent in the chat lie deeper, and one of them may have the same name.
    level = min(info.filename.count("/") for info in results)
    results = [info for info in results if info.filename.count("/") == level]
    if sum(info.file_size for info in results) > MAX_UNPACKED:
        raise ImportFailed("file_unpacks_too_large")
    return [info.filename for info in results]


@contextmanager
def open_document(path: Path, name: str | None) -> Iterator[TextIO]:
    """The text of one document; whatever is wrong with the file ends in an error the user can read."""
    with _readable():
        if name is None:
            with path.open(encoding="utf-8-sig") as source:
                yield _checked(source)
        else:
            with zipfile.ZipFile(path) as archive, archive.open(name) as member:
                yield _checked(io.TextIOWrapper(member, encoding="utf-8-sig"))


@contextmanager
def _readable() -> Iterator[None]:
    try:
        yield
    except (BrokenJson, UnicodeDecodeError, zipfile.BadZipFile, zlib.error, EOFError) as error:
        raise ImportFailed("telegram_broken") from error


def _checked(source: TextIO) -> TextIO:
    """Tell a frequent mistake, the export in HTML, from a damaged file."""
    start = source.read(1024).lstrip()
    source.seek(0)
    if start.startswith("<"):
        raise ImportFailed("telegram_html")
    return source


@dataclass(frozen=True, slots=True)
class Message:
    id: int
    at: datetime
    # Telegram also moves this moment when somebody reacts, not only when the text is edited.
    edited_at: datetime | None
    sender: str | None
    sender_id: str
    signature: str | None
    text: str
    # What a message without text is: `service`, `poll`, `media` or `empty`.
    blank: str | None
    reply_to: tuple[str, int] | None  # chat id (empty: the same chat) and message id
    is_forward: bool
    is_copy: bool  # made by Telegram itself from a post of the linked channel
    reactions: tuple[Reaction, ...]


def bare_id(raw: Any) -> str:
    """Chat id without the prefixes used by different tools: `channel123`, `-100123` and 123 are one chat."""
    digits = re.sub(r"\D", "", str(raw))
    return digits.removeprefix("100") if str(raw).startswith("-100") else digits


def read_message(raw: Any) -> Message:
    """Check and simplify one element of the `messages` array."""
    if not isinstance(raw, dict):
        raise BadMessage("message")
    if raw.get("type") == "unsupported":
        raise UnsupportedMessage("type")
    number = raw.get("id")  # negative in the history that a supergroup took over from an ordinary group
    if type(number) is not int or abs(number) > MAX_ID:
        raise BadMessage("id")
    zone = _computer_zone(raw)
    at = _moment(raw, "date", zone)
    if at is None:
        raise BadMessage("date")
    text = _plain_text(raw)
    sender, sender_id = _string(raw.get("from")), _peer(raw.get("from_id"))
    forwarded = _string(raw.get("forwarded_from"))
    saved_from = _string(raw.get("saved_from"))
    return Message(
        id=number,
        at=at,
        edited_at=_moment(raw, "edited", zone),
        sender=sender,
        sender_id=sender_id,
        signature=_string(raw.get("author")),
        text=text,
        blank=_blank_kind(raw, text),
        reply_to=_reply_target(raw),
        is_forward=bool(forwarded or raw.get("forwarded_from_id")),
        # Telegram Desktop recognises these copies in the same way: sent by a channel and "saved from" it.
        # Without `saved_from` a post that a channel forwards from itself is taken for a copy too.
        is_copy=sender_id.startswith("channel") and bool(saved_from or (forwarded and forwarded == sender)),
        reactions=tuple(_reactions(raw.get("reactions"), zone)),
    )


def _string(value: Any) -> str | None:
    return _HALF_CHARACTER.sub("", value).strip() or None if isinstance(value, str) else None


def _peer(value: Any) -> str:
    """An id such as `user123` or `channel123`; empty when there is none."""
    return str(value) if _PEER.fullmatch(str(value)) else ""


def _computer_zone(raw: dict[str, Any]) -> tzinfo:
    """Time zone of the exporting computer.

    `date` is its local time without an offset, `date_unixtime` is exact, so the difference is the offset.
    The dates of reactions exist only in the local form and need it. Without both: Tashkent.
    """
    try:
        local = datetime.fromisoformat(raw["date"])
        exact = datetime.fromtimestamp(int(raw["date_unixtime"]), UTC)
        offset = local.replace(tzinfo=UTC) - exact
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return TASHKENT
    return timezone(offset) if abs(offset) <= MAX_UTC_OFFSET else TASHKENT


def _moment(raw: dict[str, Any], key: str, zone: tzinfo) -> datetime | None:
    """`<key>_unixtime` when present, otherwise the local time in `<key>`."""
    try:
        if exact := raw.get(f"{key}_unixtime"):
            return datetime.fromtimestamp(int(exact), UTC)
        local = datetime.fromisoformat(raw[key])
        return (local if local.tzinfo else local.replace(tzinfo=zone)).astimezone(UTC)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None


def _plain_text(raw: dict[str, Any]) -> str:
    """Text without formatting. Messages with rich formatting have blocks in place of `text`."""
    text = _inline(raw.get("text"))
    if not text and isinstance(raw.get("rich_message"), dict):
        text = _blocks(raw["rich_message"].get("blocks"))
    return _string(text) or ""


def _inline(node: Any) -> str:
    """A string, a list of strings and formatted pieces, or one (possibly nested) formatted piece."""
    if isinstance(node, list):
        return "".join(map(_inline, node))
    if isinstance(node, dict):
        return _inline(node.get("text"))
    return node if isinstance(node, str) else ""


def _blocks(node: Any) -> str:
    """Rich blocks (paragraphs, lists, tables), each on its own line; table cells become "label: value"."""
    if isinstance(node, list):
        return "\n".join(filter(None, map(_blocks, node)))
    if not isinstance(node, dict):
        return ""
    if isinstance(node.get("cells"), list):
        return ": ".join(filter(None, map(_inline, node["cells"])))
    nested = (_blocks(node.get(key)) for key in ("block", "blocks", "items", "rows"))
    parts = (_inline(node.get("title")), _inline(node.get("text")), *nested, _inline(node.get("caption")))
    return "\n".join(filter(None, parts))


def _blank_kind(raw: dict[str, Any], text: str) -> str | None:
    if raw.get("type") == "service":
        return "service"
    if "poll" in raw:
        return "poll"
    if text:
        return None
    return "media" if any(key in raw for key in _MEDIA_KEYS) else "empty"


def _reply_target(raw: dict[str, Any]) -> tuple[str, int] | None:
    number = raw.get("reply_to_message_id")
    return (bare_id(raw.get("reply_to_peer_id") or ""), number) if isinstance(number, int) else None


def _reactions(raw: Any, zone: tzinfo) -> Iterator[Reaction]:
    """Reactions of a message, one per emoji. All custom emoji are one: the export does not describe them."""
    found: dict[str | None, Reaction] = {}
    for item in raw if isinstance(raw, list) else ():
        if not isinstance(item, dict):
            continue
        recent = item.get("recent")
        people = tuple(
            Reactor(_string(person.get("from")), peer, _moment(person, "date", zone))
            for person in (recent if isinstance(recent, list) else ())
            if isinstance(person, dict) and (peer := _peer(person.get("from_id")))
        )
        count = item["count"] if isinstance(item.get("count"), int) else 0
        is_paid = item.get("type") == "paid"
        if is_paid:
            count = min(count, 1)  # that of the stars, not of the people
        emoji = PAID if is_paid else _string(item.get("emoji"))
        emoji = emoji[:MAX_EMOJI] if emoji else None
        earlier = found.get(emoji, Reaction(emoji, 0))
        found[emoji] = Reaction(emoji, earlier.count + max(count, len(people)), (*earlier.people, *people))
    yield from found.values()
