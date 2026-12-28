"""Simulation of an invented training centre: leads, calls, vouchers, groups, attendance and adverts.

The same seed and end date always give the same world, so demos and tests are reproducible.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sintetik.catalog import (
    COMMENTS,
    COURSES,
    DISTRICTS,
    NOT_CARDS,
    OPERATORS,
    OTHER_INSTITUTIONS,
    OUR_NAME,
    UNREADABLE,
)
from sintetik.people import PeopleFactory, Person, broken_phone, messy_name, messy_phone

TZ = ZoneInfo("Asia/Tashkent")
OPEN, CLOSE = time(9), time(18)
LESSON_HOURS = 4
LESSONS_OVER = time(14)
GROUP_HOURS = 120
SOURCES = (("meta_form", 70), ("site", 16), ("instagram", 11), ("manual", 3))
HOUR_WEIGHTS = (2, 1, 1, 0.5, 0.5, 1, 2, 4, 6, 8, 9, 9, 8, 8, 8, 8, 8, 9, 10, 12, 13, 12, 9, 5)
WEEKDAY_WEIGHTS = (1.1, 1.05, 1.0, 1.0, 0.95, 0.9, 1.0)
FAR_REGIONS = ("Samarqand", "Farg'ona viloyati", "Buxoro", "Андижан", "Jizzax viloyati")
UNKNOWN_PLACES = ("uyim yaqinida", "metro oldi", "shahar")
UNKNOWN_COURSES = ("ingliz tili", "hali bilmayman", "farqi yo'q")


@dataclass(frozen=True, slots=True)
class WorldConfig:
    end: date
    seed: int = 2026
    days: int = 184
    leads: int = 8000
    citizens: int = 1500
    groups: int = 40
    now: time = time(15, 30)  # of the last day: what is later has not happened yet
    # Cards that nobody can read and rows that an import must refuse (TZ 4.13): the demo and the sample files
    # have them, tests of a single importer do without.
    has_mistakes: bool = False

    @property
    def start(self) -> date:
        return self.end - timedelta(days=self.days - 1)

    @property
    def last_lesson_day(self) -> date:
        return self.end if self.now >= LESSONS_OVER else self.end - timedelta(days=1)


@dataclass(slots=True)
class CallEvent:
    at: datetime
    operator: int
    status: str | None  # set for a reaction
    comment: str | None


@dataclass(slots=True)
class SyntheticLead:
    message_id: int
    at: datetime
    person: Person | None  # None for posts that are not lead cards, or that cannot be read
    source: str
    text: str
    course: int | None = None
    events: list[CallEvent] = field(default_factory=list)

    @property
    def final_status(self) -> str | None:
        return next((e.status for e in reversed(self.events) if e.status), None)


@dataclass(slots=True)
class SyntheticGroup:
    code: str
    course: int
    start: date
    lesson_days: list[date]
    members: list[SyntheticCitizen] = field(default_factory=list)

    def held_days(self, today: date) -> list[date]:
        return [day for day in self.lesson_days if day <= today]


@dataclass(slots=True)
class SyntheticCitizen:
    application_no: str
    person: Person
    course: int
    institution: str
    added_on: date
    voucher_on: date | None
    status: str = ""
    phone: str | None = None
    diligence: float = 0.9
    group: SyntheticGroup | None = None
    attendance: dict[date, int] = field(default_factory=dict)

    @property
    def is_ours(self) -> bool:
        return self.institution == OUR_NAME


@dataclass(frozen=True, slots=True)
class AdRow:
    day: date
    campaign: str
    ad_set: str
    ad: str
    spend: float
    impressions: int
    clicks: int
    leads: int


@dataclass(slots=True)
class World:
    config: WorldConfig
    leads: list[SyntheticLead]
    citizens: list[SyntheticCitizen]
    groups: list[SyntheticGroup]
    ads: list[AdRow]


def build_world(config: WorldConfig) -> World:
    rng = random.Random(config.seed)
    people = PeopleFactory(rng, [d.weight for d in DISTRICTS])
    leads = _build_leads(config, rng, people)
    citizens = _build_citizens(config, rng, people, leads)
    groups = _build_groups(config, rng, citizens)
    _hold_lessons(config, rng, groups)
    _set_statuses(config, rng, citizens)
    ads = _build_ads(rng, leads)
    if config.has_mistakes:
        _add_unreadable(config, leads)
    return World(config, leads, citizens, groups, ads)


# --- leads ------------------------------------------------------------------------------------------


def _daily_counts(config: WorldConfig, rng: random.Random) -> list[int]:
    """Split the requested number of leads over the days: weekly rhythm, slow growth, noisy campaigns."""
    weights = []
    boost = 1.0
    for offset in range(config.days):
        if offset % 14 == 0:
            boost = rng.uniform(0.7, 1.4)
        weekday = (config.start + timedelta(days=offset)).weekday()
        weights.append(
            boost * WEEKDAY_WEIGHTS[weekday] * (0.8 + 0.5 * offset / config.days) * rng.uniform(0.8, 1.2)
        )
    total = sum(weights)
    counts = [int(config.leads * w / total) for w in weights]
    for index in rng.sample(range(config.days), min(config.leads - sum(counts), config.days)):
        counts[index] += 1
    return counts


def _build_leads(config: WorldConfig, rng: random.Random, people: PeopleFactory) -> list[SyntheticLead]:
    leads: list[SyntheticLead] = []
    recent: list[Person] = []
    now = datetime.combine(config.end, config.now, tzinfo=TZ)
    message_id = 100
    for offset, amount in enumerate(_daily_counts(config, rng)):
        day = config.start + timedelta(days=offset)
        moments = sorted(
            datetime.combine(
                day,
                time(rng.choices(range(24), HOUR_WEIGHTS)[0], rng.randrange(60), rng.randrange(60)),
                tzinfo=TZ,
            )
            for _ in range(amount)
        )
        for at in moments:
            message_id += rng.randint(1, 3)
            if rng.random() < 0.008:
                leads.append(SyntheticLead(message_id, at, None, "chat", rng.choice(NOT_CARDS)))
                message_id += 1
            repeat = bool(recent) and rng.random() < 0.08
            person = rng.choice(recent[-1500:]) if repeat else people.person()
            if not repeat:
                recent.append(person)
            lead = _write_lead(rng, message_id, at, person)
            if at <= now:
                _call(rng, lead, now)
                leads.append(lead)
    return leads


def _write_lead(rng: random.Random, message_id: int, at: datetime, person: Person) -> SyntheticLead:
    source = rng.choices([s for s, _ in SOURCES], [w for _, w in SOURCES])[0]
    course = rng.choices(range(len(COURSES)), [c.weight for c in COURSES])[0]
    if course not in person.courses:
        person.courses.append(course)
    course_text = rng.choice(COURSES[course].spellings)
    if rng.random() < 0.08:
        second = rng.choice([c for i, c in enumerate(COURSES) if i != course])
        course_text = f"{course_text}, {rng.choice(second.spellings)}"
    known_course: int | None = course
    if rng.random() < 0.02:
        course_text, known_course = rng.choice(UNKNOWN_COURSES), None
    district_text = rng.choice(DISTRICTS[person.district].spellings)
    if rng.random() < 0.04:
        district_text = rng.choice(FAR_REGIONS if rng.random() < 0.7 else UNKNOWN_PLACES)
    phone = messy_phone(rng, person.phone) if rng.random() > 0.025 else broken_phone(rng, person.phone)
    extra = messy_phone(rng, person.extra_phone) if person.extra_phone else None
    text = _card(rng, source, messy_name(rng, person), phone, extra, person, district_text, course_text)
    return SyntheticLead(message_id, at, person, source, text, known_course)


def _card(
    rng: random.Random,
    source: str,
    name: str,
    phone: str,
    extra: str | None,
    person: Person,
    district: str,
    course: str,
) -> str:
    """The card as it appears in the channel; every source has its own layout."""
    if source == "meta_form":
        phones = f"{phone}, {extra}" if extra else phone
        lines = [
            f"Ism: {name}",
            f"Telefon raqami: {phones}",
            f"Yoshi: {person.age}",
            f"tumani: {district}",
            f"kurs: {course}",
        ]
        if rng.random() < 0.03:
            lines.pop(rng.randrange(2, 5))
        return "\n".join(lines)
    if source == "site":
        lines = [
            "YANGI ARIZA",
            f"Ismi: {name}",
            f"Yoshi: {person.age}",
            f"Raqami: {phone}",
            f"Tuman: {district}",
        ]
        lines.append(f"Tanlagan kursi: {course}")
        if extra:
            lines.append(f"Qo'shimcha aloqa: {person.first.upper()} | p:{extra}")
        return ("🆕 " if rng.random() < 0.5 else "") + "\n".join(lines)
    if source == "instagram":
        return f"📩 Instagram\n👤 {name}\n📞 {phone}\n📚 {course}\n📍 {district}, {person.age} yosh"
    return f"{name}, {phone}, {district}, {course}"


def _add_unreadable(config: WorldConfig, leads: list[SyntheticLead]) -> None:
    """Between the cards: what a bot has posted when it failed, and notes in free words. They are about leads,
    so the panel puts them on the list of cards that a person has to look at."""
    rng = random.Random(config.seed + 3)
    free = [i for i, lead in enumerate(leads[:-1]) if leads[i + 1].message_id > lead.message_id + 1]
    chosen = rng.sample(free, min(max(2, config.leads // 100), len(free)))
    for index in sorted(chosen, reverse=True):
        before, after = leads[index], leads[index + 1]
        text = rng.choice(UNREADABLE).format(phone=messy_phone(rng, f"00{rng.randrange(10_000_000):07d}"))
        at = before.at + timedelta(seconds=(after.at - before.at) // timedelta(seconds=2))
        leads.insert(index + 1, SyntheticLead(before.message_id + 1, at, None, "unreadable", text))


# --- calls ------------------------------------------------------------------------------------------


def _next_work_moment(at: datetime) -> datetime:
    """The same moment if the call centre is open, otherwise the next opening."""
    while True:
        if at.weekday() < 6:
            if at.time() < OPEN:
                return datetime.combine(at.date(), OPEN, tzinfo=TZ)
            if at.time() < CLOSE:
                return at
        at = datetime.combine(at.date() + timedelta(days=1), OPEN, tzinfo=TZ)


def _after(at: datetime, minutes: float) -> datetime:
    """`minutes` of working time later."""
    at = _next_work_moment(at)
    while True:
        left = (datetime.combine(at.date(), CLOSE, tzinfo=TZ) - at).total_seconds() / 60
        if minutes < left:
            return at + timedelta(minutes=minutes)
        minutes -= left
        at = _next_work_moment(datetime.combine(at.date(), CLOSE, tzinfo=TZ))


def _call(rng: random.Random, lead: SyntheticLead, now: datetime) -> None:
    """Simulate the operator's attempts to reach the person."""
    if rng.random() < 0.035:
        return
    operator = rng.choices(range(len(OPERATORS)), [o[2] for o in OPERATORS])[0]
    at = _after(lead.at, rng.lognormvariate(math.log(OPERATORS[operator][4]), 0.9))
    for attempt in range(4):
        if at > now:
            return
        talent = OPERATORS[operator][3]
        reached = rng.random() < (0.62 if attempt == 0 else 0.5)
        if reached:
            weights = (talent, 0.30, 0.20, 0.05 if attempt == 0 else 0.02)
            status = rng.choices(("keladi", "rad_etdi", "oylayapti", "raqam_yoq"), weights)[0]
        else:
            status = "kotarmadi"
        comment = rng.choice(COMMENTS[status]) if rng.random() < 0.6 else None
        lead.events.append(CallEvent(at.replace(microsecond=0), operator, status, comment))
        if reached or rng.random() < 0.25:
            return
        if rng.random() < 0.2:
            operator = rng.choices(range(len(OPERATORS)), [o[2] for o in OPERATORS])[0]
        at = _after(at, rng.choice((180, 240, 540, 600)))


