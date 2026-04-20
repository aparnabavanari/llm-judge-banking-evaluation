"""
Connection pooling for SQLite with thread-safe access
Manages pool of database connections for concurrent operations
"""
import sqlite3
from queue import Queue, Empty, Full
from threading import Lock
from contextlib import contextmanager
from typing import Optional, Generator
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class SQLiteConnectionPool:
    """
    Thread-safe connection pool for SQLite
    Manages reusable connections with proper timeout handling
    """
    
    def __init__(
        self,
        db_path: str,
        pool_size: int = 5,
        timeout: float = 30.0,
        check_same_thread: bool = False
    ):
        """
        Initialize connection pool
        
        Args:
            db_path: Path to SQLite database file
            pool_size: Number of connections in pool
            timeout: Connection timeout in seconds
            check_same_thread: SQLite thread check (False for multi-threading)
        """
        self.db_path = str(Path(db_path).absolute())
        self.pool_size = pool_size
        self.timeout = timeout
        self.check_same_thread = check_same_thread
        
        self._pool: Queue = Queue(maxsize=pool_size)
        self._lock = Lock()
        self._closed = False
        
        logger.info(
            f"Initializing connection pool: "
            f"db={self.db_path}, pool_size={pool_size}, timeout={timeout}s"
        )
        
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Pre-create connections for the pool"""
        for i in range(self.pool_size):
            try:
                conn = self._create_connection()
                self._pool.put(conn)
                logger.debug(f"Created connection {i+1}/{self.pool_size}")
            except Exception as e:
                logger.error(f"Failed to create connection {i+1}: {e}")
                raise
        
        logger.info(f"Connection pool initialized with {self.pool_size} connections")
    
    def _create_connection(self) -> sqlite3.Connection:
        """
        Create optimally configured connection
        
        Returns:
            Configured sqlite3.Connection
        """
        conn = sqlite3.connect(
            self.db_path,
            timeout=self.timeout,
            check_same_thread=self.check_same_thread,
            isolation_level=None  # Auto-commit mode for better concurrency
        )
        
        # Row factory for dict-like access
        conn.row_factory = sqlite3.Row
        
        # Enable WAL mode
        conn.execute("PRAGMA journal_mode=WAL")
        
        # Performance optimizations
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-32000")  # 32MB per connection
        conn.execute("PRAGMA temp_store=MEMORY")
        
        # Enable foreign keys
        conn.execute("PRAGMA foreign_keys=ON")
        
        return conn
    
    def get_connection(
        self,
        block: bool = True,
        timeout: Optional[float] = None
    ) -> sqlite3.Connection:
        """
        Get connection from pool
        
        Args:
            block: Whether to wait for available connection
            timeout: Max wait time (uses pool timeout if None)
            
        Returns:
            Database connection from pool
            
        Raises:
            RuntimeError: If no connection available after timeout
        """
        if self._closed:
            raise RuntimeError("Connection pool is closed")
        
        wait_timeout = timeout if timeout is not None else self.timeout
        
        try:
            conn = self._pool.get(block=block, timeout=wait_timeout)
            
            # Test if connection is still valid
            try:
                conn.execute("SELECT 1")
                return conn
            except sqlite3.Error:
                # Connection broken, create new one
                logger.warning("Connection broken, creating new connection")
                conn.close()
                return self._create_connection()
                
        except Empty:
            raise RuntimeError(
                f"No available connections in pool after {wait_timeout}s. "
                f"Consider increasing pool_size (current: {self.pool_size})"
            )
    
    def return_connection(self, conn: sqlite3.Connection):
        """
        Return connection to pool
        
        Args:
            conn: Connection to return
        """
        if self._closed:
            conn.close()
            return
        
        try:
            # Verify connection is still valid
            conn.execute("SELECT 1")
            
            # Rollback any uncommitted transactions
            try:
                conn.rollback()
            except sqlite3.Error:
                pass  # No active transaction
            
            # Return to pool
            self._pool.put(conn, block=False)
            
        except sqlite3.Error as e:
            # Connection broken, create replacement
            logger.warning(f"Connection broken on return: {e}")
            conn.close()
            try:
                new_conn = self._create_connection()
                self._pool.put(new_conn, block=False)
            except Full:
                # Pool is full, close the new connection
                new_conn.close()
        except Full:
            # Pool is full (shouldn't happen), close connection
            logger.warning("Pool full, closing extra connection")
            conn.close()
    
    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        """
        Context manager for getting and returning connections
        
        Usage:
            with pool.connection() as conn:
                conn.execute("SELECT * FROM table")
        
        Yields:
            Database connection
        """
        conn = self.get_connection()
        try:
            yield conn
        finally:
            self.return_connection(conn)
    
    def close_all(self):
        """Close all connections in pool"""
        logger.info("Closing all connections in pool")
        
        with self._lock:
            self._closed = True
            
            closed_count = 0
            while not self._pool.empty():
                try:
                    conn = self._pool.get(block=False)
                    conn.close()
                    closed_count += 1
                except Empty:
                    break
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")
            
            logger.info(f"Closed {closed_count} connections")
    
    def get_pool_status(self) -> dict:
        """
        Get current pool status
        
        Returns:
            Dictionary with pool metrics
        """
        return {
            'pool_size': self.pool_size,
            'available_connections': self._pool.qsize(),
            'active_connections': self.pool_size - self._pool.qsize(),
            'timeout': self.timeout,
            'is_closed': self._closed
        }
    
    def __enter__(self):
        """Support for 'with' statement"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Cleanup on context exit"""
        self.close_all()
    
    def __del__(self):
        """Cleanup on garbage collection"""
        if not self._closed:
            self.close_all()


