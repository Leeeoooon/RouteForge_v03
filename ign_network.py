"""Process-local request gate for the IGN altimetry endpoint."""
import math
import threading
import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError


def retry_delay(header, wall_clock=time.time):
    """IGN documents a 5-second blocking window; honour longer Retry-After."""
    try:
        delay = float(header)
    except (TypeError, ValueError):
        try:
            delay = parsedate_to_datetime(header).timestamp()-wall_clock()
        except (TypeError, ValueError, OverflowError, AttributeError):
            delay = 5.0
    return max(5.0, delay) if math.isfinite(delay) else 5.0


class IgnRequestGate:
    def __init__(self, *, interval=.25, max_wait=30, clock=time.monotonic,
                 sleep=time.sleep, wall_clock=time.time):
        if not (math.isfinite(interval) and interval >= .25 and
                math.isfinite(max_wait) and max_wait >= interval):
            raise ValueError('Invalid IGN request gate settings')
        self.interval, self.max_wait = interval, max_wait
        self.clock, self.sleep, self.wall_clock = clock, sleep, wall_clock
        self.next_allowed = 0.0
        self.lock = threading.Lock()

    def run(self, request):
        """Serialise network operations, cap at 4 starts/s, retry 429 once."""
        with self.lock:
            for attempt in range(2):
                wait = max(0.0, self.next_allowed-self.clock())
                if wait > self.max_wait:
                    raise RuntimeError('IGN temporairement limité : réessayer plus tard.')
                if wait:
                    self.sleep(wait)
                self.next_allowed = self.clock()+self.interval
                try:
                    return request()
                except HTTPError as exc:
                    if exc.code != 429:
                        raise
                    delay = retry_delay(exc.headers.get('Retry-After') if exc.headers else None,
                                        self.wall_clock)
                    self.next_allowed = max(self.next_allowed,self.clock()+delay)
                    if attempt or delay > self.max_wait:
                        raise
                    exc.close()


ALTIMETRY_GATE = IgnRequestGate()
