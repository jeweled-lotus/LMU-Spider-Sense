# GPL-3.0-or-later
"""Read LMU's local menu state independently of the multiplayer race clock."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPException
import json


def read_pause():
    conn = HTTPConnection("127.0.0.1", 6397, timeout=.25)
    try:
        conn.request("GET", "/rest/sessions/GetGameState")
        reply = conn.getresponse()
        if reply.status != 200:
            return None
        state = json.loads(reply.read(65536))
        if not isinstance(state, dict):
            return None
        if state.get("MultiStintState") in ("PAUSED", "PAUSED_AI_IN_PIT"):
            return True
        if state.get("MultiStintState") == "DRIVING":
            return False
    except (HTTPException, OSError, ValueError):
        pass
    finally:
        conn.close()
    return None


class PauseMenu:
    """One pending request at most. Never wait for the game on the paint thread."""
    def __init__(self):
        self.worker = ThreadPoolExecutor(1, thread_name_prefix="LMU-menu")
        self.pending = None
        self.pid = None
        self.next_poll = self.until = 0.

    def update(self, now, pid):
        if pid != self.pid:
            self.pid = pid
            self.next_poll = self.until = 0.
            if self.pending is not None:
                self.pending.cancel()
                self.pending = None
        if self.pending is not None and self.pending.done():
            result = self.pending.result()
            self.pending = None
            if result is None:
                # Brief failures keep the last pause, then fall back to telemetry.
                self.next_poll = now + (.25 if now < self.until else 1.)
            else:
                self.until = self.sent + 1.25 if result else 0.
        if self.pending is None and now >= self.next_poll:
            self.pending = self.worker.submit(read_pause)
            self.sent = now
            self.next_poll = now + .15
        return now < self.until

    def close(self):
        self.worker.shutdown(wait=False, cancel_futures=True)
