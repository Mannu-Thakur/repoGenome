"""Unit tests for Python analyzer."""
import pytest
from app.analysis.languages.python_analyzer import PythonAnalyzer
from app.analysis.symbols.models import SymbolType


def test_python_analyzer_simple_service():
    analyzer = PythonAnalyzer()
    
    with open("tests/fixtures/python/simple_service.py", "r", encoding="utf8") as f:
        source_code = f.read()
        
    tree = analyzer.parse(source_code, "tests/fixtures/python/simple_service.py")
    symbols = analyzer.extract_symbols(tree, source_code, "tests/fixtures/python/simple_service.py", "v1")
    
    class_symbols = [s for s in symbols if s.symbol_type == SymbolType.CLASS]
    assert len(class_symbols) == 1
    assert class_symbols[0].name == "UserService"
    
    method_symbols = [s for s in symbols if s.symbol_type == SymbolType.METHOD]
    assert len(method_symbols) == 2
    assert {"__init__", "get_user"} == {s.name for s in method_symbols}
    assert all(s.parent_name == "UserService" for s in method_symbols)
    
    func_symbols = [s for s in symbols if s.symbol_type == SymbolType.FUNCTION]
    assert len(func_symbols) == 1
    assert func_symbols[0].name == "global_helper"
    assert func_symbols[0].parent_name is None
