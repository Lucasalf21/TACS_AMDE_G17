"""Bounded inboxes, read and written only with timeouts (AGENTS.md, Forbidden).

Each active object has one inbox for the messages of all its senders (D4).
"""

import queue

QUEUE = 16
"""Capacity of every inbox (SPEC.md 3.4). A full inbox is a bug."""

POLL = 0.1
"""Seconds, real (not scaled): longest a thread blocks on its inbox before
it checks the stop flag again (SPEC.md 3.4)."""

PUT_TIMEOUT = 1.0
"""Seconds, real: how long `send` waits on a full inbox before it fails loudly
with `queue.Full` (SPEC.md 3.4)."""


def new_inbox[T]() -> queue.Queue[T]:
    return queue.Queue(maxsize=QUEUE)


def send[T](inbox: queue.Queue[T], message: T) -> None:
    """Put a message; raises `queue.Full` if the inbox stays full for PUT_TIMEOUT."""
    inbox.put(message, timeout=PUT_TIMEOUT)


def receive[T](inbox: queue.Queue[T], timeout: float) -> T | None:
    """The next message, or None if none arrives within `timeout` seconds."""
    try:
        return inbox.get(timeout=max(0.0, timeout))
    except queue.Empty:
        return None
