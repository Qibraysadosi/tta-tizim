"""The background job: many changes and few runs, taking turns with imports, failures, restarts."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.models import Course, Lead, Setting
from app.models.enums import ImportStatus, SourceCode
from app.schemas.dictionaries import CourseUpdate, OperatorUpdate
from app.services import recalculate
from app.services.dictionary_admin import update_course, update_operator, wait_for_other_edits
from app.services.importers import service as import_service
from app.services.recalculate import Change, State, Status, read_state, request, run
from tests.factories import make_course, make_event, make_lead, make_operator, make_source
from tests.importers.conftest import Imports
from tests.importers.helpers import HEADER, PEOPLE, xlsx
from tests.settings.conftest import Page, postgres

Sessions = sessionmaker[Session]


@pytest.fixture
def ask(session_factory: Sessions) -> Callable[..., None]:
    """A change of the settings, in a transaction of its own."""

    def change(*changes: Change) -> None:
        with session_factory() as db:
            request(db, *changes)
            db.commit()

    return change


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch) -> list[set[Change]]:
    """What every run was about; nothing is computed."""
    done: list[set[Change]] = []
    monkeypatch.setattr(recalculate, "recompute", lambda _db, changes: done.append(set(changes)))
    return done


def state(sessions: Sessions) -> State:
    with sessions() as db:
        return read_state(db)


def restart(monkeypatch: pytest.MonkeyPatch) -> None:
    """The memory of the process is gone, the database is not."""
    monkeypatch.setattr(recalculate, "_PROCESS", "another process")
    recalculate._is_working.clear()


# --- Few runs ---------------------------------------------------------------------------------------------


def test_requests_add_up_until_a_job_takes_them(
    session_factory: Sessions, ask: Callable[..., None], runs: list[set[Change]]
) -> None:
    assert state(session_factory).status == Status.IDLE
    ask(Change.COURSES)
    ask(Change.WORK, Change.COURSES)
    waiting = state(session_factory)
    assert (waiting.status, waiting.changes, waiting.error) == (
        "waiting",
        [Change.COURSES, Change.WORK],
        None,
    )

    for _ in range(3):
        run(session_factory)
    assert runs == [{Change.COURSES, Change.WORK}]
    done = state(session_factory)
    assert (done.status, done.changes, done.error) == ("idle", [], None)
    assert done.started_at
    assert done.finished_at
    assert done.started_at <= done.finished_at


def test_ten_quick_changes_make_two_runs(
    session_factory: Sessions, ask: Callable[..., None], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first one starts at once. Those that come meanwhile wait together, in a single thread."""
    first_works, first_may_end = threading.Event(), threading.Event()
    runs: list[list[Change]] = []

    def work(_db: Session, changes: list[Change]) -> None:
        runs.append(changes)
        if len(runs) == 1:
            first_works.set()
            assert first_may_end.wait(30)

    monkeypatch.setattr(recalculate, "recompute", work)
    with ThreadPoolExecutor(10) as threads:
        ask(Change.COURSES)
        jobs = [threads.submit(run, session_factory)]
        assert first_works.wait(30)
        shown = state(session_factory)
        assert (shown.status, shown.changes) == ("running", [Change.COURSES])
        for change in (Change.DISTRICTS, Change.OPERATORS, *[Change.COURSES] * 7):
            ask(change)
            jobs.append(threads.submit(run, session_factory))
        deadline = time.monotonic() + 30
        while sum(job.done() for job in jobs) < 8 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert [job.done() for job in jobs].count(False) == 2  # the one at work and the one in line
        assert len(state(session_factory).changes) == 3
        first_may_end.set()
        for job in jobs:
            job.result(30)
    assert runs == [[Change.COURSES], [Change.COURSES, Change.DISTRICTS, Change.OPERATORS]]
    assert state(session_factory).status == "idle"