# --- voucher system ---------------------------------------------------------------------------------


def _build_citizens(
    config: WorldConfig, rng: random.Random, people: PeopleFactory, leads: list[SyntheticLead]
) -> list[SyntheticCitizen]:
    """People who really came (mostly from leads), walk-ins, and citizens of other institutions."""
    ours = int(config.citizens * 0.91)
    chance = {"keladi": 0.75, "oylayapti": 0.12, "kotarmadi": 0.03, None: 0.02}
    came: dict[int, tuple[Person, int, date]] = {}
    for lead in leads:
        if lead.person is None or lead.course is None or lead.person.id in came:
            continue
        if rng.random() < chance.get(lead.final_status, 0.0):
            last = lead.events[-1].at if lead.events else lead.at
            came[lead.person.id] = (lead.person, lead.course, last.date() + timedelta(days=rng.randint(1, 8)))
    arrivals = [entry for entry in came.values() if entry[2] <= config.end]
    rng.shuffle(arrivals)
    arrivals = arrivals[: int(ours * 0.88)]
    while len(arrivals) < ours:
        course = rng.choices(range(len(COURSES)), [c.weight for c in COURSES])[0]
        day = config.start + timedelta(days=rng.randrange(-20, config.days))
        arrivals.append((people.person(), course, day))
    rows = [(*entry, OUR_NAME) for entry in arrivals]
    for _ in range(config.citizens - ours):
        course = rng.randrange(len(COURSES))
        day = config.start + timedelta(days=rng.randrange(config.days))
        rows.append((people.person(), course, day, rng.choice(OTHER_INSTITUTIONS)))
    rows.sort(key=lambda row: row[2])
    return [
        _apply(config, rng, number, person, course, day, institution)
        for number, (person, course, day, institution) in enumerate(rows, 1)
    ]


