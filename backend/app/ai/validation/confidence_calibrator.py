import structlog

logger = structlog.get_logger(__name__)

class ConfidenceCalibrator:
    def __init__(self) -> None:
        pass

    def calibrate(self, is_valid: bool, unverified_claims: list[str], base_confidence: float = 0.9) -> float:
        logger.info("Calibrating confidence", is_valid=is_valid, unverified_count=len(unverified_claims))
        if is_valid:
            return base_confidence
        
        penalty = len(unverified_claims) * 0.1
        final_confidence = max(0.1, base_confidence - penalty)
        return round(final_confidence, 2)
