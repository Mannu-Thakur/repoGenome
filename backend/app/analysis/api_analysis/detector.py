from typing import List, Dict, Optional
import os

class FrameworkDetector:
    def __init__(self) -> None:
        self.manifest_indicators = {
            "fastapi": {"file": "pyproject.toml", "pattern": "fastapi"},
            "flask": {"file": "pyproject.toml", "pattern": "flask"},
            "django": {"file": "pyproject.toml", "pattern": "django"},
            "express": {"file": "package.json", "pattern": "express"},
            "nestjs": {"file": "package.json", "pattern": "@nestjs/core"},
            "spring_boot": {"file": "pom.xml", "pattern": "spring-boot-starter-web"},
            "gin": {"file": "go.mod", "pattern": "gin-gonic/gin"}
        }

    async def detect_frameworks(self, workspace_path: str) -> List[str]:
        detected = set()
        
        for root, _, files in os.walk(workspace_path):
            for file in files:
                for fw, indicator in self.manifest_indicators.items():
                    if file == indicator["file"]:
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                content = f.read()
                                if indicator["pattern"] in content:
                                    detected.add(fw)
                        except IOError:
                            pass
        
        return list(detected)