def _apply(
    config: WorldConfig,
    rng: random.Random,
    number: int,
    person: Person,
    course: int,
    day: date,
    institution: str,
) -> SyntheticCitizen:
    issued = day + timedelta(days=rng.randint(2, 14))
    has_voucher = rng.random() < 0.93 and issued <= config.end
    roll = rng.random()
    phone = person.phone if roll < 0.75 else person.extra_phone or f"00{rng.randrange(10_000_000):07d}"
    grade = rng.random()
    diligence = (
        rng.uniform(0.8, 1)
        if grade < 0.8
        else rng.uniform(0.45, 0.7)
        if grade < 0.92
        else rng.uniform(0.15, 0.45)
    )
    return SyntheticCitizen(
        application_no=f"S-{number:05d}",
        person=person,
        course=course,
        institution=institution,
        added_on=day,
        voucher_on=issued if has_voucher else None,
        phone=phone if roll < 0.9 else None,
        diligence=diligence,
    )


def _build_groups(
    config: WorldConfig, rng: random.Random, citizens: list[SyntheticCitizen]
) -> list[SyntheticGroup]:
    """Fill groups per course in the order vouchers were issued."""
    waiting: defaultdict[int, list[SyntheticCitizen]] = defaultdict(list)
    ready = sorted(
        (c for c in citizens if c.is_ours and c.voucher_on), key=lambda c: c.voucher_on or config.end
    )
    # Every course keeps an unfinished queue, hence a slightly smaller size than a plain division gives.
    size = max(8, round(len(ready) / (config.groups + 0.75 * len(COURSES))))
    groups: list[SyntheticGroup] = []
    for citizen in ready:
        queue = waiting[citizen.course]
        queue.append(citizen)
        if len(queue) < size or len(groups) >= config.groups:
            continue
        start = (citizen.voucher_on or config.end) + timedelta(days=rng.randint(2, 6))
        if start > config.end:
            continue
        number = sum(g.course == citizen.course for g in groups) + 1
        group = SyntheticGroup(
            f"{COURSES[citizen.course].name[:3].upper()}-{number:02d}",
            citizen.course,
            start,
            _schedule(start),
        )
        for member in queue:
            member.group = group
        group.members = list(queue)
        groups.append(group)
        queue.clear()
    return groups


