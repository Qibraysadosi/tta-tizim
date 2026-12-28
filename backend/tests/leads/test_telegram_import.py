"""Import of Telegram Desktop exports: the channel and its discussion group become leads with a history."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from sintetik.catalog import OPERATORS
from sintetik.files import CHANNEL_ID as WORLD_CHANNEL
from sintetik.files import OPERATOR_IDS, write_telegram_channel, write_telegram_group
from sintetik.world import WorldConfig, build_world
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import ImportBatch, Lead, LeadEvent, Operator, Setting
from app.models.enums import EventKind, ImportKind, ImportStatus, LeadStatus, ParseState, SourceCode
from app.services.app_settings import load_settings
from app.services.dictionaries import load_dictionaries
from app.services.importers import telegram_export, telegram_reader
from app.services.importers.base import ImportContext, ImportFailed
from app.services.importers.registry import get_importer
from app.services.importers.telegram_reader import is_export
from tests.factories import make_course, make_district, make_operator, make_source
from tests.leads.exports import (
    AZIZA,
    CHANNEL_ID,
    GROUP_ID,
    SARDOR,
    SECOND,
    THE_CHANNEL,
    THE_GROUP,
    Channel,
    Chat,
    Group,
    Person,
    account,
    at,
    card,
    reaction,
    save,
    save_zip,
)

LEAD_1, LEAD_2 = f"tg:{CHANNEL_ID}:11", f"tg:{CHANNEL_ID}:12"
COPY_1, COPY_2 = f"tg:{GROUP_ID}:101", f"tg:{GROUP_ID}:102"
FIRST, OTHER = card("Dilnoza Karimova", 1), card("Jasur Aliyev", 2, "Vizaj")


@pytest.fixture(autouse=True)
def dictionaries(db: Session) -> None:
    for code in SourceCode:
        make_source(db, code)
    make_course(db, "Massaj")
    make_course(db, "Vizaj")
    make_district(db, "Yunusobod")
    make_operator(db, "Aziza Call", telegram_id=int(AZIZA.id.removeprefix("user")))
    make_operator(db, "Sardor Call", telegram_id=int(SARDOR.id.removeprefix("user")))
    db.commit()


def run(db: Session, path: Path, **options: Any) -> ImportContext:
    """One import from the upload to the finished batch, as importers/service.py does it."""
    batch = ImportBatch(kind=ImportKind.TELEGRAM, file_name="result.json", sha256="0" * 64, options=options)
    db.add(batch)
    db.flush()
    ctx = ImportContext(db, batch, path, load_dictionaries(db), load_settings(db), options=options)
    get_importer(ImportKind.TELEGRAM).run(ctx)
    batch.summary = json.loads(json.dumps(ctx.report.summary))
    batch.status = ImportStatus.DONE
    db.commit()
    db.expire_all()
    return ctx


def rows(ctx: ImportContext) -> tuple[int, int, int, int]:
    report = ctx.report
    return report.new, report.updated, report.skipped, report.failed


def leads(db: Session) -> dict[str, Lead]:
    return {lead.external_id: lead for lead in db.scalars(select(Lead).order_by(Lead.id))}


def copies(db: Session) -> dict[str, str | None]:
    """Which message of the group belongs to which lead."""
    return {key: lead.thread_external_id for key, lead in leads(db).items()}


def forget_everything(db: Session) -> None:
    db.execute(delete(Lead))
    db.execute(delete(ImportBatch))
    db.commit()


def history(db: Session) -> list[tuple[str, str, str | None, float]]:
    """(lead, emoji or text, operator, minutes after the first lead) in the order of time; no removed ones."""
    events = db.scalars(select(LeadEvent).where(LeadEvent.removed_at.is_(None)))
    found = [
        (
            event.lead.external_id,
            event.emoji or event.text or "?",
            event.operator.display_name.removesuffix(" Call") if event.operator else None,
            (event.occurred_at - at(0)) / timedelta(minutes=1),
        )
        for event in events
    ]
    return sorted(found, key=lambda row: (row[3], row[0], row[1]))


def everything(db: Session) -> list[Any]:
    """The whole result without ids of rows and batches, to compare two ways that must end the same."""
    events = db.scalars(select(LeadEvent).order_by(LeadEvent.external_id))
    return [
        [
            (key, lead.thread_external_id, lead.received_at, lead.raw_text, [p.e164 for p in lead.phones])
            for key, lead in sorted(leads(db).items())
        ],
        [
            (
                e.external_id,
                e.lead.external_id,
                e.text,
                e.status_code,
                e.operator_id,
                e.occurred_at,
                e.removed_at,
            )
            for e in events
        ],
    ]


def small_channel() -> Channel:
    return Channel().service(1, -60, "create_channel").post(11, 0, FIRST).post(12, 5, OTHER)


def small_group() -> Group:
    group = Group()
    group.copy(101, SECOND, FIRST, reactions=[reaction("🆒", (AZIZA, 30)), reaction("👍", (SARDOR, 90))])
    group.copy(102, 5 + SECOND, OTHER)
    group.reply(103, 101, 31, "ko'tarmadi")
    group.reply(104, 102, 40, "ertaga keladi", by=SARDOR)
    group.add(105, 50, "Hammaga salom", by=AZIZA)
    return group


# --- the usual way --------------------------------------------------------------------------------------


def test_channel_then_group(db: Session, tmp_path: Path) -> None:
    first = run(db, save(tmp_path, small_channel()))
    assert rows(first) == (2, 0, 1, 0)
    assert first.report.summary == {
        "chats": [
            {
                "id": str(CHANNEL_ID),
                "name": "TA lidlar",
                "type": "private_channel",
                "messages": 3,
                "last_at": at(5).isoformat(),
                "is_older": False,
            }
        ],
        "cards": {"ok": 2},
        "leads": {"new": 2},
        "comments": {},
        "reactions": {},
        "skipped": {"service": 1},
        "unknown_emoji": {},
    }
    lead = leads(db)[LEAD_1]
    assert (lead.full_name, lead.age, lead.parse_state) == ("Karimova Dilnoza", 24, ParseState.OK)
    assert (lead.received_at, lead.raw_text, lead.source.code) == (at(0), FIRST, SourceCode.META_FORM)
    assert lead.course is not None
    assert lead.course.name == "Massaj"
    assert lead.thread_external_id is None

    second = run(db, save(tmp_path, small_group()))
    assert rows(second) == (2, 2, 1, 0)
    assert second.report.summary["leads"] == {"updated": 2}
    assert second.report.summary["comments"] == {"new": 2}
    assert second.report.summary["reactions"] == {"added": 2}
    assert second.report.summary["skipped"] == {"chat": 1}
    assert copies(db) == {LEAD_1: COPY_1, LEAD_2: COPY_2}
    assert leads(db)[LEAD_1].received_at == at(0)
    assert history(db) == [
        (LEAD_1, "🆒", "Aziza", 30),
        (LEAD_1, "ko'tarmadi", "Aziza", 31),
        (LEAD_2, "ertaga keladi", "Sardor", 40),
        (LEAD_1, "👍", "Sardor", 90),
    ]
    assert second.touched_leads == {lead.id for lead in leads(db).values()}
    assert {lead.import_batch_id for lead in leads(db).values()} == {second.batch.id}


def test_every_order_gives_the_same_result(db: Session, tmp_path: Path) -> None:
    """Channel posts carry nameless reactions; the people who comment are only in the group."""
    channel = Channel()
    nameless = [reaction("👍", count=1), reaction("🤝", count=1)]  # 👍 has a name in the group
    channel.post(11, 0, FIRST, reactions=nameless, **channel.edited(35))
    channel.post(12, 5, OTHER, reactions=[reaction("👎", count=1)])
    results = []
    for files in (
        (channel, small_group()),
        (small_group(), channel),
        (small_group(), channel, small_group()),
    ):
        for file in files:
            run(db, save(tmp_path, file))
        results.append(everything(db))
        assert history(db) == [
            (LEAD_1, "🆒", "Aziza", 30),
            (LEAD_1, "ko'tarmadi", "Aziza", 31),
            (LEAD_1, "🤝", "Aziza", 35),
            (LEAD_2, "ertaga keladi", "Sardor", 40),
            (LEAD_2, "👎", "Sardor", 40),
            (LEAD_1, "👍", "Sardor", 90),
        ]
        forget_everything(db)
    assert results[0] == results[1] == results[2]


def test_group_alone(db: Session, tmp_path: Path) -> None:
    ctx = run(db, save(tmp_path, small_group()))
    assert rows(ctx) == (4, 0, 1, 0)
    lead = leads(db)[COPY_1]
    assert (lead.external_id, lead.thread_external_id, lead.received_at) == (
        COPY_1,
        COPY_1,
        at(SECOND),
    )
    assert len(history(db)) == 4


def test_same_files_again_change_nothing(db: Session, tmp_path: Path) -> None:
    files = [save(tmp_path, small_channel(), "kanal"), save(tmp_path, small_group(), "guruh")]
    for file in files:
        run(db, file)
    before = everything(db)
    for file, skipped in zip(
        files, ({"unchanged": 2, "service": 1}, {"unchanged": 4, "chat": 1}), strict=True
    ):
        again = run(db, file)
        assert again.report.summary["skipped"] == skipped
        assert rows(again)[:2] == (0, 0)
        assert again.touched_leads == set()
    assert everything(db) == before


# --- files that cannot be imported ----------------------------------------------------------------------

HTML = "<!DOCTYPE html>\n<html><head><title>Exported Data</title></head><body>Ism: Lola</body></html>"


def failure(db: Session, path: Path, **options: Any) -> str:
    with pytest.raises(ImportFailed) as error:
        run(db, path, **options)
    db.rollback()
    assert leads(db) == {}
    return error.value.code


@pytest.mark.parametrize(
    ("content", "code"),
    [
        ("", "telegram_broken"),
        ("oddiy matn", "telegram_broken"),
        ("[1, 2]", "telegram_broken"),
        (b"\xff\xfe\x00{}", "telegram_broken"),
        ('{"chats": 5}', "telegram_broken"),
        ('{"name": "x", "messages": []}', "telegram_not_export"),
        ('{"natija": {"messages": []}}', "telegram_not_export"),
        (HTML, "telegram_html"),
        (Channel(), "telegram_no_cards"),
        (Chat(5, "Lola", "personal_chat").add(1, 0, FIRST, by=AZIZA), "telegram_private_chat"),
        (Channel().post(1, 0, "Hammaga salom!"), "telegram_no_cards"),
        (account(Chat(5, "Lola", "personal_chat").add(1, 0, FIRST, by=AZIZA)), "telegram_no_cards"),
    ],
)
def test_wrong_files(db: Session, tmp_path: Path, content: Any, code: str) -> None:
    assert failure(db, save(tmp_path, content)) == code


@pytest.mark.parametrize("cut", [0.3, 0.6, 0.99])
def test_file_that_ends_too_early(db: Session, tmp_path: Path, cut: float) -> None:
    whole = json.dumps(small_channel().as_json(), ensure_ascii=False)
    assert failure(db, save(tmp_path, whole[: int(len(whole) * cut)])) == "telegram_broken"


def test_archives_that_cannot_be_read(db: Session, tmp_path: Path) -> None:
    assert failure(db, save_zip(tmp_path, {"ChatExport/messages.html": HTML})) == "telegram_html"
    assert failure(db, save_zip(tmp_path, {"rasm.jpg": b"1"})) == "telegram_no_result"

    path = save_zip(tmp_path, [small_channel()])
    content = path.read_bytes()
    damaged = bytearray(content)
    damaged[60:90] = bytes(30)
    assert failure(db, save(tmp_path, bytes(damaged))) == "telegram_broken"
    # The flag of a password in both headers of the archive's only file.
    encrypted = bytearray(content)
    encrypted[6] |= 1
    encrypted[content.index(b"PK\x01\x02") + 8] |= 1
    assert failure(db, save(tmp_path, bytes(encrypted))) == "file_has_password"


def test_archive_that_unpacks_to_an_absurd_size(
    db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(telegram_reader, "MAX_UNPACKED", 100)
    assert failure(db, save_zip(tmp_path, [small_channel()])) == "file_unpacks_too_large"


def test_value_of_an_absurd_size(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(telegram_reader, "MAX_VALUE", 1000)
    monkeypatch.setattr(telegram_reader, "READ_SIZE", 100)
    assert failure(db, save(tmp_path, Channel().post(1, 0, "x" * 9000))) == "telegram_broken"


# --- several chats in one file --------------------------------------------------------------------------


def test_archive_with_both_folders(db: Session, tmp_path: Path) -> None:
    ctx = run(db, save_zip(tmp_path, [small_group(), small_channel()]))
    assert rows(ctx) == (4, 2, 2, 0)
    assert copies(db) == {LEAD_1: COPY_1, LEAD_2: COPY_2}


def test_archive_with_files_that_people_sent_in_the_chat(db: Session, tmp_path: Path) -> None:
    files: dict[str, Any] = {
        "__MACOSX/DataExport/result.json": "x",
        "DataExport/result.json": account(small_channel(), small_group()),
        "DataExport/chats/chat_1/files/result.json": "{}",
    }
    run(db, save_zip(tmp_path, files))
    assert copies(db) == {LEAD_1: COPY_1, LEAD_2: COPY_2}
    assert len(history(db)) == 4


def test_whole_account_brings_only_the_chats_about_leads(db: Session, tmp_path: Path) -> None:
    advert = "Bepul kurslar! Manzil: Yunusobod. Telefon: 00 555 55 55"
    news = Channel(id=77, name="Yangiliklar", type="public_channel")
    news.post(1, 0, advert).post(2, 1, "Ob-havo").post(3, 2, "Bugungi yangiliklar")
    talk = Group(id=78, name="Do'stlar").add(1, 0, FIRST, by=AZIZA)
    private = Chat(79, "Lola", "personal_chat").add(1, 0, FIRST, by=AZIZA)
    bot = Chat(80, "Bot", "bot_chat").add(1, 0, FIRST, by=AZIZA)
    ctx = run(db, save(tmp_path, account(private, news, small_group(), talk, small_channel(), bot)))
    assert [chat["id"] for chat in ctx.report.summary["chats"]] == [str(GROUP_ID), str(CHANNEL_ID)]
    assert set(leads(db)) == {LEAD_1, LEAD_2}
    assert ctx.report.total == 8


# --- what changes between two exports -------------------------------------------------------------------


def test_edited_card(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    channel = Channel().post(11, 0, card("Dilnoza Karimova", 3), **Channel().edited(60)).post(12, 5, OTHER)
    ctx = run(db, save(tmp_path, channel))
    assert rows(ctx) == (0, 1, 1, 0)
    lead = leads(db)[LEAD_1]
    assert [p.e164 for p in lead.phones] == ["+998000030000"]
    assert ctx.touched_leads == {lead.id}


def test_card_edited_between_the_two_exports(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    group = Group().copy(101, SECOND, card("Dilnoza Karimova", 3), **Group().edited(60))
    group.copy(102, 5 + SECOND, OTHER)
    run(db, save(tmp_path, group))
    assert copies(db) == {LEAD_1: COPY_1, LEAD_2: COPY_2}
    assert leads(db)[LEAD_1].phones[0].e164 == "+998000030000"


def test_reaction_changed_between_two_exports(db: Session, tmp_path: Path) -> None:
    def group(*reactions: Any) -> Path:
        copy = Group().copy(101, SECOND, FIRST, reactions=list(reactions))
        return save(tmp_path, copy.reply(103, 101, 200, "?"))

    run(db, group(reaction("🆒", (AZIZA, 30))))
    changed = (reaction("👍", (AZIZA, 95)), reaction("🔥", (SARDOR, 96)), reaction(None, (SARDOR, 97)))
    ctx = run(db, group(*changed))
    assert rows(ctx) == (0, 1, 1, 0)
    assert ctx.report.summary["reactions"] == {"added": 3, "removed": 1}
    assert ctx.report.summary["unknown_emoji"] == {"🔥": 1, "custom": 1}
    stored = db.scalars(select(LeadEvent).where(LeadEvent.kind == EventKind.REACTION))
    events = {event.external_id.split(":r:")[1]: event for event in stored}
    assert {key: (e.emoji, e.status_code, e.removed_at) for key, e in events.items()} == {
        "🆒:7000000001": ("🆒", LeadStatus.KOTARMADI, at(200)),
        "👍:7000000001": ("👍", LeadStatus.KELADI, None),
        "🔥:7000000002": ("🔥", None, None),
        "custom:7000000002": (None, None, None),
    }
    # All reactions are gone, then the first one is back.
    run(db, save(tmp_path, Group().copy(101, SECOND, FIRST).reply(103, 101, 200, "?")))
    assert history(db) == [(COPY_1, "?", "Aziza", 200)]
    run(db, group(reaction("🆒", (AZIZA, 30))))
    assert history(db) == [(COPY_1, "🆒", "Aziza", 30), (COPY_1, "?", "Aziza", 200)]


def test_older_export_after_a_newer_one(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    run(db, save(tmp_path, small_group()))
    before = everything(db)
    old = Group().copy(100, -200, card("Eski Mijoz", 9), reactions=[reaction("👎", (AZIZA, -190))])
    old.copy(101, SECOND, card("Boshqa Ism", 8), reactions=[reaction("👎", (AZIZA, 10))])
    old.reply(103, 101, 20, "eski izoh")
    ctx = run(db, save(tmp_path, old))
    assert ctx.report.summary["chats"][0]["is_older"] is True
    assert rows(ctx) == (1, 0, 2, 0)
    assert history(db)[0] == (f"tg:{GROUP_ID}:100", "👎", "Aziza", -190)
    after = everything(db)
    assert [row for row in after[0] if row in before[0]] == before[0]
    assert [row for row in after[1] if row in before[1]] == before[1]
    assert len(after[1]) == len(before[1]) + 1


def test_date_in_the_future_does_not_make_later_exports_old(db: Session, tmp_path: Path) -> None:
    broken = Channel().post(11, 0, FIRST).post(12, 5, OTHER, edited="2099-01-01T00:00:00")
    assert run(db, save(tmp_path, broken)).report.summary["chats"][0]["last_at"] < "2099"
    changed = Channel().post(11, 0, FIRST).post(12, 5, card("Lola", 4), edited="2099-01-01T00:00:00")
    assert rows(run(db, save(tmp_path, changed))) == (0, 1, 1, 0)


def test_export_of_the_last_days_only(db: Session, tmp_path: Path) -> None:
    """Comments answer posts and comments that came with an earlier import."""
    run(db, save(tmp_path, small_channel()))
    run(db, save(tmp_path, small_group()))
    recent = Group().reply(201, 101, 500, "yana qildim").reply(202, 104, 501, "rahmat")
    recent.reply(203, 202, 502, "ha").reply(204, 105, 503, "salom").reply(205, 99, 504, "o'chirilgan postga")
    ctx = run(db, save(tmp_path, recent))
    assert rows(ctx) == (3, 0, 2, 0)
    assert ctx.report.summary["skipped"] == {"no_lead": 2}
    assert [(row[0], row[1]) for row in history(db)[-3:]] == [
        (LEAD_1, "yana qildim"),
        (LEAD_2, "rahmat"),
        (LEAD_2, "ha"),
    ]


# --- threads and people ---------------------------------------------------------------------------------


def test_answers_to_answers_and_to_pictures(db: Session, tmp_path: Path) -> None:
    group = Group().copy(101, SECOND, FIRST)
    group.reply(102, 101, 10, "birinchi").reply(103, 102, 11, "ikkinchi", by=SARDOR)
    group.reply(104, 103, 12, "", photo="photos/1.jpg").reply(105, 104, 13, "uchinchi")
    group.reply(106, 101, 14, "Ism: Lola\nTel: 00 777 77 77")  # an answer is a comment, whatever it says
    group.reply(107, 101, 15, "o'z chatimiz", reply_to_peer_id=f"channel{GROUP_ID}")
    group.add(108, 16, "Kimdir bormi?", by=AZIZA).reply(109, 108, 17, "men bor")
    ctx = run(db, save(tmp_path, group))
    assert [row[1] for row in history(db)] == [
        "birinchi",
        "ikkinchi",
        "uchinchi",
        "Ism: Lola\nTel: 00 777 77 77",
        "o'z chatimiz",
    ]
    assert ctx.report.summary["skipped"] == {"chat": 2, "media": 1}
    assert set(leads(db)) == {COPY_1}


def test_answer_from_the_group_to_the_channel_post_itself(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    group = Group().reply(105, 11, 20, "kanaldagi postga", reply_to_peer_id=THE_CHANNEL.id)
    run(db, save(tmp_path, group))
    assert history(db) == [(LEAD_1, "kanaldagi postga", "Aziza", 20)]


def test_comments_without_a_person(db: Session, tmp_path: Path) -> None:
    group = Group().copy(101, SECOND, FIRST)
    group.reply(102, 101, 10, "anonim", by=THE_GROUP)
    group.reply(103, 101, 11, "imzoli", by=THE_GROUP, author="Navbatchi")
    group.reply(104, 101, 12, "kanal nomidan", by=THE_CHANNEL)
    group.reply(105, 101, 13, "o'chirilgan akkaunt", by=Person(None, "user7000000099"))
    run(db, save(tmp_path, group))
    comments = db.scalars(select(LeadEvent).order_by(LeadEvent.occurred_at))
    assert [(e.operator_id, e.raw_actor, e.raw_actor_id) for e in comments] == [
        (None, "TA lidlar muhokamasi", f"channel{GROUP_ID}"),
        (None, "Navbatchi", f"channel{GROUP_ID}"),
        (None, "TA lidlar", f"channel{CHANNEL_ID}"),
        (None, None, "7000000099"),
    ]


def test_nameless_reactions_get_the_author_of_the_nearest_comment(db: Session, tmp_path: Path) -> None:
    group = Group().copy(101, SECOND, FIRST, reactions=[reaction("👍", count=1)], **Group().edited(41))
    group.reply(102, 101, 5, "ko'tarmadi").reply(103, 101, 40, "keladi", by=SARDOR)
    group.copy(104, 50, OTHER, reactions=[reaction("👎", count=1)])
    run(db, save(tmp_path, group))
    query = select(LeadEvent).where(LeadEvent.kind == EventKind.REACTION).order_by(LeadEvent.id)
    known, unknown = db.scalars(query)
    assert (known.operator_inferred, known.time_estimated, known.occurred_at) == (True, True, at(41))
    assert (unknown.operator_inferred, unknown.time_estimated, unknown.occurred_at) == (False, True, at(50))
    assert unknown.operator is None
    assert (COPY_1, "👍", "Sardor", 41) in history(db)


# --- which messages are leads ---------------------------------------------------------------------------


def test_posts_that_are_no_cards(db: Session, tmp_path: Path) -> None:
    channel = Channel().post(1, 0, "Yangi guruhlar ochildi!").post(2, 1, "", photo="photos/1.jpg")
    channel.post(3, 2, "", poll={"question": "Qaysi kun?", "answers": []}).post(4, 3, "").service(5, 4)
    channel.post(
        6, 5, "Lola 00 123 45 67 ga yozing, u hozircha qayerda o'qishni hali aniq bilmas ekan, keyin aytadi"
    )
    channel.post(7, 6, "Tel: 00 333 33 33").post(8, 7, FIRST, reply_to_message_id=7)
    channel.post(9, 8, "u bilan gaplashdim", reply_to_message_id=7)
    ctx = run(db, save(tmp_path, channel))
    assert ctx.report.summary["cards"] == {"ok": 1, "partial": 1, "unrecognized": 1}
    assert ctx.report.summary["skipped"] == {"not_card": 1, "media": 1, "poll": 1, "empty": 1, "service": 1}
    states = {key.rsplit(":")[-1]: lead.parse_state for key, lead in leads(db).items()}
    assert states == {"6": ParseState.UNRECOGNIZED, "7": ParseState.PARTIAL, "8": ParseState.OK}
    unknown = leads(db)[f"tg:{CHANNEL_ID}:6"]
    assert (unknown.raw_text[:4], unknown.raw_name, unknown.phones) == ("Lola", "", [])
    assert [(row[0], row[1]) for row in history(db)] == [(f"tg:{CHANNEL_ID}:7", "u bilan gaplashdim")]


def test_kind_of_card_that_the_owner_has_taught(db: Session, tmp_path: Path) -> None:
    """Its fields are not understood yet, but its title is known now: somebody has to look at it."""
    path = save(tmp_path, Channel().post(11, 0, FIRST).post(12, 5, "Telemarketing\nbugun yana bir kishi"))
    run(db, path)
    assert list(leads(db)) == [LEAD_1]
    layout = {"name": "telemarketing", "source": "manual", "phrases": ["telemarketing"]}
    db.add(Setting(key="cards", value={"layouts": [layout]}))
    db.commit()
    run(db, path)
    found = leads(db)[LEAD_2]
    assert (found.parse_state, found.source.code) == (ParseState.UNRECOGNIZED, SourceCode.MANUAL)


def test_cards_typed_in_the_group(db: Session, tmp_path: Path) -> None:
    group = (
        Group().add(1, 0, FIRST, by=AZIZA, reactions=[reaction("👍", (SARDOR, 3))]).reply(2, 1, 5, "yozdim")
    )
    group.add(3, 6, OTHER, by=AZIZA, forwarded_from="TA lidlar", forwarded_from_id=THE_CHANNEL.id)
    group.add(4, 7, "Lola 00 123 45 67", by=AZIZA).add(5, 8, "Tel: 00 123 45 67", by=AZIZA)
    group.copy(6, 9, "Hammaga salom").reply(7, 6, 10, "va alaykum")
    ctx = run(db, save(tmp_path, group))
    typed = f"tg:{GROUP_ID}:1"
    assert copies(db) == {typed: None}
    assert history(db) == [(typed, "👍", "Sardor", 3), (typed, "yozdim", "Aziza", 5)]
    assert ctx.report.summary["skipped"] == {"chat": 4, "not_card": 1}


def test_same_form_sent_twice_stays_two_leads(db: Session, tmp_path: Path) -> None:
    channel = Channel().post(11, 0, FIRST).post(12, 0.5, FIRST)
    group = Group().copy(101, SECOND, FIRST).copy(102, 0.5 + SECOND, FIRST)
    for files in ((channel, group), (group, channel)):
        for file in files:
            run(db, save(tmp_path, file))
        assert copies(db) == {LEAD_1: COPY_1, LEAD_2: COPY_2}
        forget_everything(db)


def test_copies_of_another_channel_and_of_another_day_are_not_joined(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    other = Person("Boshqa kanal", "channel55")
    group = Group().add(101, 0, FIRST, by=other, saved_from=other.name).copy(102, 60, OTHER)
    assert run(db, save(tmp_path, group)).report.summary["leads"] == {"new": 2}
    assert set(leads(db)) == {LEAD_1, LEAD_2, COPY_1, COPY_2}


def test_source_option(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()), source="instagram_bot")
    assert {lead.source.code for lead in leads(db).values()} == {SourceCode.INSTAGRAM_BOT}
    with pytest.raises(ImportFailed, match="telegram_bad_source"):
        run(db, save(tmp_path, small_channel()), source="tiktok")


# --- details of the format ------------------------------------------------------------------------------


def test_partly_broken_messages(db: Session, tmp_path: Path) -> None:
    channel = Channel().post(11, 0, FIRST).post(12, 5, OTHER, reactions=["x", {"type": "emoji"}, 5])
    good, other = channel.messages
    channel.messages = [
        "matn",
        {**good, "id": "11"},
        {**good, "id": None},
        {**good, "id": 1 << 70},
        {key: value for key, value in good.items() if not key.startswith("date")},
        {**good, "date": "kecha", "date_unixtime": "kecha"},
        {**good, "text": ["Ism: Lola\n", 5, None, {"type": "phone", "text": "00 444 44 44"}], "id": 13},
        good,
        {**other, "edited_unixtime": "x", "edited": 5, "from_id": 7, "reply_to_message_id": "7"},
        {"id": 14, "type": "unsupported"},  # all that an outdated Telegram Desktop writes about news
    ]
    ctx = run(db, save(tmp_path, channel))
    assert rows(ctx) == (3, 0, 1, 6)
    assert ctx.report.summary["skipped"] == {"unsupported": 1}
    assert {error.params["chat"] for error in ctx.report.errors} == {"TA lidlar"}
    assert [(e.row, e.code, e.column) for e in ctx.report.errors] == [
        (1, "telegram_bad_message", "message"),
        (2, "telegram_bad_message", "id"),
        (3, "telegram_bad_message", "id"),
        (4, "telegram_bad_message", "id"),
        (5, "telegram_bad_message", "date"),
        (6, "telegram_bad_message", "date"),
    ]
    assert leads(db)[f"tg:{CHANNEL_ID}:13"].raw_text == "Ism: Lola\n00 444 44 44"


def test_file_where_no_message_is_readable(db: Session, tmp_path: Path) -> None:
    channel = Channel()
    channel.messages = ["x", "y"]
    ctx = run(db, save(tmp_path, channel))  # importers/service.py turns this into "all_rows_failed"
    assert rows(ctx) == (0, 0, 0, 2)


def test_formatted_text_and_damaged_characters(db: Session, tmp_path: Path) -> None:
    text = [
        {"type": "bold", "text": "Ism"},
        ": Dilnoza \ud83d Karimova\n",
        "Telefon raqami: ",
        {"type": "phone", "text": "00 001 00 00"},
    ]
    rich = {
        "rtl": False,
        "blocks": [
            {"type": "heading", "level": 1, "text": {"type": "plain", "text": "Yangi lid"}},
            {
                "type": "list",
                "items": [{"content": "text", "text": {"type": "plain", "text": "Kurs: Vizaj"}}],
            },
            {
                "type": "table",
                "rows": [
                    {"cells": [{"text": {"type": "bold", "text": "Ism"}}, {"text": "Lola"}]},
                    {"cells": [{"text": "Tel"}, {"text": {"type": "concat", "text": ["00 ", "002 00 00"]}}]},
                ],
            },
            {"type": "quote", "content": "blocks", "blocks": [{"type": "paragraph", "text": "Yosh: 20"}, 5]},
            {"type": "divider"},
        ],
    }
    channel = Channel().post(11, 0, text).post(12, 1, "", rich_message=rich)
    path = tmp_path / "yuklama"
    path.write_text(json.dumps(channel.as_json()), encoding="utf-8-sig")
    run(db, path)
    assert leads(db)[LEAD_1].raw_text == "Ism: Dilnoza  Karimova\nTelefon raqami: 00 001 00 00"
    assert leads(db)[LEAD_2].raw_text == "Yangi lid\nKurs: Vizaj\nIsm: Lola\nTel: 00 002 00 00\nYosh: 20"
    assert (leads(db)[LEAD_2].full_name, leads(db)[LEAD_2].age) == ("Lola", 20)


def test_reaction_time_from_a_computer_in_another_time_zone(db: Session, tmp_path: Path) -> None:
    moscow = timezone(timedelta(hours=3))
    group = Group(zone=moscow).copy(101, SECOND, FIRST, reactions=[reaction("👍", (AZIZA, 30), zone=moscow)])
    run(db, save(tmp_path, group))
    assert history(db) == [(COPY_1, "👍", "Aziza", 30)]


def test_old_export_without_exact_time_is_read_as_tashkent_time(db: Session, tmp_path: Path) -> None:
    channel = Channel().post(11, 0, FIRST)
    channel.messages[0] |= {"date": "2026-12-21T23:30:00"}
    del channel.messages[0]["date_unixtime"]
    group = Group().add(101, 0, FIRST, by=THE_CHANNEL, forwarded_from="TA lidlar")
    group.messages[0] |= {"date": "2026-12-21T23:30:01+05:00"}
    del group.messages[0]["date_unixtime"]
    for file in (channel, group):
        run(db, save(tmp_path, file))
    lead = leads(db)[LEAD_1]
    assert (lead.received_at.isoformat(), lead.received_day) == (
        "2026-12-21T18:30:00+00:00",
        date(2026, 12, 21),
    )
    assert lead.thread_external_id == COPY_1


def test_chat_id_with_the_prefix_of_bots(db: Session, tmp_path: Path) -> None:
    run(db, save(tmp_path, small_channel()))
    ctx = run(db, save(tmp_path, small_channel().as_json() | {"id": int(f"-100{CHANNEL_ID}")}))
    assert rows(ctx) == (0, 0, 3, 0)


def test_small_pieces_give_the_same_result(
    db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Neither the borders of the text pieces nor those of the message chunks may change anything."""
    files = [small_group(), small_channel()]
    for file in files:
        run(db, save(tmp_path, file))
    expected = everything(db)
    forget_everything(db)
    monkeypatch.setattr(telegram_reader, "READ_SIZE", 7)
    monkeypatch.setattr(telegram_export, "CHUNK", 1)
    for file in files:
        run(db, save(tmp_path, file))
    assert everything(db) == expected