def test_change_during_a_run_gets_a_run_of_its_own(
    session_factory: Sessions, ask: Callable[..., None], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run may have read the dictionary already, so its end must not strike out the later request."""
    runs: list[list[Change]] = []

    def work(db: Session, changes: list[Change]) -> None:
        runs.append(changes)
        if len(runs) == 1:
            db.commit()  # an in-memory database has a single connection for both
            ask(Change.COURSES)

    monkeypatch.setattr(recalculate, "recompute", work)
    ask(Change.COURSES)
    run(session_factory)
    assert (state(session_factory).status, state(session_factory).changes) == ("waiting", [Change.COURSES])
    run(session_factory)
    assert (runs, state(session_factory).status) == ([[Change.COURSES]] * 2, "idle")


@postgres
def test_first_two_requests_at_the_same_moment(session_factory: Sessions) -> None:
    """Both find no state and both want to create it."""
    with session_factory() as one, ThreadPoolExecutor(1) as thread, session_factory() as two:
        request(one, Change.COURSES)
        other = thread.submit(request, two, Change.WORK)
        time.sleep(0.2)
        assert not other.done()
        one.commit()
        other.result(30)
        two.commit()
    assert state(session_factory).changes == [Change.COURSES, Change.WORK]


# --- Taking turns with imports ----------------------------------------------------------------------------


def test_import_and_recalculation_never_run_together(
    session_factory: Sessions, imports: Imports, ask: Callable[..., None], runs: list[set[Change]]
) -> None:
    batch = imports.agree(imports.upload(xlsx(HEADER, *PEOPLE)).batch)
    ask(Change.COURSES)
    jobs = [
        threading.Thread(target=run, args=(session_factory,)),
        threading.Thread(target=import_service.run_batch, args=(session_factory, batch.id)),
    ]
    with import_service.exclusive():
        for job in jobs:
            job.start()
            job.join(0.2)
            assert job.is_alive()
        assert (state(session_factory).status, runs) == ("waiting", [])
        assert imports.stored(batch.id).started_at is None
    for job in jobs:
        job.join(30)
    assert (state(session_factory).status, runs) == ("idle", [{Change.COURSES}])
    assert imports.stored(batch.id).status == ImportStatus.DONE


# --- Changes while a run is at work -----------------------------------------------------------------------


@pytest.fixture
def at_work(session_factory: Sessions, monkeypatch: pytest.MonkeyPatch) -> Iterator[threading.Event]:
    """A run that has written its results and does not end before the event is set. It holds locks on the
    course and the operator that its rows refer to now."""
    written, may_end = threading.Event(), threading.Event()
    with session_factory() as db:
        make_source(db, SourceCode.OTHER)
        make_course(db, "Massaj", aliases=["uqalash"])
        make_operator(db, "Aziza", telegram_id=7000000001)
        make_event(db, make_lead(db, raw_course="uqalash"), raw_actor_id="7000000001")
        request(db, *Change)
        db.commit()
    compute = recalculate.recompute

    def work(db: Session, changes: list[Change]) -> None:
        compute(db, changes)
        written.set()
        assert may_end.wait(30)

    monkeypatch.setattr(recalculate, "recompute", work)
    with ThreadPoolExecutor(1) as thread:
        job = thread.submit(run, session_factory)
        assert written.wait(30)
        yield may_end
        may_end.set()
        job.result(30)


@postgres
def test_spellings_can_be_added_during_a_run(session_factory: Sessions, at_work: threading.Event) -> None:
    """The owner adds one after the other and must not wait a minute for each of them."""
    with session_factory() as db:
        db.execute(text("SET LOCAL lock_timeout = '2s'"))
        wait_for_other_edits(db)
        update_course(db, 1, CourseUpdate(aliases=["uqalash", "massajj"]))
        update_operator(db, 1, OperatorUpdate(aliases=["Aziza xonim"], is_active=False))
        db.commit()
    during = state(session_factory)
    assert (during.status, during.pending) == ("running", [Change.COURSES, Change.OPERATORS])


@postgres
def test_new_name_waits_for_the_run_and_nothing_gets_lost(
    session_factory: Sessions, at_work: threading.Event
) -> None:
    """A unique column cannot change while others refer to the row. What matters: no deadlock."""

    def rename() -> None:
        with session_factory() as db:
            update_course(db, 1, CourseUpdate(name="Klassik massaj"))
            db.commit()

    with ThreadPoolExecutor(1) as thread:
        renamed = thread.submit(rename)
        time.sleep(0.3)
        assert not renamed.done()
        at_work.set()
        renamed.result(30)
    with session_factory() as db:
        assert db.scalars(select(Course.name)).one() == "Klassik massaj"
        assert db.scalars(select(Lead.course_id)).one() == 1
    after = state(session_factory)
    assert (after.status, after.changes) == ("waiting", [Change.COURSES])


# --- When something goes wrong ----------------------------------------------------------------------------


def test_failure_leaves_the_old_numbers_and_the_request(
    page: Page, db: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    course = make_course(db, "Massaj")
    lead = make_lead(db, "Karimova Dilnoza", raw_course="uqalash")
    db.commit()

    def fail(session: Session, _settings: Any) -> None:
        assert session.scalar(select(Lead.course_id)) == course.id  # already written, now to be taken back
        raise ValueError(session.scalar(select(Lead.raw_name)))

    with monkeypatch.context() as broken:
        broken.setattr(recalculate, "rebuild_daily", fail)
        page.send("PATCH", f"/courses/{course.id}", {"aliases": ["uqalash"]})  # the change itself is saved
    failed = page.get("/recalculation")
    assert (failed["status"], failed["changes"], failed["error"]) == ("failed", ["courses"], "internal")
    assert failed["started_at"] is not None
    assert failed["finished_at"] is None
    db.expire_all()
    assert (course.aliases, lead.course_id) == (["uqalash"], None)
    assert "Recalculation failed with ValueError" in caplog.text
    assert "Karimova" not in caplog.text  # messages of errors may quote people

    page.send("POST", "/recalculate", status=202)
    assert page.get("/recalculation")["status"] == "idle"
    db.expire_all()
    assert lead.course_id == course.id


def test_next_change_makes_up_for_a_failed_run(
    session_factory: Sessions, ask: Callable[..., None], monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts: list[list[Change]] = []

    def work(_db: Session, changes: list[Change]) -> None:
        attempts.append(changes)
        if len(attempts) == 1:
            raise RuntimeError

    monkeypatch.setattr(recalculate, "recompute", work)
    ask(Change.COURSES)
    run(session_factory)
    assert state(session_factory).status == "failed"
    ask(Change.WORK)
    assert state(session_factory).status == "waiting"
    run(session_factory)
    assert attempts == [[Change.COURSES], [Change.COURSES, Change.WORK]]
    assert (state(session_factory).status, state(session_factory).error) == ("idle", None)


def test_restart_before_the_job_began(
    session_factory: Sessions,
    ask: Callable[..., None],
    runs: list[set[Change]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nobody will do it any more, so the page must not go on saying that it is on its way."""
    ask(Change.COURSES)
    restart(monkeypatch)
    lost = state(session_factory)
    assert (lost.status, lost.error, lost.changes) == ("failed", "interrupted", [Change.COURSES])
    ask(Change.WORK)
    assert state(session_factory).status == "waiting"
    run(session_factory)
    assert runs == [{Change.COURSES, Change.WORK}]


def test_restart_in_the_middle_of_a_run(
    session_factory: Sessions,
    ask: Callable[..., None],
    runs: list[set[Change]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class PowerCut(BaseException):
        """Ends the job without any chance to write something down."""

    def cut(_db: Session, _changes: list[Change]) -> None:
        raise PowerCut

    ask(Change.COURSES)
    with monkeypatch.context() as broken:
        broken.setattr(recalculate, "recompute", cut)
        with pytest.raises(PowerCut):
            run(session_factory)
    cut_off = state(session_factory)
    assert (cut_off.status, cut_off.error, cut_off.changes) == ("failed", "interrupted", [Change.COURSES])
    assert cut_off.finished_at is None

    restart(monkeypatch)
    assert state(session_factory).error == "interrupted"
    ask(Change.WORK)
    assert (state(session_factory).status, state(session_factory).running) == ("waiting", [])
    run(session_factory)
    assert runs == [{Change.COURSES, Change.WORK}]
    assert state(session_factory).status == "idle"


def test_state_is_no_section_of_the_settings(page: Page, db: Session, runs: list[set[Change]]) -> None:
    page.send("POST", "/recalculate", status=202)
    assert db.scalars(select(Setting.key)).all() == [recalculate.STATE_KEY]
    assert recalculate.STATE_KEY not in page.get()
    assert runs == [set(Change)]