def _schedule(start: date) -> list[date]:
    """Lessons on weekdays, four hours a day before `LESSONS_OVER`, exactly 120 hours in total."""
    days: list[date] = []
    day = start
    while len(days) * LESSON_HOURS < GROUP_HOURS:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _hold_lessons(config: WorldConfig, rng: random.Random, groups: list[SyntheticGroup]) -> None:
    for group in groups:
        for day in group.held_days(config.last_lesson_day):
            for member in group.members:
                if rng.random() < member.diligence:
                    member.attendance[day] = 2 if rng.random() < 0.04 else LESSON_HOURS


def _set_statuses(config: WorldConfig, rng: random.Random, citizens: list[SyntheticCitizen]) -> None:
    """Status texts exactly as a Cyrillic export would show them."""
    for citizen in citizens:
        group = citizen.group
        if group and len(group.held_days(config.last_lesson_day)) == len(group.lesson_days):
            passed = sum(citizen.attendance.values()) >= GROUP_HOURS / 2
            citizen.status = "Ўқишни тугатган" if passed else "Ўқишдан четлаштирилган"
        elif group:
            citizen.status = "Ўқимоқда"
        elif citizen.voucher_on:
            citizen.status = (
                "Ваучер берилган" if citizen.is_ours else rng.choice(("Ўқимоқда", "Ўқишни тугатган"))
            )
        elif rng.random() < 0.3:
            citizen.status = "Рад этилган"
        else:
            citizen.status = rng.choice(("Янги ариза", "Кўриб чиқилмоқда"))


# --- adverts ----------------------------------------------------------------------------------------


def _build_ads(rng: random.Random, leads: list[SyntheticLead]) -> list[AdRow]:
    """Daily spend per advert, roughly proportional to the form leads it brought."""
    counts: defaultdict[tuple[date, int], int] = defaultdict(int)
    for lead in leads:
        if lead.source == "meta_form" and lead.course is not None:
            counts[lead.at.date(), lead.course] += 1
    rows = []
    for (day, course), amount in sorted(counts.items()):
        ad_set = ("Toshkent 22-45", "Yaqin tumanlar")[(day.toordinal() + course) % 2]
        spend = round(amount * rng.uniform(0.55, 1.35) + rng.uniform(0.2, 1.0), 2)
        clicks = amount * rng.randint(5, 14)
        rows.append(
            AdRow(
                day=day,
                campaign=f"Lid | {COURSES[course].ad_name} | {day:%Y-%m}",
                ad_set=ad_set,
                ad=f"Video {1 + day.day % 3}",
                spend=spend,
                impressions=clicks * rng.randint(35, 90),
                clicks=clicks,
                leads=max(amount + rng.choice((-1, 0, 0, 0, 1)), 0),
            )
        )
    return rows
