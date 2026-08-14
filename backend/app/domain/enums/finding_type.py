from enum import StrEnum

class FindingType(StrEnum):
    CIRCULAR_DEPENDENCY = 'circular_dependency'
    GOD_CLASS = 'god_class'
    HIGH_FAN_OUT = 'high_fan_out'
    HIGH_FAN_IN = 'high_fan_in'
    DEAD_MODULE = 'dead_module'
    LAYER_VIOLATION = 'layer_violation'
    ARCHITECTURE_HOTSPOT = 'architecture_hotspot'
    LOW_TEST_COVERAGE = 'low_test_coverage'
    HIGH_COUPLING = 'high_coupling'
    UNSTABLE_MODULE = 'unstable_module'
    BUS_FACTOR_RISK = 'bus_factor_risk'
    EXCESSIVE_COMPLEXITY = 'excessive_complexity'
    ORPHANED_FILE = 'orphaned_file'
    DUPLICATE_DEPENDENCY = 'duplicate_dependency'
