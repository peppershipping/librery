"""Счётчик неудачных входов (ТЗ №20, п. 5.4): окно, раздельные ключи, сброс."""

from app.lockout_core import FailureCounter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_failures_accumulate_within_window():
    counter = FailureCounter(clock=FakeClock())
    assert [counter.add("anna:1.1.1.1", 900) for _ in range(3)] == [1, 2, 3]
    assert counter.count("anna:1.1.1.1", 900) == 3


def test_keys_are_independent():
    counter = FailureCounter(clock=FakeClock())
    counter.add("anna:1.1.1.1", 900)
    counter.add("anna:1.1.1.1", 900)
    assert counter.count("anna:2.2.2.2", 900) == 0  # тот же пользователь с другого адреса не затронут


def test_window_expiry_resets_counter():
    clock = FakeClock()
    counter = FailureCounter(clock=clock)
    for _ in range(5):
        counter.add("k", 900)
    clock.now += 901
    assert counter.count("k", 900) == 0
    assert counter.add("k", 900) == 1


def test_retry_after_and_clear():
    clock = FakeClock()
    counter = FailureCounter(clock=clock)
    counter.add("k", 900)
    clock.now += 100
    assert 790 <= counter.retry_after("k", 900) <= 800
    counter.clear("k")
    assert counter.count("k", 900) == 0
