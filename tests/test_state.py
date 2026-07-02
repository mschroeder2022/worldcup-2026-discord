from wcbot.state import RESULTS, SCHEDULE, StateStore


def test_claim_is_atomic_and_idempotent(tmp_path):
    s = StateStore(str(tmp_path / "state.db"))
    key = "daily:2026-06-12"
    assert s.claim(key, SCHEDULE) is True
    assert s.claim(key, SCHEDULE) is False  # second claimant loses
    assert s.has_posted(key, SCHEDULE) is True
    # other post types for the same key are independent
    assert s.has_posted(key, RESULTS) is False


def test_release_allows_retry(tmp_path):
    s = StateStore(str(tmp_path / "state.db"))
    key = "results:2026-06-12"
    assert s.claim(key, RESULTS)
    s.release(key, RESULTS)
    assert s.has_posted(key, RESULTS) is False
    assert s.claim(key, RESULTS) is True


def test_state_survives_restart(tmp_path):
    path = str(tmp_path / "state.db")
    s1 = StateStore(path)
    s1.mark("daily:2026-06-12", SCHEDULE)
    s1.close()
    s2 = StateStore(path)  # simulates a service restart / redeploy
    assert s2.has_posted("daily:2026-06-12", SCHEDULE) is True
    assert s2.claim("daily:2026-06-12", SCHEDULE) is False