def test_files_are_recognised(tmp_path: Path) -> None:
    assert is_export(save(tmp_path, small_channel()))
    assert is_export(save(tmp_path, "\ufeff" + json.dumps(small_channel().as_json())))
    assert is_export(save(tmp_path, HTML))
    assert is_export(save_zip(tmp_path, [small_channel()]))
    assert is_export(save_zip(tmp_path, {"ChatExport/messages.html": HTML}))
    assert not is_export(save_zip(tmp_path, {"xl/workbook.xml": "<x/>"}))
    assert not is_export(save(tmp_path, "№,F.I.Sh.\n1,Lola"))
    assert not is_export(save(tmp_path, "<html><body>jadval</body></html>"))


# --- a whole synthetic centre ---------------------------------------------------------------------------


def test_synthetic_world(db: Session, tmp_path: Path) -> None:
    """The demo files hold 60 days of an invented centre: every lead, comment and reaction must arrive."""
    world = build_world(WorldConfig(end=date(2026, 12, 21), days=60, leads=400, citizens=20, groups=1))
    for (name, username, *_), number in zip(OPERATORS, OPERATOR_IDS, strict=True):
        if not db.scalar(select(Operator).where(Operator.telegram_id == number)):
            db.add(Operator(display_name=name, telegram_username=username, telegram_id=number))
    cards = {f"tg:{WORLD_CHANNEL}:{lead.message_id}": lead for lead in world.leads if lead.person}
    comments = sum(bool(e.comment) for lead in world.leads for e in lead.events)
    standing = Counter({key: len({e.operator for e in lead.events}) for key, lead in cards.items()})
    others = len(world.leads) - len(cards)

    channel = run(db, write_telegram_channel(world, tmp_path / "kanal.json"))
    assert rows(channel) == (len(cards), 0, others + 1, 0)
    group = run(db, write_telegram_group(world, tmp_path / "guruh.json"))
    assert rows(group) == (comments, len(cards), others, 0)

    saved = leads(db)
    assert saved.keys() == cards.keys()
    assert all(lead.thread_external_id for lead in saved.values())
    assert {lead.parse_state for lead in saved.values()} == {ParseState.OK}
    for key, lead in cards.items():
        assert saved[key].received_at == lead.at
        last = {event.operator: event.status for event in lead.events}
        stored = Counter(e.status_code for e in saved[key].events if e.kind == EventKind.REACTION)
        assert stored == Counter(last.values())
    assert len(history(db)) == comments + standing.total()
