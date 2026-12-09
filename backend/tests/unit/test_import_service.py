# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The sales import: which business day it can end on, and how a job runs, waits for Toast
and fails, with the database and Toast replaced by fakes."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta, timezone
from typing import cast
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.integrations.pos.interface import PosAdapter
from app.integrations.pos.models import MenuItem, SaleLine
from app.integrations.pos.toast.client import (
    ToastApiError,
    ToastAuthenticationError,
    ToastRateLimitError,
)
from app.modules.pos import import_repository, import_service, repository
from app.modules.pos import sync_job_repository as jobs
from app.modules.pos.import_repository import SavedDay
from app.modules.pos.import_service import last_finished_business_day
from app.modules.usage import service as usage_service

NEW_YORK_WINTER = timezone(timedelta(hours=-5))


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        # Monday 10am in New York: Sunday's business day ended at closing, early this morning.
        (datetime(2026, 11, 16, 10, 0, tzinfo=NEW_YORK_WINTER), date(2026, 11, 15)),
        # Monday 3am in New York: Sunday night service may still be open.
        (datetime(2026, 11, 16, 3, 0, tzinfo=NEW_YORK_WINTER), date(2026, 11, 14)),
        # Monday 7:30pm in New York (already Tuesday in UTC): Monday is still going.
        (datetime(2026, 11, 16, 19, 30, tzinfo=NEW_YORK_WINTER), date(2026, 11, 15)),
        (datetime(2026, 11, 17, 15, 0, tzinfo=UTC), date(2026, 11, 16)),
    ],
)
def test_last_finished_business_day_never_includes_a_day_still_open(
    now: datetime, expected: date
) -> None:
    assert last_finished_business_day(now) == expected


# ---------------------------------------------------------------------------------------------
# run_import and retry_import without a database: the job store, the connection checks and the
# saving of menus and sales are replaced by the fakes below, and Toast by FakeAdapter.
# ---------------------------------------------------------------------------------------------

DAY = date(2026, 11, 9)
RESTAURANT_ID = uuid4()
JOB_ID = uuid4()


def running_job(status: str = jobs.RUNNING) -> jobs.SyncJob:
    return jobs.SyncJob(
        id=JOB_ID,
        restaurant_id=RESTAURANT_ID,
        provider="TOAST",
        status=status,
        start_date=DAY,
        end_date=DAY,
        last_completed_date=None,
        orders_imported=0,
        items_imported=0,
        error=None,
        created_at=datetime(2026, 11, 16, tzinfo=UTC),
        finished_at=None,
    )


