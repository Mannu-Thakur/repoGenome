from enum import StrEnum

class RelationshipType(StrEnum):
    CALLS = 'CALLS'
    IMPORTS = 'IMPORTS'
    EXTENDS = 'EXTENDS'
    IMPLEMENTS = 'IMPLEMENTS'
    USES = 'USES'
    READS_FROM = 'READS_FROM'
    WRITES_TO = 'WRITES_TO'
    PUBLISHES = 'PUBLISHES'
    SUBSCRIBES_TO = 'SUBSCRIBES_TO'
    TESTS = 'TESTS'
    EXPOSES = 'EXPOSES'
    DEPENDS_ON = 'DEPENDS_ON'
    CONTAINS = 'CONTAINS'
    DECLARES = 'DECLARES'
    MODIFIED_IN = 'MODIFIED_IN'
    HANDLED_BY = 'HANDLED_BY'

RELATIONSHIP_WEIGHTS: dict[RelationshipType, float] = {
    RelationshipType.CALLS: 1.0,
    RelationshipType.IMPORTS: 0.7,
    RelationshipType.USES: 0.8,
    RelationshipType.PUBLISHES: 0.9,
    RelationshipType.SUBSCRIBES_TO: 0.9,
    RelationshipType.READS_FROM: 0.8,
    RelationshipType.WRITES_TO: 1.0,
    RelationshipType.TESTS: 0.6,
    RelationshipType.EXTENDS: 0.95,
    RelationshipType.IMPLEMENTS: 0.85,
    RelationshipType.DEPENDS_ON: 0.75,
    RelationshipType.EXPOSES: 0.8,
    RelationshipType.HANDLED_BY: 0.9,
    RelationshipType.CONTAINS: 0.5,
    RelationshipType.DECLARES: 0.6,
    RelationshipType.MODIFIED_IN: 0.3,
}
