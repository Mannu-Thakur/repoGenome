"""Unit tests for Symbol Extractor."""
from app.analysis.symbols.extractor import SymbolExtractor
from app.analysis.symbols.models import SymbolType


def test_symbol_extractor_python():
    with open("tests/fixtures/python/fastapi_app.py", "r", encoding="utf8") as f:
        source_code = f.read()
        
    parsed_file = SymbolExtractor.extract(source_code, "tests/fixtures/python/fastapi_app.py", "v1")
    
    assert parsed_file.language == "python"
    assert len(parsed_file.symbols) == 2
    assert {s.name for s in parsed_file.symbols} == {"get_users", "create_user"}
    assert all(s.symbol_type == SymbolType.FUNCTION for s in parsed_file.symbols)
    
    assert len(parsed_file.imports) == 1
    assert parsed_file.imports[0].target_module == "fastapi"
