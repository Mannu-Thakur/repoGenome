from typing import List
import os

class EventDetector:
    def __init__(self) -> None:
        self.event_frameworks = {
            "celery": {"file": "pyproject.toml", "pattern": "celery"},
            "kafka-python": {"file": "pyproject.toml", "pattern": "kafka-python"},
            "pika": {"file": "pyproject.toml", "pattern": "pika"},  # RabbitMQ
            "redis": {"file": "pyproject.toml", "pattern": "redis"},
            "boto3": {"file": "pyproject.toml", "pattern": "boto3"} # SQS
        }

    async def detect_event_frameworks(self, workspace_path: str) -> List[str]:
        detected = set()
        
        for root, _, files in os.walk(workspace_path):
            for file in files:
                for fw, indicator in self.event_frameworks.items():
                    if file == indicator["file"]:
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                content = f.read()
                                if indicator["pattern"] in content:
                                    # Normalize some names
                                    if fw == "kafka-python":
                                        detected.add("kafka")
                                    elif fw == "pika":
                                        detected.add("rabbitmq")
                                    elif fw == "boto3":
                                        detected.add("sqs")
                                    else:
                                        detected.add(fw)
                        except IOError:
                            pass
                            
        return list(detected)
