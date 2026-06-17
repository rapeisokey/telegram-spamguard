import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

LINK_RE = re.compile(
    r'(?:https?://\S+|t\.me/\S+|tg://\S+|@[a-zA-Z0-9_]{5,})',
    re.IGNORECASE,
)


@dataclass
class _UserState:
    timestamps: deque = field(default_factory=deque)
    violations: int = 0


class SpamGuard:
    def __init__(self, max_msgs: int = 3, window: int = 60):
        self.max_msgs = max_msgs
        self.window = window
        self._state: dict[int, _UserState] = defaultdict(_UserState)

    def record(self, user_id: int) -> tuple[bool, int]:
        now = time.time()
        dq = self._state[user_id].timestamps
        while dq and dq[0] < now - self.window:
            dq.popleft()
        dq.append(now)
        count = len(dq)
        return count > self.max_msgs, count

    def has_links(self, text: str) -> bool:
        return bool(LINK_RE.search(text))

    def add_violation(self, user_id: int) -> int:
        self._state[user_id].violations += 1
        return self._state[user_id].violations

    def reset(self, user_id: int) -> None:
        self._state.pop(user_id, None)
