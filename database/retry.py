"""
Retry decorator for handling SQLite database lock errors
Implements exponential backoff for transient concurrency issues
"""
import time
import sqlite3
from functools import wraps
from typing import Callable, TypeVar, Any
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')


def retry_on_locked(
    max_attempts: int = 5,
    initial_delay: float = 0.1,
    backoff_factor: float = 2.0,
    max_delay: float = 5.0,
    exceptions: tuple = (sqlite3.OperationalError,)
):
    """
    Decorator to retry database operations on lock errors
    
    Uses exponential backoff: delay = min(initial_delay * (backoff_factor ** attempt), max_delay)
    
    Args:
        max_attempts: Maximum number of retry attempts (default: 5)
        initial_delay: Initial retry delay in seconds (default: 0.1)
        backoff_factor: Multiplier for delay between retries (default: 2.0)
        max_delay: Maximum delay between retries (default: 5.0)
        exceptions: Tuple of exceptions to catch and retry (default: sqlite3.OperationalError)
    
    Usage:
        @retry_on_locked(max_attempts=3)
        def save_to_database(data):
            conn.execute("INSERT INTO table VALUES (?)", (data,))
    
    Returns:
        Decorated function with retry logic
    """
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None
            
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                    
                except exceptions as e:
                    error_msg = str(e).lower()
                    
                    # Check if it's a database locked error
                    if "database is locked" in error_msg or "locked" in error_msg:
                        last_exception = e
                        
                        if attempt < max_attempts:
                            logger.warning(
                                f"Database locked on attempt {attempt}/{max_attempts} "
                                f"in {func.__name__}, retrying in {delay:.2f}s..."
                            )
                            time.sleep(min(delay, max_delay))
                            delay *= backoff_factor
                            continue
                        else:
                            logger.error(
                                f"Database locked after {max_attempts} attempts "
                                f"in {func.__name__}, giving up"
                            )
                    else:
                        # Not a lock error, re-raise immediately
                        logger.error(f"Database error in {func.__name__}: {e}")
                        raise
                
                except Exception as e:
                    # Unexpected exception, re-raise
                    logger.error(f"Unexpected error in {func.__name__}: {e}")
                    raise
            
            # All retries exhausted
            raise sqlite3.OperationalError(
                f"Failed after {max_attempts} attempts in {func.__name__}: {last_exception}"
            )
        
        return wrapper
    return decorator


def retry_on_any_error(
    max_attempts: int = 3,
    initial_delay: float = 0.5,
    backoff_factor: float = 2.0,
    max_delay: float = 10.0
):
    """
    Decorator to retry on any exception (use sparingly)
    
    Args:
        max_attempts: Maximum number of retry attempts
        initial_delay: Initial retry delay in seconds
        backoff_factor: Multiplier for delay between retries
        max_delay: Maximum delay between retries
    
    Returns:
        Decorated function with retry logic
    """
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None
            
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                    
                except Exception as e:
                    last_exception = e
                    
                    if attempt < max_attempts:
                        logger.warning(
                            f"Error on attempt {attempt}/{max_attempts} "
                            f"in {func.__name__}: {e}, retrying in {delay:.2f}s..."
                        )
                        time.sleep(min(delay, max_delay))
                        delay *= backoff_factor
                    else:
                        logger.error(
                            f"Failed after {max_attempts} attempts in {func.__name__}: {e}"
                        )
                        raise
            
            # Shouldn't reach here, but just in case
            raise last_exception
        
        return wrapper
    return decorator


class RetryContext:
    """
    Context manager for manual retry logic with exponential backoff
    
    Usage:
        retry_ctx = RetryContext(max_attempts=5)
        for attempt in retry_ctx:
            try:
                # Your database operation
                conn.execute("INSERT ...")
                break  # Success, exit retry loop
            except sqlite3.OperationalError as e:
                if "locked" in str(e).lower():
                    retry_ctx.handle_error(e)
                else:
                    raise
    """
    
    def __init__(
        self,
        max_attempts: int = 5,
        initial_delay: float = 0.1,
        backoff_factor: float = 2.0,
        max_delay: float = 5.0
    ):
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.backoff_factor = backoff_factor
        self.max_delay = max_delay
        
        self.current_attempt = 0
        self.delay = initial_delay
        self.last_error = None
    
    def __iter__(self):
        """Iterator for retry loop"""
        self.current_attempt = 0
        self.delay = self.initial_delay
        return self
    
    def __next__(self):
        """Get next attempt"""
        self.current_attempt += 1
        
        if self.current_attempt > self.max_attempts:
            if self.last_error:
                raise sqlite3.OperationalError(
                    f"Failed after {self.max_attempts} attempts: {self.last_error}"
                )
            raise StopIteration
        
        return self.current_attempt
    
    def handle_error(self, error: Exception):
        """
        Handle error and apply backoff delay
        
        Args:
            error: The exception that occurred
        """
        self.last_error = error
        
        if self.current_attempt < self.max_attempts:
            sleep_time = min(self.delay, self.max_delay)
            logger.warning(
                f"Retry attempt {self.current_attempt}/{self.max_attempts}, "
                f"sleeping {sleep_time:.2f}s..."
            )
            time.sleep(sleep_time)
            self.delay *= self.backoff_factor


# Convenience function for immediate retry
def execute_with_retry(
    func: Callable[..., T],
    *args,
    max_attempts: int = 5,
    **kwargs
) -> T:
    """
    Execute function with retry logic (functional approach)
    
    Args:
        func: Function to execute
        *args: Positional arguments for func
        max_attempts: Maximum retry attempts
        **kwargs: Keyword arguments for func
    
    Returns:
        Function result
    
    Usage:
        result = execute_with_retry(
            lambda: conn.execute("INSERT INTO ..."),
            max_attempts=3
        )
    """
    @retry_on_locked(max_attempts=max_attempts)
    def wrapped():
        return func(*args, **kwargs)
    
    return wrapped()


if __name__ == "__main__":
    # Example usage and testing
    logging.basicConfig(level=logging.INFO)
    
    # Test 1: Decorator usage
    @retry_on_locked(max_attempts=3, initial_delay=0.1)
    def test_database_operation(should_fail: bool = False):
        """Test function that simulates database lock"""
        if should_fail:
            raise sqlite3.OperationalError("database is locked")
        return "Success!"
    
    print("Test 1: Successful operation")
    result = test_database_operation(should_fail=False)
    print(f"Result: {result}\n")
    
    print("Test 2: Failed operation with retries")
    try:
        result = test_database_operation(should_fail=True)
    except sqlite3.OperationalError as e:
        print(f"Expected failure: {e}\n")
    
    # Test 3: Context manager usage
    print("Test 3: Context manager")
    retry_ctx = RetryContext(max_attempts=3, initial_delay=0.1)
    
    attempt_count = 0
    for attempt in retry_ctx:
        try:
            print(f"  Attempt {attempt}")
            attempt_count += 1
            
            if attempt_count < 2:
                raise sqlite3.OperationalError("database is locked")
            
            print(f"  Success on attempt {attempt}")
            break
            
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower():
                retry_ctx.handle_error(e)
            else:
                raise
    
    print("\nTest 4: Functional approach")
    result = execute_with_retry(
        lambda: "Executed successfully!",
        max_attempts=2
    )
    print(f"Result: {result}")
