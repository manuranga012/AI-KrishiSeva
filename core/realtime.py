"""
Thread-safe, user- and role-scoped in-memory real-time event broadcaster for SSE.
Single-process limitation: designed for single-worker hackathon/dev WSGI servers;
multi-worker deployments would replace this bus with Redis Pub/Sub.
"""

import json
import queue
import threading
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Iterator, List, Optional


@dataclass
class _Subscriber:
    q: queue.Queue
    user_id: int
    role: str


class BiddingEventBus:
    """Pub/sub hub distributing scoped live bid, acceptance, payment, and notification events."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: List[_Subscriber] = []

    def subscribe(self, user_id: int, role: str) -> _Subscriber:
        sub = _Subscriber(q=queue.Queue(maxsize=100), user_id=user_id, role=role)
        with self._lock:
            self._subscribers.append(sub)
        return sub

    def unsubscribe(self, sub: _Subscriber) -> None:
        with self._lock:
            if sub in self._subscribers:
                self._subscribers.remove(sub)

    def publish(
        self,
        event_type: str,
        payload: Dict[str, Any],
        public: bool = False,
        user_ids: Optional[Iterable[int]] = None,
        roles: Optional[Iterable[str]] = None,
    ) -> None:
        """
        Publishes an event only to authorized subscribers:
        - public=True: delivered to all authenticated subscribers (must contain NO PII/UTR/screenshots)
        - user_ids: delivered to subscribers whose user_id is listed
        - roles: delivered to subscribers whose role is listed
        """
        target_users = set(user_ids or ())
        target_roles = set(roles or ())
        message = {"type": event_type, "data": payload}

        with self._lock:
            subscribers = list(self._subscribers)

        for sub in subscribers:
            if not public and sub.user_id not in target_users and sub.role not in target_roles:
                continue
            try:
                sub.q.put_nowait(message)
            except queue.Full:
                try:
                    sub.q.get_nowait()
                    sub.q.put_nowait(message)
                except queue.Empty:
                    pass

    def stream_events(self, sub: _Subscriber, heartbeat_seconds: int = 15) -> Iterator[str]:
        """Yields SSE-formatted strings until client disconnects."""
        yield f"event: connected\ndata: {json.dumps({'status': 'live'})}\n\n"
        while True:
            try:
                event = sub.q.get(timeout=heartbeat_seconds)
                yield f"event: {event['type']}\ndata: {json.dumps(event['data'])}\n\n"
            except queue.Empty:
                yield ": keepalive\n\n"


event_bus = BiddingEventBus()
