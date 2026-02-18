import time
import logging
from functools import wraps

class RateLimiter:
    """
    Rate limiter with configurable delays and backoff strategy.
    """
    
    def __init__(self, requests_per_minute=30, delay_between_requests=2.0):
        self.requests_per_minute = requests_per_minute
        self.delay_between_requests = delay_between_requests
        self.last_request_time = 0
        self.logger = logging.getLogger(__name__)
    
    def wait_if_needed(self):
        """Apply rate limiting delay."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.delay_between_requests:
            wait_time = self.delay_between_requests - time_since_last
            self.logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            time.sleep(wait_time)
        
        self.last_request_time = time.time()
    
    def rate_limited(self, func):
        """Decorator to apply rate limiting to functions."""
        @wraps(func)
        def wrapper(*args, **kwargs):
            self.wait_if_needed()
            return func(*args, **kwargs)
        return wrapper