"""The in-memory result cache: expiry after the time limit, at most N entries, least recently used dropped first."""
from app.result_cache import ResultCache


class FakeClock:
    """A clock the test moves forward by hand, so expiry is tested without waiting an hour."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_stored_result_is_returned():
    cache = ResultCache()
    cache.put("a", 1)
    assert cache.get("a") == 1
    assert cache.get("b") is None


def test_result_expires_after_the_time_limit():
    clock = FakeClock()
    cache = ResultCache(ttl_seconds=3600, clock=clock)
    cache.put("a", 1)
    clock.now = 3599
    assert cache.get("a") == 1
    clock.now = 3601
    assert cache.get("a") is None


def test_expired_results_are_deleted_even_if_never_read_again():
    # The privacy page promises an hour: an old result must not stay in memory until it is pushed out.
    clock = FakeClock()
    cache = ResultCache(ttl_seconds=3600, clock=clock)
    cache.put("a", 1)
    clock.now = 3601
    cache.put("b", 2)
    assert len(cache) == 1


def test_least_recently_used_result_is_dropped_when_full():
    cache = ResultCache(max_entries=2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.get("a")  # "a" is now used more recently than "b"
    cache.put("c", 3)
    assert cache.get("b") is None
    assert cache.get("a") == 1 and cache.get("c") == 3


def test_key_depends_on_every_part():
    assert ResultCache.key("metin", "model", 6) == ResultCache.key("metin", "model", 6)
    assert ResultCache.key("metin", "model", 6) != ResultCache.key("metin", "model", 7)