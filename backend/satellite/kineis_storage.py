from collections import deque
from datetime import datetime, timezone
from threading import Lock
from .kineis_decoder import decode_payload

messages = deque(maxlen=1000)
lock = Lock()


def store_message(payload, device_id='unknown', source='simulation'):
    message = dict(device_id=device_id, source=source,
                   received_at=datetime.now(timezone.utc).isoformat(),
                   raw_payload=payload, **decode_payload(payload))
    with lock:
        messages.append(message)
    return message


def get_latest():
    with lock:
        return messages[-1] if messages else None


def get_history():
    with lock:
        return list(messages)