class FakeAdapter:
    """Toast for one job: ``fetch_day`` replies, in order, are raised or returned."""

    def __init__(
        self,
        *,
        authenticate: bool | Exception = True,
        menu: list[MenuItem] | None = None,
        fetch_day: list[Exception | list[SaleLine]] | None = None,
    ) -> None:
        self._authenticate = authenticate
        self._menu = menu or []
        self._fetch_day = list(fetch_day) if fetch_day is not None else [[]]

    def authenticate(self) -> bool:
        if isinstance(self._authenticate, Exception):
            raise self._authenticate
        return self._authenticate

    def fetch_menu_items(self) -> list[MenuItem]:
        return self._menu

    def fetch_orders_for_business_date(self, business_date: date) -> list[SaleLine]:
        reply = self._fetch_day.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def __enter__(self) -> "FakeAdapter":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class FakeStore:
    """Records what the import saved, in place of the job, menu and sales tables."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, job: jobs.SyncJob | None) -> None:
        self.job = job
        self.failed_with: str | None = None
        self.finished = False
        self.currencies: list[str] = []
        self.fail_job_error: Exception | None = None
        self.db = Mock(spec=Session)
        monkeypatch.setattr(jobs, "get_job", lambda db, **_: self.job)
        monkeypatch.setattr(jobs, "fail_job", self._fail_job)
        monkeypatch.setattr(jobs, "finish_job", self._finish_job)
        monkeypatch.setattr(jobs, "complete_day", lambda db, **_: None)
        monkeypatch.setattr(repository, "restaurant_is_active", lambda db, restaurant_id: True)
        monkeypatch.setattr(repository, "get_connection", lambda db, restaurant_id, p: object())
        monkeypatch.setattr(import_repository, "save_menu", lambda db, **_: None)
        monkeypatch.setattr(import_repository, "save_sales_day", self._save_sales_day)
        self.recomputed: list[tuple[date, date]] = []
        monkeypatch.setattr(usage_service, "recompute_usage", self._recompute_usage)

    def _recompute_usage(self, db: Session, *, start: date, end: date, **_: object) -> None:
        self.recomputed.append((start, end))

    def _fail_job(self, db: Session, *, job_id: UUID, restaurant_id: UUID, error: str) -> None:
        if self.fail_job_error is not None:
            raise self.fail_job_error
        self.failed_with = error

    def _finish_job(self, db: Session, *, job_id: UUID, restaurant_id: UUID) -> None:
        self.finished = True

    def _save_sales_day(self, db: Session, *, currency: str, **_: object) -> SavedDay:
        self.currencies.append(currency)
        return SavedDay(orders=0, lines=0)

    def run(self, adapter: FakeAdapter, sleep: Callable[[float], None] | None = None) -> None:
        @contextmanager
        def session() -> Iterator[Session]:
            yield cast(Session, self.db)

        import_service.run_import(
            session,
            job_id=JOB_ID,
            restaurant_id=RESTAURANT_ID,
            make_adapter=lambda db, restaurant_id: cast(PosAdapter, adapter),
            sleep=sleep or (lambda seconds: None),
        )


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> FakeStore:
    return FakeStore(monkeypatch, running_job())


def rate_limited(wait: float | None) -> ToastRateLimitError:
    return ToastRateLimitError("Toast says slow down", retry_after_seconds=wait)


class TestRateLimits:
    def test_waits_as_asked_up_to_three_times_then_imports_the_day(self, store: FakeStore) -> None:
        waits: list[float] = []
        # The longest wait the import accepts is 600 seconds.
        replies: list[Exception | list[SaleLine]] = [rate_limited(w) for w in (5, 600, 30)]
        store.run(FakeAdapter(fetch_day=[*replies, []]), sleep=waits.append)

        assert waits == [5, 600, 30]
        assert store.finished
        assert store.failed_with is None
        assert store.recomputed == [(DAY, DAY)]  # the saved day's ingredient usage

    @pytest.mark.parametrize(
        "replies",
        [
            pytest.param([rate_limited(None)], id="no Retry-After"),
            pytest.param([rate_limited(601)], id="too long a wait"),
            pytest.param([rate_limited(1)] * 4, id="still limited after three waits"),
        ],
    )
    def test_stops_and_keeps_the_saved_days(
        self, store: FakeStore, replies: list[Exception | list[SaleLine]]
    ) -> None:
        waits: list[float] = []
        store.run(FakeAdapter(fetch_day=replies), sleep=waits.append)

        assert store.failed_with == (
            "Toast is limiting requests right now. Retry later: the days already imported are kept."
        )
        assert len(waits) == len(replies) - 1
        assert not store.finished


class TestFailureMessages:
    """What a failed job tells the owner: never the text of the error that stopped it."""

    @pytest.mark.parametrize(
        ("adapter", "message"),
        [
            pytest.param(
                FakeAdapter(authenticate=rate_limited(30)),
                import_service.LOGINS_LIMITED_ERROR,
                id="login rate-limited",
            ),
            pytest.param(
                FakeAdapter(authenticate=False),
                import_service.LOGIN_REJECTED_ERROR,
                id="login rejected",
            ),
            pytest.param(
                FakeAdapter(fetch_day=[ToastAuthenticationError("token revoked: secret-123")]),
                import_service.LOGIN_REJECTED_ERROR,
                id="login rejected during the job",
            ),
            pytest.param(
                FakeAdapter(fetch_day=[ToastApiError("HTTP 500: secret-123", status_code=500)]),
                "Toast could not be reached. Retry later: the days already imported are kept.",
                id="Toast error",
            ),
            pytest.param(
                FakeAdapter(fetch_day=[RuntimeError("database row secret-123")]),
                "Something went wrong during the import. Retry to continue where it stopped.",
                id="unexpected error",
            ),
        ],
    )
    def test_the_job_fails_with_a_message_for_the_owner(
        self, store: FakeStore, adapter: FakeAdapter, message: str
    ) -> None:
        store.run(adapter)

        assert store.failed_with == message
        assert "secret-123" not in message
        store.db.rollback.assert_called()
        assert not store.finished

    def test_never_raises_when_the_failure_cannot_be_saved_either(
        self, store: FakeStore, caplog: pytest.LogCaptureFixture
    ) -> None:
        store.fail_job_error = SQLAlchemyError("database down")

        store.run(FakeAdapter(fetch_day=[RuntimeError("boom")]))

        assert f"Could not mark sales import {JOB_ID} as failed" in caplog.text


def test_a_job_that_is_no_longer_running_is_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    store = FakeStore(monkeypatch, running_job(status=jobs.DONE))
    adapter = FakeAdapter(fetch_day=[])  # any Toast request would fail: nothing to reply

    store.run(adapter)

    assert (store.finished, store.failed_with) == (False, None)


@pytest.mark.parametrize(
    ("menu", "currency"),
    [
        pytest.param([], import_service.DEFAULT_CURRENCY, id="empty menu"),
        pytest.param(["CAD"], "CAD", id="the menu's currency"),
    ],
)
def test_sales_are_saved_in_the_menus_currency(
    store: FakeStore, menu: list[str], currency: str
) -> None:
    items = [
        MenuItem(
            connection_id=uuid4(),
            restaurant_id=RESTAURANT_ID,
            item_id="gyro",
            item_name="Gyro plate",
            currency=code,
        )
        for code in menu
    ]
    store.run(FakeAdapter(menu=items))

    assert store.currencies == [currency]


def test_a_retry_that_loses_a_race_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    store = FakeStore(monkeypatch, running_job(status=jobs.FAILED))
    # Another request restarted the job between the read and the update.
    monkeypatch.setattr(jobs, "restart_job", lambda db, **_: None)

    with pytest.raises(import_service.ImportNotRetryableError):
        import_service.retry_import(
            cast(Session, store.db), restaurant_id=RESTAURANT_ID, job_id=JOB_ID
        )
