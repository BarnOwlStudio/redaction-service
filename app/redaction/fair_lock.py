from threading import Condition


class FairLock:
    """A lock with a queue: who waits longest goes first. Like new ReentrantLock(true) in Java, but a thread can't take
    it twice. With Python's own Lock it is not defined who goes next, so a request could be passed over.
    It works with numbers, like at the bakery. Use it as "with lock:"."""

    def __init__(self):
        self.next_number = 0
        self.now_serving = 0
        self.changed = Condition()  # protects both numbers, and lets the threads sleep until one changes

    def __enter__(self):
        with self.changed:
            number = self.next_number
            self.next_number += 1

            while number != self.now_serving:
                self.changed.wait()

    def __exit__(self, *error):
        with self.changed:
            self.now_serving += 1
            self.changed.notify_all()  # everyone looks if it is their number
