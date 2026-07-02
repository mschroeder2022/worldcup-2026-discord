from datetime import date

from conftest import FakePoster, FakeProvider, make_match

from wcbot.config import Config
from wcbot.daily import DailyPoster, daily_key, results_key
from wcbot.state import RESULTS, SCHEDULE, StateStore


def make_daily(tmp_path, matches=(), **cfg_kwargs):
    cfg = Config(webhook_url="x", **cfg_kwargs)
    poster = FakePoster()
    state = StateStore(str(tmp_path / "state.db"))
    return DailyPoster(cfg, FakeProvider(list(matches)), poster, state), poster, state


def test_daily_posted_once(tmp_path):
    day = date(2026, 6, 12)
    daily, poster, _ = make_daily(tmp_path, matches=[make_match()])
    assert daily.post_for_day(day) is True
    assert daily.post_for_day(day) is False  # already posted
    assert len(poster.posts) == 1


def test_forced_cli_post_is_recorded(tmp_path):
    """A manual `post-schedule` run must mark state so the service's
    catch-up job doesn't post the same day again."""
    day = date(2026, 6, 12)
    daily, poster, state = make_daily(tmp_path, matches=[make_match()])
    assert daily.post_for_day(day, force=True) is True
    assert state.has_posted(daily_key(day), SCHEDULE)
    assert daily.post_for_day(day) is False
    assert len(poster.posts) == 1


def test_rest_day_skipped_when_configured(tmp_path):
    day = date(2026, 7, 1)
    daily, poster, state = make_daily(tmp_path, matches=[], post_rest_day=False)
    assert daily.post_for_day(day) is False
    assert poster.posts == []
    # marked so we don't re-evaluate every catch-up cycle
    assert state.has_posted(daily_key(day), SCHEDULE)


def test_rest_day_posted_by_default(tmp_path):
    day = date(2026, 7, 1)
    daily, poster, _ = make_daily(tmp_path, matches=[])
    assert daily.post_for_day(day) is True
    assert "rest day" in poster.posts[0]["embeds"][0]["description"].lower()


def test_results_posted_once(tmp_path):
    day = date(2026, 6, 12)
    daily, poster, state = make_daily(tmp_path, matches=[make_match()])
    assert daily.post_results_for_day(day) is True
    assert daily.post_results_for_day(day) is False  # already posted
    assert len(poster.posts) == 1
    assert state.has_posted(results_key(day), RESULTS)
    assert "Results" in poster.posts[0]["embeds"][0]["title"]


def test_results_skipped_on_rest_day(tmp_path):
    day = date(2026, 7, 1)
    daily, poster, state = make_daily(tmp_path, matches=[])
    assert daily.post_results_for_day(day) is False
    assert poster.posts == []
    # marked so catch-up stops retrying an empty day
    assert state.has_posted(results_key(day), RESULTS)


def test_schedule_and_results_are_independent(tmp_path):
    """The two daily posts track state separately."""
    day = date(2026, 6, 12)
    daily, poster, _ = make_daily(tmp_path, matches=[make_match()])
    assert daily.post_for_day(day) is True
    assert daily.post_results_for_day(day) is True
    assert len(poster.posts) == 2
