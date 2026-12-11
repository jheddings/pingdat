"""Unit tests for PingTarget and PingLoop, with ping3 replaced by a fake.

These exercise pingdat's own handling of replies, timeouts and errors without
sending a packet. The live tests in test_localhost.py and test_targets.py are
marked `network` and run only on request (`just test-live`).
"""

import time
import uuid

import ping3
import pytest
from ping3.errors import PingError, Timeout

from pingdat import PingLoop, PingTarget


class FakePing:
    """Stand-in for ping3.ping that replays a scripted list of outcomes.

    Each outcome is a delay (float), None (no reply), or an exception to raise.
    The last outcome repeats once the script runs out.
    """

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def __call__(self, address, **kwargs):
        self.calls.append((address, kwargs))

        index = min(len(self.calls), len(self.outcomes)) - 1
        outcome = self.outcomes[index]

        if isinstance(outcome, BaseException):
            raise outcome

        return outcome


@pytest.fixture
def fake_ping(monkeypatch):
    """Install a FakePing; call the returned factory with the outcomes to replay."""

    def install(*outcomes):
        fake = FakePing(*outcomes)
        monkeypatch.setattr(ping3, "ping", fake)
        return fake

    return install


@pytest.fixture
def target():
    """A PingTarget with metric labels unique to this test."""

    return PingTarget(name=f"fake::{uuid.uuid4().hex}", address="192.0.2.1", count=3, timeout=2)


def value(metric):
    """Read the current value of a labeled counter or gauge."""

    return metric._value.get()


def test_one_ping_returns_delay(fake_ping, target):
    fake_ping(0.25)

    assert target.one_ping_only() == 0.25
    assert value(target.metrics.requests) == 1
    assert value(target.metrics.responses) == 1


def test_one_ping_passes_target_settings(fake_ping):
    fake = fake_ping(0.1)
    target = PingTarget(
        name=f"fake::{uuid.uuid4().hex}",
        address="192.0.2.7",
        ttl=32,
        timeout=5,
        payload_size=100,
    )

    target.one_ping_only(seq=4)

    assert fake.calls == [("192.0.2.7", {"timeout": 5, "ttl": 32, "size": 100, "seq": 4})]


def test_one_ping_without_reply_raises(fake_ping, target):
    fake_ping(None)

    with pytest.raises(PingError):
        target.one_ping_only()

    assert value(target.metrics.requests) == 1
    assert value(target.metrics.responses) == 0


def test_call_averages_replies(fake_ping, target):
    fake_ping(0.1, 0.2, 0.3)

    target()

    assert value(target.metrics.requests) == 3
    assert value(target.metrics.responses) == 3
    assert value(target.metrics.response_time) == pytest.approx(0.2)


def test_call_counts_timeouts_at_the_timeout_value(fake_ping, target):
    fake_ping(0.5, Timeout("timed out"), 0.5)

    target()

    assert value(target.metrics.timeouts) == 1
    assert value(target.metrics.errors) == 0
    # the timeout counts as a reply that took `timeout` seconds
    assert value(target.metrics.response_time) == pytest.approx((0.5 + 2 + 0.5) / 3)


@pytest.mark.parametrize("failure", [PingError("unreachable"), OSError("no route"), None])
def test_call_counts_errors(fake_ping, target, failure):
    fake_ping(0.4, failure, 0.6)

    target()

    assert value(target.metrics.errors) == 1
    # an error is left out of the average
    assert value(target.metrics.response_time) == pytest.approx(0.5)


def test_call_with_no_replies_sets_sentinel(fake_ping, target):
    fake_ping(PingError("unknown host"))

    target()

    assert value(target.metrics.errors) == 3
    assert value(target.metrics.response_time) == -1


def test_loop_pings_in_background(fake_ping, target):
    fake_ping(0.01)
    loop = PingLoop(target=target, interval=1)

    loop.start()
    try:
        # the loop pings once as soon as it starts
        deadline = time.monotonic() + 2
        while value(target.metrics.requests) < target.count and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        loop.stop()

    assert value(target.metrics.requests) >= target.count
    assert not loop.loop_thread.is_alive()
