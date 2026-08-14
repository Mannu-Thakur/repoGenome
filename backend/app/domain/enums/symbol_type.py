from enum import StrEnum

class SymbolType(StrEnum):
    FUNCTION = 'function'
    METHOD = 'method'
    CLASS = 'class'
    INTERFACE = 'interface'
    ENUM = 'enum'
    TYPE_ALIAS = 'type_alias'
    CONSTANT = 'constant'
    VARIABLE = 'variable'
    MODULE = 'module'
    PACKAGE = 'package'
    DECORATOR = 'decorator'
    ROUTE_HANDLER = 'route_handler'
    ORM_MODEL = 'orm_model'
    TEST_FUNCTION = 'test_function'
    TEST_CLASS = 'test_class'