# Global connection pool instance
_pool_instance: Optional[SQLiteConnectionPool] = None
_pool_lock = Lock()


def initialize_pool(
    db_path: str,
    pool_size: int = 5,
    timeout: float = 30.0
) -> SQLiteConnectionPool:
    """
    Initialize global connection pool
    
    Args:
        db_path: Path to database file
        pool_size: Number of connections
        timeout: Connection timeout
        
    Returns:
        Initialized connection pool
    """
    global _pool_instance
    
    with _pool_lock:
        if _pool_instance is not None:
            logger.warning("Pool already initialized, closing existing pool")
            _pool_instance.close_all()
        
        _pool_instance = SQLiteConnectionPool(
            db_path=db_path,
            pool_size=pool_size,
            timeout=timeout
        )
        
        return _pool_instance


def get_pool() -> SQLiteConnectionPool:
    """
    Get global connection pool instance
    
    Returns:
        Connection pool
        
    Raises:
        RuntimeError: If pool not initialized
    """
    if _pool_instance is None:
        raise RuntimeError(
            "Connection pool not initialized. "
            "Call initialize_pool() first or use from config import settings"
        )
    
    return _pool_instance


@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    """
    Convenience context manager for database connections
    Uses global pool instance
    
    Usage:
        with get_db_connection() as conn:
            conn.execute("SELECT * FROM table")
    
    Yields:
        Database connection from pool
    """
    pool = get_pool()
    with pool.connection() as conn:
        yield conn


if __name__ == "__main__":
    # Example usage and testing
    logging.basicConfig(level=logging.DEBUG)
    
    # Initialize pool
    pool = SQLiteConnectionPool("test_pool.db", pool_size=3, timeout=5.0)
    
    # Test connection retrieval
    print("\nPool Status:", pool.get_pool_status())
    
    # Test context manager
    with pool.connection() as conn:
        cursor = conn.execute("SELECT 1 as test")
        result = cursor.fetchone()
        print(f"Query result: {dict(result)}")
    
    print("Pool Status:", pool.get_pool_status())
    
    # Test multiple concurrent connections
    conns = []
    for i in range(3):
        conn = pool.get_connection()
        conns.append(conn)
        print(f"Got connection {i+1}, Pool Status: {pool.get_pool_status()}")
    
    # Return connections
    for conn in conns:
        pool.return_connection(conn)
        print(f"Returned connection, Pool Status: {pool.get_pool_status()}")
    
    # Cleanup
    pool.close_all()
    print("\nPool closed")
