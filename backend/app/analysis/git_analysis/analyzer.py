from typing import List, Dict, Set, Optional
from datetime import datetime
from app.analysis.git_analysis.models import CommitData, FileChurn, HotspotScore, ContributorInfo

class GitAnalysisAggregator:
    def __init__(self) -> None:
        pass

    def aggregate_commit_history(self, commits: List[CommitData]) -> List[CommitData]:
        return sorted(commits, key=lambda c: c.timestamp, reverse=True)

    def calculate_file_churn(self, commits: List[CommitData], file_stats_map: dict[str, dict[str, dict[str, int]]]) -> Dict[str, FileChurn]:
        churn_map: Dict[str, FileChurn] = {}
        for commit in commits:
            for file_path in commit.files_changed:
                if file_path not in churn_map:
                    churn_map[file_path] = FileChurn(
                        file_path=file_path,
                        commit_count=0,
                        lines_added=0,
                        lines_deleted=0
                    )
                
                churn_map[file_path].commit_count += 1
                churn_map[file_path].authors.add(commit.author_email)
                
                # Fetch lines added/deleted from stats map if available
                stats = file_stats_map.get(commit.commit_hash, {}).get(file_path, {"added": 0, "deleted": 0})
                churn_map[file_path].lines_added += stats.get("added", 0)
                churn_map[file_path].lines_deleted += stats.get("deleted", 0)
                
        return churn_map

    def calculate_author_concentration(self, churn_map: Dict[str, FileChurn]) -> Dict[str, float]:
        concentration_map: Dict[str, float] = {}
        for file_path, churn in churn_map.items():
            if not churn.authors:
                concentration_map[file_path] = 0.0
            else:
                concentration_map[file_path] = 1.0 / len(churn.authors)
        return concentration_map

    def calculate_hotspot_scores(self, churn_map: Dict[str, FileChurn], complexity_map: Dict[str, float]) -> List[HotspotScore]:
        hotspots: List[HotspotScore] = []
        
        if not churn_map:
            return hotspots
            
        max_churn = max((c.commit_count for c in churn_map.values()), default=1)
        max_complexity = max((complexity_map.get(f, 0.0) for f in churn_map.keys()), default=1.0)
        
        if max_churn == 0:
            max_churn = 1
        if max_complexity == 0:
            max_complexity = 1.0
        
        for file_path, churn in churn_map.items():
            complexity = complexity_map.get(file_path, 0.0)
            
            normalized_churn = float(churn.commit_count) / max_churn
            normalized_complexity = complexity / max_complexity
            
            combined = normalized_churn * normalized_complexity
            
            hotspots.append(
                HotspotScore(
                    file_path=file_path,
                    churn_score=normalized_churn,
                    complexity_score=normalized_complexity,
                    combined_score=combined
                )
            )
            
        hotspots.sort(key=lambda h: h.combined_score, reverse=True)
        return hotspots
