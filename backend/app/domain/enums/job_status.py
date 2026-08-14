from enum import StrEnum

class JobStatus(StrEnum):
    QUEUED = 'queued'
    CLONING = 'cloning'
    PARSING = 'parsing'
    ANALYZING = 'analyzing'
    BUILDING_GRAPH = 'building_graph'
    ANALYZING_RISKS = 'analyzing_risks'
    BUILDING_INDEX = 'building_index'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

VALID_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.QUEUED: {JobStatus.CLONING, JobStatus.CANCELLED},
    JobStatus.CLONING: {JobStatus.PARSING, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.PARSING: {JobStatus.ANALYZING, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.ANALYZING: {JobStatus.BUILDING_GRAPH, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.BUILDING_GRAPH: {JobStatus.ANALYZING_RISKS, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.ANALYZING_RISKS: {JobStatus.BUILDING_INDEX, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.BUILDING_INDEX: {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: {JobStatus.QUEUED},
    JobStatus.CANCELLED: {JobStatus.QUEUED},
}
