from typing import List, Dict
import os

class DatabaseDetector:
    def __init__(self) -> None:
        self.orm_indicators = {
            "sqlalchemy": {"file": "pyproject.toml", "pattern": "sqlalchemy"},
            "prisma": {"file": "schema.prisma", "pattern": "datasource db"},
            "hibernate": {"file": "pom.xml", "pattern": "hibernate"},
            "gorm": {"file": "go.mod", "pattern": "gorm.io/gorm"}
        }

    async def detect_database_frameworks(self, workspace_path: str) -> List[str]:
        detected = set()
        
        for root, _, files in os.walk(workspace_path):
            for file in files:
                for fw, indicator in self.orm_indicators.items():
                    if file == indicator["file"]:
                        if indicator["file"] == "schema.prisma":
                            detected.add("prisma")
                            continue
                            
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                content = f.read()
                                if indicator["pattern"] in content:
                                    detected.add(fw)
                        except IOError:
                            pass
                            
        return list(detected)
