"""Schedule presentation of complete frames, independent of rendering cost."""
from time import perf_counter, sleep

ARCADE_HZ = 8_000_000 / (512 * 284)


class FrameClock:
    def __init__(self, hz=ARCADE_HZ):
        self.period = 1 / hz
        self.deadline = None

    def wait(self):
        now = perf_counter()
        # A reset, a resize or a slow frame must not trigger a burst of flips.
        if self.deadline is None or now > self.deadline + self.period * 0.2:
            self.deadline = now
        remaining = self.deadline - now
        if remaining > 0.0006:
            sleep(remaining - 0.0006)
        while perf_counter() < self.deadline:
            pass
        self.deadline = max(self.deadline, perf_counter() - 0.2*self.period) + self.period
