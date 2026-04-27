"""
Kafka Event Producer (Mock)
============================
Mocks: Apache Kafka MSK on AWS
Actual: In-memory asyncio Queue + HTTP push to Notification Service

In production this would use:
  confluent_kafka.Producer → MSK broker → Kafka topic
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# In-memory queue (mocks Kafka broker)
_event_queue: asyncio.Queue = asyncio.Queue()

NOTIFICATION_SERVICE_URL = "http://localhost:8002"


async def publish_event(topic: str, payload: dict[str, Any]):
    """Publish event to mock Kafka topic (in-memory queue + HTTP push)."""
    event = {
        "topic":        topic,
        "payload":      payload,
        "published_at": datetime.utcnow().isoformat(),
        "offset":       _event_queue.qsize(),
    }
    await _event_queue.put(event)
    logger.info(f"📨  Kafka [{topic}] → {json.dumps(payload)[:120]}")

    # Also push to notification service (simulates consumer group)
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(
                f"{NOTIFICATION_SERVICE_URL}/internal/events",
                json=event,
            )
    except Exception as e:
        logger.warning(f"Notification service unreachable (non-fatal): {e}")


def publish_event_sync(topic: str, payload: dict[str, Any]):
    """Synchronous wrapper for non-async contexts."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(publish_event(topic, payload))
        else:
            loop.run_until_complete(publish_event(topic, payload))
    except RuntimeError:
        asyncio.run(publish_event(topic, payload))
