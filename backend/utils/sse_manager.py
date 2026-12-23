"""
SSE Manager â€” in-process registry of Server-Sent Event streams.

Each connected browser tab gets its own asyncio.Queue.
Multiple queues are kept per user_id so a student logged in on two
tabs both receive events.
"""

import asyncio
import json
from collections import defaultdict
from typing import Dict, List


class SSEManager:
    def __init__(self):
        # user_id (int) â†’ list of asyncio.Queue objects (one per open tab)
        self._queues: Dict[int, List[asyncio.Queue]] = defaultdict(list)

    def connect(self, user_id: int) -> asyncio.Queue:
        """Register a new SSE connection for user_id and return its queue."""
        q: asyncio.Queue = asyncio.Queue()
        self._queues[user_id].append((asyncio.get_running_loop(), q))
        return q

    def disconnect(self, user_id: int, queue: asyncio.Queue) -> None:
        """Remove a disconnected queue."""
        try:
            self._queues[user_id].remove((asyncio.get_running_loop(), queue))
        except ValueError:
            pass
        if not self._queues[user_id]:
            del self._queues[user_id]

    def push(self, user_id: int, event_type: str, data: dict) -> None:
        """Push an SSE event to all open tabs for user_id (non-blocking)."""
        # The browser's EventSource needs an explicit `event: name\n` to trigger named listeners.
        # Otherwise, everything falls into the generic `onmessage` handler.
        payload = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
        
        for loop, q in list(self._queues.get(user_id, [])):
            try:
                loop.call_soon_threadsafe(q.put_nowait, payload)
            except RuntimeError:
                pass  # tab is too slow â€” silently drop

    def push_many(self, user_ids: list, event_type: str, data: dict) -> None:
        """Push the same event to multiple users at once."""
        for uid in user_ids:
            self.push(uid, event_type, data)


# Module-level singleton â€” import this everywhere
sse_manager = SSEManager()
