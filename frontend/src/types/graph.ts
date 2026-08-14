export enum NodeLabel {
  CLASS = 'CLASS',
  FUNCTION = 'FUNCTION',
  METHOD = 'METHOD',
  VARIABLE = 'VARIABLE',
  MODULE = 'MODULE',
  INTERFACE = 'INTERFACE',
  TYPE = 'TYPE'
}

export enum RelationshipType {
  CALLS = 'CALLS',
  DEPENDS_ON = 'DEPENDS_ON',
  IMPLEMENTS = 'IMPLEMENTS',
  EXTENDS = 'EXTENDS',
  CONTAINS = 'CONTAINS',
  IMPORTS = 'IMPORTS'
}

export interface GraphNode {
  id: string;
  label: NodeLabel;
  name: string;
  filepath: string;
  startLine: number;
  endLine: number;
  properties?: Record<string, any>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: RelationshipType;
  properties?: Record<string, any>;
}

export interface GraphSummary {
  nodeCount: number;
  edgeCount: number;
  labelsDistribution: Record<string, number>;
  relationshipsDistribution: Record<string, number>;
}

export interface GraphPath {
  nodes: GraphNode[];
  edges: GraphEdge[];
}
