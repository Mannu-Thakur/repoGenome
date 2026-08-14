import pytest
import uuid
from fastapi.testclient import TestClient
from app.main import app

def test_full_system_hardening():
    with TestClient(app) as client:
        # 1. Health Check
        res = client.get('/health')
        assert res.status_code == 200
        assert res.json() == {"status": "healthy"}

        # 2. List Repositories (Auto-indexed default repo)
        res = client.get('/api/v1/repositories')
        assert res.status_code == 200
        repos = res.json()
        assert len(repos) >= 1
        default_repo = repos[0]
        repo_id = default_repo['id']

        # 3. Graph Nodes & Edges
        res = client.get(f'/api/v1/repositories/{repo_id}/graph/nodes')
        assert res.status_code == 200
        graph_data = res.json()
        assert "nodes" in graph_data
        assert "edges" in graph_data
        assert len(graph_data["nodes"]) > 0

        # 4. Graph Summary
        res = client.get(f'/api/v1/repositories/{repo_id}/graph/summary')
        assert res.status_code == 200
        summary = res.json()
        assert summary.get("nodes", 0) > 0

        # 5. Dependency Matrix
        res = client.get(f'/api/v1/repositories/{repo_id}/dependencies')
        assert res.status_code == 200
        matrix = res.json()
        assert isinstance(matrix, list)

        # 6. Risk Findings
        res = client.get(f'/api/v1/repositories/{repo_id}/risks')
        assert res.status_code == 200
        risks = res.json()
        assert isinstance(risks, list)

        # 7. Impact Analysis
        res = client.post(f'/api/v1/repositories/{repo_id}/impact-analysis', json={
            "target": "AuthService",
            "depth": 3
        })
        assert res.status_code == 200
        impact_data = res.json()
        assert "score" in impact_data
        assert "affected_components" in impact_data

        # 8. AI Chat Assistant
        res = client.post(f'/api/v1/repositories/{repo_id}/chat/sessions')
        assert res.status_code == 200
        session_data = res.json()
        session_id = session_data['session_id']

        res = client.post(f'/api/v1/chat/sessions/{session_id}/messages', json={
            "message": "Where is user authentication handled?"
        })
        if res.status_code != 200:
            print("CHAT ERROR RESPONSE:", res.json())
        assert res.status_code == 200
        ai_resp = res.json()
        assert "answer" in ai_resp
        assert "confidence" in ai_resp

        # 9. Create New Repository via API
        res = client.post('/api/v1/repositories', json={
            "name": "test-connected-repo",
            "source_type": "github",
            "source_url": "https://github.com/test/repo"
        })
        assert res.status_code == 200
        new_repo = res.json()
        assert new_repo['name'] == "test-connected-repo"

        # 10. Create & Index User Repository via GitHub URL
        res = client.post('/api/v1/repositories', json={
            "name": "Agentic_AI_assistant",
            "source_type": "github",
            "source_url": "https://github.com/Mannu-Thakur/Agentic_AI_assistant"
        })
        assert res.status_code == 200
        user_repo = res.json()
        assert user_repo['name'] == "Agentic_AI_assistant"
        assert "stats" in user_repo

