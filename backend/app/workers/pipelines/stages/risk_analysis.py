import uuid
import networkx as nx
from app.analysis.architecture.algorithms import ArchitectureAlgorithms
from app.analysis.architecture.smell_detector import SmellDetector
from app.analysis.risk.calculator import RiskCalculator
from app.analysis.risk.policy import RiskPolicy
from app.analysis.risk.rules import RiskRuleEngine
from app.application.services.impact_service import _is_test_file
from app.domain.enums import FindingType, RiskLevel
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


def _map_finding_type(raw: str) -> FindingType:
    low = (raw or "").lower().replace(" ", "_").replace("-", "_")
    for member in FindingType:
        if member.value == low:
            return member
    return FindingType.ARCHITECTURE_HOTSPOT


def _map_risk_level(raw: str) -> RiskLevel:
    low = (raw or "medium").lower()
    if low == "critical":
        return RiskLevel.CRITICAL
    if low == "high":
        return RiskLevel.HIGH
    if low == "low":
        return RiskLevel.LOW
    return RiskLevel.MEDIUM


class RiskAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        graph: nx.DiGraph = context.data.get("graph") or nx.DiGraph()
        symbols: list[dict] = context.data.get("symbols") or []
        git_churn: dict = context.data.get("git_churn") or {}
        session = context.data.get("db_session")
        version_id = context.repository_version_id

        algos = ArchitectureAlgorithms(graph)
        smells = SmellDetector(graph, algos).run_all() if graph.number_of_nodes() > 0 else []
        calculator = RiskCalculator(RiskPolicy(), RiskRuleEngine())
        fan_in = algos.compute_fan_in() if graph.number_of_nodes() > 0 else {}
        fan_out = algos.compute_fan_out() if graph.number_of_nodes() > 0 else {}
        centrality = (
            algos.compute_betweenness_centrality()
            if 1 < graph.number_of_nodes() <= 250
            else {}
        )

        sym_by_id = {str(s["id"]): s for s in symbols}
        all_files = [str(p) for p in (context.data.get("files") or [])]
        test_files = [p.lower() for p in all_files if _is_test_file(p)]

        findings: list[dict] = []
        for smell in smells:
            node_key = str(smell.node)
            sym_info = sym_by_id.get(node_key)
            target_name = sym_info["name"] if sym_info else node_key
            target_id = sym_info["file_path"] if sym_info else node_key
            description = smell.description.replace(node_key, target_name) if sym_info else smell.description
            findings.append(
                {
                    "finding_type": _map_finding_type(smell.smell_type),
                    "severity": _map_risk_level(smell.severity),
                    "score": 75.0 if smell.severity.lower() == "high" else (45.0 if smell.severity.lower() == "medium" else 20.0),
                    "target_type": "SYMBOL",
                    "target_id": target_id,
                    "target_name": target_name,
                    "description": description,
                    "explanation": description,
                    "evidence": {"smell_type": smell.smell_type, "symbol_id": node_key},
                    "recommendations": [f"Refactor {smell.smell_type.lower()} to reduce coupling."],
                    "graph_node_id": node_key,
                }
            )

        for sym in symbols:
            sid = str(sym["id"])
            churn_obj = git_churn.get(sym["file_path"])
            churn_score = float(getattr(churn_obj, "commit_count", 0)) if churn_obj else 0.0
            sym_name_low = sym["name"].lower()
            file_stem = sym["file_path"].rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
            has_matching_test = any(
                (sym_name_low and sym_name_low in tf) or (file_stem and file_stem in tf)
                for tf in test_files
            )
            test_coverage_est = 0.8 if has_matching_test else 0.2
            summary = calculator.calculate_risk(
                target_id=sym["file_path"],
                target_type="SYMBOL",
                metrics={
                    "complexity": float(sym.get("complexity", 1)),
                    "churn": churn_score,
                    "fan_in": float(fan_in.get(sid, 0)),
                    "fan_out": float(fan_out.get(sid, 0)),
                    "centrality": float(centrality.get(sid, 0.0)),
                    "test_coverage": test_coverage_est,
                },
            )
            for finding in summary.findings:
                findings.append(
                    {
                        "finding_type": _map_finding_type(finding.finding_type),
                        "severity": _map_risk_level(finding.severity),
                        "score": round(summary.overall_risk_score, 2),
                        "target_type": "FILE",
                        "target_id": sym["file_path"],
                        "target_name": sym["name"],
                        "description": finding.description,
                        "explanation": summary.explanations.details,
                        "evidence": {
                            **summary.explanations.factors,
                            "centrality": round(float(centrality.get(sid, 0.0)), 4),
                        },
                        "recommendations": ["Decompose complex logic and review callers."],
                        "graph_node_id": sid,
                    }
                )

        if session is not None and version_id and findings:
            from app.domain.models import RiskFinding

            version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
            for f in findings:
                session.add(
                    RiskFinding(
                        id=uuid.uuid4(),
                        repository_version_id=version_uuid,
                        **f,
                    )
                )
            await session.flush()

        context.data["risks"] = findings
        return StageResult(success=True, message=f"Detected {len(findings)} risk findings")
