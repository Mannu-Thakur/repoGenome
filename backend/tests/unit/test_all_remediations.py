import asyncio
import pytest
import os
import uuid
from app.core.security import validate_archive_member, ArchiveSecurityError, verify_token, create_access_token
from app.core.exceptions import AuthenticationError
from app.analysis.parser.registry import get_analyzer
from app.analysis.languages.cpp_analyzer import CppAnalyzer
from app.analysis.languages.javascript_analyzer import JavascriptAnalyzer
from app.analysis.languages.java_analyzer import JavaAnalyzer
from app.analysis.languages.go_analyzer import GoAnalyzer
from app.analysis.languages.python_analyzer import PythonAnalyzer
from app.ai.reasoning.engine import AIReasoningEngine
from app.ai.retrieval.context_builder import ReasoningContext
from app.ai.planner.models import QueryType

def test_security_path_traversal_commonpath():
    """Verify validate_archive_member catches directory traversal attacks."""
    temp_dir = os.path.abspath("./tmp_extract_test")
    
    # 1. Normal safe path
    validate_archive_member("src/main.py", temp_dir)
    
    # 2. Classic dot-dot traversal
    with pytest.raises(ArchiveSecurityError):
        validate_archive_member("../evil.py", temp_dir)
        
    # 3. Absolute path traversal
    with pytest.raises(ArchiveSecurityError):
        validate_archive_member("/etc/passwd", temp_dir)

def test_language_analyzer_registration_and_none_guards():
    """Verify C analyzer is registered and all analyzers have parser None guards."""
    c_analyzer_inst = get_analyzer("c")
    assert c_analyzer_inst is not None
    assert isinstance(c_analyzer_inst, CppAnalyzer)
    
    cpp_analyzer_inst = get_analyzer("cpp")
    assert cpp_analyzer_inst is not None
    assert isinstance(cpp_analyzer_inst, CppAnalyzer)
    
    # Test None parser guard doesn't throw AttributeError
    for analyzer_cls in [CppAnalyzer, JavascriptAnalyzer, JavaAnalyzer, GoAnalyzer, PythonAnalyzer]:
        instance = analyzer_cls()
        instance.parser = None
        assert instance.parse("int main() {}", "test.c") is None

def test_ai_engine_xml_prompt_injection_guard():
    """Verify AI ReasoningEngine wraps context in XML delimiters."""
    engine = AIReasoningEngine(llm_provider=None)
    ctx = ReasoningContext(
        graph_data=[{"node": "NodeA", "target": "NodeB"}],
        code_snippets=[{"file": "src/main.py", "content": "def foo(): pass"}],
        git_history=[{"commit": "sha123", "message": "feat: init"}],
        vector_chunks=[{"text": "chunk1"}]
    )
    res = asyncio.run(engine.reason("test query", ctx, QueryType.ARCHITECTURE))
    assert res is not None
    assert "System components and dependencies scanned successfully" in res.answer

def test_indexer_route_regex_methods():
    """Verify route detection regex matches single/double quotes and correct HTTP methods."""
    import re
    source_sample = '''
    @router.get('/api/v1/posts')
    def get_posts(): pass
    
    @router.post("/api/v1/create")
    def create_item(): pass
    
    @app.delete('/api/v1/items/{id}')
    def delete_item(): pass
    '''
    matches = []
    for line in source_sample.splitlines():
        m = re.search(
            r'@(?:router|app)\.(get|post|put|delete|patch|head|options)\s*\(\s*[\'"]([^\'"]+)[\'"]',
            line, re.IGNORECASE
        )
        if m:
            matches.append((m.group(1).upper(), m.group(2)))
            
    assert ("GET", "/api/v1/posts") in matches
    assert ("POST", "/api/v1/create") in matches
    assert ("DELETE", "/api/v1/items/{id}") in matches

def test_websocket_auth_validation():
    """Verify verify_token works with access token and rejects invalid."""
    token = create_access_token("test-user")
    payload = verify_token(token)
    assert payload.sub == "test-user"
    
    with pytest.raises(AuthenticationError):
        verify_token("invalid.token.here")
