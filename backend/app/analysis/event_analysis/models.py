import uuid
from dataclasses import dataclass, field
from typing import List

@dataclass
class EventChannelData:
    channel_id: uuid.UUID
    channel_name: str
    framework: str

@dataclass
class EventProducer:
    producer_id: uuid.UUID
    channel_id: uuid.UUID
    file_path: str
    line_number: int
    payload_schema: str = "unknown"

@dataclass
class EventConsumer:
    consumer_id: uuid.UUID
    channel_id: uuid.UUID
    file_path: str
    line_number: int
    handler_name: str
