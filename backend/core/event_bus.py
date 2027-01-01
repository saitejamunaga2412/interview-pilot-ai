import asyncio
import collections
import functools
import logging
import time
from typing import Callable, Dict, List, Any, Optional

logger = logging.getLogger("uvicorn.error")

class EventBus:
    """
    In-memory asynchronous event bus supporting deterministic event IDs and
    LRU event deduplication to ensure at-least-once delivery with idempotent handling.
    """
    def __init__(self, max_dedup_size: int = 10000):
        self._listeners: Dict[str, List[Callable]] = {}
        self._processed_events: collections.OrderedDict[str, float] = collections.OrderedDict()
        self._max_dedup_size = max_dedup_size

    def on(self, event: str, listener: Callable) -> None:
        if event not in self._listeners:
            self._listeners[event] = []
        self._listeners[event].append(listener)

    def is_processed(self, event_id: str) -> bool:
        """Returns True if this deterministic eventId has already been dispatched by the bus."""
        return str(event_id) in self._processed_events

    def mark_processed(self, event_id: str) -> None:
        """Records an eventId in the deduplication cache."""
        eid = str(event_id)
        self._processed_events[eid] = time.time()
        if len(self._processed_events) > self._max_dedup_size:
            self._processed_events.popitem(last=False)

    def clear_processed(self) -> None:
        """Clears the deduplication cache (useful for testing)."""
        self._processed_events.clear()

    def emit(self, event: str, data: Any = None) -> bool:
        """
        Emits an event to registered listeners.
        If data contains a deterministic 'eventId', deduplicates repeated emissions
        and skips redundant dispatching.
        Returns True if dispatched to listeners, False if suppressed as a duplicate.
        """
        if isinstance(data, dict) and "eventId" in data and data["eventId"]:
            event_id = str(data["eventId"])
            if self.is_processed(event_id):
                logger.info(f"[EventBus] Deduplicating event '{event}' with eventId '{event_id}'. Redundant dispatch suppressed.")
                return False
            self.mark_processed(event_id)

        if event in self._listeners:
            for listener in self._listeners[event]:
                try:
                    if asyncio.iscoroutinefunction(listener):
                        asyncio.create_task(listener(data))
                    else:
                        listener(data)
                except Exception as e:
                    logger.warning(f"[EventBus] Error handling event '{event}': {e}")
        return True

    def idempotent_consumer(self, fn: Callable) -> Callable:
        """
        Decorator for event listeners ensuring each deterministic 'eventId' is processed
        at most once by the consumer, guaranteeing end-to-end idempotency.
        """
        consumer_seen: collections.OrderedDict[str, bool] = collections.OrderedDict()
        max_consumer_cache = 5000

        if asyncio.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(data: Any, *args, **kwargs):
                if isinstance(data, dict) and "eventId" in data and data["eventId"]:
                    eid = str(data["eventId"])
                    if eid in consumer_seen:
                        logger.info(f"[EventBus Consumer] Duplicate eventId '{eid}' suppressed for listener '{fn.__name__}'.")
                        return None
                    consumer_seen[eid] = True
                    if len(consumer_seen) > max_consumer_cache:
                        consumer_seen.popitem(last=False)
                return await fn(data, *args, **kwargs)
            return async_wrapper
        else:
            @functools.wraps(fn)
            def sync_wrapper(data: Any, *args, **kwargs):
                if isinstance(data, dict) and "eventId" in data and data["eventId"]:
                    eid = str(data["eventId"])
                    if eid in consumer_seen:
                        logger.info(f"[EventBus Consumer] Duplicate eventId '{eid}' suppressed for listener '{fn.__name__}'.")
                        return None
                    consumer_seen[eid] = True
                    if len(consumer_seen) > max_consumer_cache:
                        consumer_seen.popitem(last=False)
                return fn(data, *args, **kwargs)
            return sync_wrapper

event_bus = EventBus()
