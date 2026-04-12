"""
MedFlow AI - Circuit Breaker
=============================
Prevents catastrophic cascading failures when agents are repeatedly unresponsive.
Implements the CLOSED -> OPEN -> HALF_OPEN state machine transition.
"""

import time
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout_seconds: float = 30.0
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout_seconds
        
        # Capability -> failures / state
        self._failures: Dict[str, int] = {}
        self._states: Dict[str, str] = {}
        self._last_failure_time: Dict[str, float] = {}

    def is_allowed(self, capability: str) -> bool:
        state = self._states.get(capability, "CLOSED")
        
        if state == "CLOSED":
            return True
            
        if state == "OPEN":
            # Check if recovery timeout has passed
            last_fail = self._last_failure_time.get(capability, 0.0)
            if time.time() - last_fail > self.recovery_timeout:
                logger.warning(f"Circuit for '{capability}' transitioning OPEN -> HALF_OPEN")
                self._states[capability] = "HALF_OPEN"
                return True
            return False
            
        # HALF_OPEN: allow 1 request to pass and test the waters
        if state == "HALF_OPEN":
            return True
            
        return True

    def record_success(self, capability: str) -> None:
        if self._states.get(capability, "CLOSED") in ["HALF_OPEN", "OPEN"]:
            logger.info(f"Circuit for '{capability}' recovered! Transitioning to CLOSED.")
        self._failures[capability] = 0
        self._states[capability] = "CLOSED"

    def record_failure(self, capability: str) -> None:
        state = self._states.get(capability, "CLOSED")
        
        if state == "HALF_OPEN":
            logger.error(f"Circuit for '{capability}' failed during HALF_OPEN. Transitioning back to OPEN.")
            self._states[capability] = "OPEN"
            self._last_failure_time[capability] = time.time()
            return

        # Regular CLOSED failure accumulation
        fails = self._failures.get(capability, 0) + 1
        self._failures[capability] = fails
        
        if fails >= self.failure_threshold:
            logger.error(f"Circuit for '{capability}' tripped! Transitioning CLOSED -> OPEN.")
            self._states[capability] = "OPEN"
            self._last_failure_time[capability] = time.time()

circuit_breaker = CircuitBreaker()
