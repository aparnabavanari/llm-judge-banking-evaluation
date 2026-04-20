"""
Database connection management with WAL mode optimization
Provides DatabaseManager for initialization and configuration
"""
import sqlite3
from pathlib import Path
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Manages database initialization and configuration
    Optimizes SQLite for concurrent operations with WAL mode
    """
    
    def __init__(self, db_path: str):
        """
        Initialize database manager
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
    def initialize_database(self, schema_path: Optional[str] = None):
        """
        Initialize database with schema and optimal settings
        
        Args:
            schema_path: Path to SQL schema file (optional)
        """
        logger.info(f"Initializing database at {self.db_path}")
        
        # Create database with optimal settings
        conn = self._create_connection()
        
        try:
            # Apply schema if provided
            if schema_path:
                schema_file = Path(schema_path)
                if schema_file.exists():
                    logger.info(f"Applying schema from {schema_path}")
                    with open(schema_file, 'r', encoding='utf-8') as f:
                        schema_sql = f.read()
                    conn.executescript(schema_sql)
                    logger.info("Schema applied successfully")
                else:
                    logger.warning(f"Schema file not found: {schema_path}")
            
            # Verify database structure
            self._verify_database(conn)
            
            conn.commit()
            logger.info("Database initialization complete")
            
        except Exception as e:
            logger.error(f"Database initialization failed: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _create_connection(self) -> sqlite3.Connection:
        """
        Create optimally configured SQLite connection
        
        Returns:
            Configured sqlite3.Connection
        """
        conn = sqlite3.connect(str(self.db_path))
        
        # Enable WAL mode for better concurrency
        conn.execute("PRAGMA journal_mode=WAL")
        
        # Optimize performance settings
        conn.execute("PRAGMA synchronous=NORMAL")  # Balance safety and speed
        conn.execute("PRAGMA cache_size=-64000")  # 64MB cache (negative = KB)
        conn.execute("PRAGMA temp_store=MEMORY")  # Store temp tables in memory
        conn.execute("PRAGMA mmap_size=268435456")  # 256MB memory-mapped I/O
        conn.execute("PRAGMA page_size=4096")  # Optimal for modern systems
        
        # Enable foreign keys
        conn.execute("PRAGMA foreign_keys=ON")
        
        # Query optimization
        conn.execute("PRAGMA optimize")
        
        return conn
    
    def _verify_database(self, conn: sqlite3.Connection):
        """
        Verify database structure and required tables
        
        Args:
            conn: Database connection
        """
        cursor = conn.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' 
            ORDER BY name
        """)
        
        tables = [row[0] for row in cursor.fetchall()]
        
        required_tables = [
            'complaints',
            'evaluation_results',
            'business_policies',
            'evaluation_profiles',
            'prompt_templates',
            'hitl_queue',
            'audit_logs',
            'batch_status',
            'metrics_summary',
            'daily_metrics',
            'system_config'
        ]
        
        missing_tables = [t for t in required_tables if t not in tables]
        
        if missing_tables:
            logger.warning(f"Missing tables: {missing_tables}")
        else:
            logger.info(f"All required tables present ({len(required_tables)} tables)")
        
        return tables
    
    def get_database_info(self) -> dict:
        """
        Get database information and statistics
        
        Returns:
            Dictionary with database metrics
        """
        conn = self._create_connection()
        
        try:
            # Get database size
            db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
            
            # Get table counts
            cursor = conn.execute("""
                SELECT 
                    (SELECT COUNT(*) FROM complaints) as complaints_count,
                    (SELECT COUNT(*) FROM evaluation_results) as evaluations_count,
                    (SELECT COUNT(*) FROM business_policies WHERE is_active=1) as active_policies_count,
                    (SELECT COUNT(*) FROM evaluation_profiles WHERE is_active=1) as active_profiles_count,
                    (SELECT COUNT(*) FROM prompt_templates WHERE is_active=1) as active_prompts_count,
                    (SELECT COUNT(*) FROM hitl_queue WHERE status='pending') as pending_hitl_count,
                    (SELECT COUNT(*) FROM audit_logs) as audit_logs_count
            """)
            
            counts = cursor.fetchone()
            
            # Get WAL mode status
            wal_status = conn.execute("PRAGMA journal_mode").fetchone()[0]
            
            # Get database version
            db_version = conn.execute("""
                SELECT config_value FROM system_config WHERE config_key='db_version'
            """).fetchone()
            
            return {
                'database_path': str(self.db_path),
                'database_size_mb': round(db_size / (1024 * 1024), 2),
                'wal_mode_enabled': wal_status == 'wal',
                'database_version': db_version[0] if db_version else 'unknown',
                'complaints_count': counts[0],
                'evaluations_count': counts[1],
                'active_policies_count': counts[2],
                'active_profiles_count': counts[3],
                'active_prompts_count': counts[4],
                'pending_hitl_count': counts[5],
                'audit_logs_count': counts[6]
            }
            
        finally:
            conn.close()
    
    def checkpoint_wal(self):
        """
        Force WAL checkpoint to merge changes to main database
        Useful before backup operations
        """
        conn = self._create_connection()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            logger.info("WAL checkpoint completed")
        finally:
            conn.close()
    
    def vacuum_database(self):
        """
        Vacuum database to reclaim space and optimize
        Should be run periodically during low-usage times
        """
        logger.info("Starting database vacuum...")
        conn = self._create_connection()
        try:
            conn.execute("VACUUM")
            logger.info("Database vacuum completed")
        finally:
            conn.close()
    
    def backup_database(self, backup_path: str):
        """
        Create a backup of the database
        
        Args:
            backup_path: Destination path for backup
        """
        import shutil
        
        logger.info(f"Creating database backup to {backup_path}")
        
        # Checkpoint WAL first
        self.checkpoint_wal()
        
        # Copy database file
        backup_file = Path(backup_path)
        backup_file.parent.mkdir(parents=True, exist_ok=True)
        
        shutil.copy2(self.db_path, backup_file)
        
        logger.info(f"Backup created successfully: {backup_file}")
        
        return str(backup_file)


if __name__ == "__main__":
    # Example usage and testing
    logging.basicConfig(level=logging.INFO)
    
    db_manager = DatabaseManager("test_banking_eval.db")
    
    # Initialize with schema
    schema_path = Path(__file__).parent / "schema.sql"
    db_manager.initialize_database(str(schema_path))
    
    # Get database info
    info = db_manager.get_database_info()
    print("\nDatabase Information:")
    for key, value in info.items():
        print(f"  {key}: {value}")
