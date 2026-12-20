from collections import deque
from collections.abc import Callable
from threading import Lock
from time import monotonic


class Window:
    """Allocate one instance per configured key per process."""

    def __init__(self, limit: int, clock: Callable[[], float] = monotonic):
        self.limit = limit
        self.clock = clock
        self.calls: deque[float] = deque()
        self.lock = Lock()

    def allow(self) -> bool:
        with self.lock:
            now = self.clock()
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            if len(self.calls) >= self.limit:
                return False
            self.calls.append(now)
            return True
