from enum import StrEnum

class QueryType(StrEnum):
    ARCHITECTURE = 'architecture'
    CODE = 'code'
    IMPACT = 'impact'
    DEPENDENCY = 'dependency'
    GIT = 'git'
    RISK = 'risk'
    DEBUGGING = 'debugging'
    GENERAL = 'general'
