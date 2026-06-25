import time
import logging
from typing import Callable, Any

logger = logging.getLogger("agent_system")

class CircuitBreakerOpenException(Exception):
    pass

class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 2, recovery_timeout: float = 30.0):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = "CLOSED"  # CLOSED, OPEN, HALF-OPEN
        self.last_state_change = time.time()

    def __call__(self, func: Callable[..., Any]) -> Callable[..., Any]:
        def wrapper(*args, **kwargs):
            now = time.time()
            if self.state == "OPEN":
                if now - self.last_state_change > self.recovery_timeout:
                    logger.info(f"Circuit Breaker [{self.name}] transitioning from OPEN to HALF-OPEN")
                    self.state = "HALF-OPEN"
                    self.last_state_change = now
                else:
                    cooldown_remaining = int(self.recovery_timeout - (now - self.last_state_change))
                    raise CircuitBreakerOpenException(
                        f"Circuit Breaker [{self.name}] is OPEN due to repeated failures. Requests are temporarily blocked. Cooldown remaining: {cooldown_remaining}s."
                    )
            
            try:
                result = func(*args, **kwargs)
                
                # Reset circuit state on success
                if self.state == "HALF-OPEN":
                    logger.info(f"Circuit Breaker [{self.name}] trial request succeeded. Transitioning to CLOSED.")
                    self.state = "CLOSED"
                    self.failure_count = 0
                    self.last_state_change = now
                elif self.state == "CLOSED":
                    self.failure_count = 0
                    
                return result
            except Exception as e:
                # Do not count validation errors or client-side bad inputs as system failures if we can distinguish, 
                # but any other exception (e.g. API restricted, network timeouts) is a system failure.
                self.failure_count += 1
                logger.warning(f"Circuit Breaker [{self.name}] failure count: {self.failure_count}/{self.failure_threshold}. Error: {e}")
                
                if self.state in ("CLOSED", "HALF-OPEN") and self.failure_count >= self.failure_threshold:
                    logger.error(f"Circuit Breaker [{self.name}] threshold reached. Transitioning to OPEN.")
                    self.state = "OPEN"
                    self.last_state_change = now
                
                raise e
        return wrapper

# Global circuit breaker instance for LLM Workflows
llm_circuit_breaker = CircuitBreaker("LLM-Workflow-Breaker", failure_threshold=2, recovery_timeout=30.0)

# Global circuit breaker instance for Database Operations
db_circuit_breaker = CircuitBreaker("Database-Breaker", failure_threshold=3, recovery_timeout=20.0)

# Global circuit breaker instance for Vector DB (Chroma) Operations
chroma_circuit_breaker = CircuitBreaker("Chroma-Breaker", failure_threshold=3, recovery_timeout=20.0)
