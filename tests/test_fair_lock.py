import threading
import time

import pytest

from app.redaction.fair_lock import FairLock


def wait_until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.001)


def waiting(lock: FairLock) -> int:
    """How many threads have a number, without the one whose turn it is."""
    return lock.next_number - lock.now_serving - 1


def order_of_turns(turns: dict[str, int]) -> str:
    """Everyone joins the queue in this order, and wants this many turns. Returns who got each turn."""
    lock = FairLock()
    left = dict(turns)
    order = []

    def take_turns(name):
        while left[name] > 0:
            with lock:
                order.append(name)
                left[name] -= 1
                # Go on when everyone else who wants another turn is back in the queue. Otherwise the order would
                # depend on how fast the threads are.
                others = sum(1 for other in left if other != name and left[other] > 0)
                wait_until(lambda: waiting(lock) >= others)

    threads = [threading.Thread(target=take_turns, args=(name,), daemon=True) for name in turns]

    # Keep the lock until all of them are waiting, one behind the other
    with lock:
        for number, thread in enumerate(threads, start=1):
            thread.start()
            wait_until(lambda: waiting(lock) == number)

    for thread in threads:
        thread.join(timeout=10)
        assert not thread.is_alive()

    return "".join(order)


def test_everyone_gets_one_turn_before_anyone_gets_the_next():
    assert order_of_turns({"A": 10, "B": 3, "C": 3, "D": 1}) == "ABCD" "ABC" "ABC" "AAAAAAA"


def test_the_first_in_the_queue_goes_first():
    assert order_of_turns({"D": 1, "A": 4, "C": 2}) == "DAC" "AC" "AA"


def test_only_one_thread_at_a_time():
    lock = FairLock()
    busy = []
    most_at_once = []

    def take_a_turn():
        with lock:
            busy.append(1)
            most_at_once.append(len(busy))
            time.sleep(0.01)
            busy.pop()

    threads = [threading.Thread(target=take_a_turn) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert most_at_once == [1] * 10


def test_an_error_during_a_turn_does_not_block_the_queue():
    lock = FairLock()

    with pytest.raises(ValueError):
        with lock:
            raise ValueError()

    next_one = threading.Thread(target=lock.__enter__, daemon=True)
    next_one.start()
    next_one.join(timeout=5)

    assert not next_one.is_alive()
