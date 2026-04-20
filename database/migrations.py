"""
Database migration and initialization scripts
Handles database setup, schema application, and seed data
"""
import sqlite3
import logging
from pathlib import Path
from typing import Optional
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from database.connection import DatabaseManager
from database.pool import initialize_pool
from config import settings, get_database_path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MigrationManager:
    """Manages database migrations and initialization"""
    
    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize migration manager
        
        Args:
            db_path: Path to database (uses settings if None)
        """
        self.db_path = db_path or str(get_database_path())
        self.db_manager = DatabaseManager(self.db_path)
        self.schema_path = Path(__file__).parent / "schema.sql"
    
    def initialize(self, force: bool = False):
        """
        Initialize database with schema and seed data
        
        Args:
            force: If True, drop existing database and recreate
        """
        logger.info("=" * 60)
        logger.info("Starting database initialization")
        logger.info(f"Database path: {self.db_path}")
        logger.info("=" * 60)
        
        db_file = Path(self.db_path)
        
        if force and db_file.exists():
            logger.warning(f"Force flag set - deleting existing database: {db_file}")
            db_file.unlink()
            
            # Also remove WAL files if they exist
            wal_file = db_file.parent / f"{db_file.name}-wal"
            shm_file = db_file.parent / f"{db_file.name}-shm"
            
            if wal_file.exists():
                wal_file.unlink()
                logger.info(f"Deleted WAL file: {wal_file}")
            
            if shm_file.exists():
                shm_file.unlink()
                logger.info(f"Deleted SHM file: {shm_file}")
        
        # Initialize database with schema
        logger.info("Applying database schema...")
        self.db_manager.initialize_database(str(self.schema_path))
        
        # Verify initialization
        info = self.db_manager.get_database_info()
        
        logger.info("\n" + "=" * 60)
        logger.info("Database initialization complete!")
        logger.info("=" * 60)
        logger.info(f"Database size: {info['database_size_mb']} MB")
        logger.info(f"WAL mode enabled: {info['wal_mode_enabled']}")
        logger.info(f"Database version: {info['database_version']}")
        logger.info(f"Active policies: {info['active_policies_count']}")
        logger.info(f"Active profiles: {info['active_profiles_count']}")
        logger.info(f"Active prompts: {info['active_prompts_count']}")
        logger.info("=" * 60)
    
    def verify(self):
        """Verify database structure and integrity"""
        logger.info("Verifying database structure...")
        
        conn = sqlite3.connect(self.db_path)
        try:
            # Check all required tables exist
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
            
            missing = [t for t in required_tables if t not in tables]
            
            if missing:
                logger.error(f"Missing tables: {missing}")
                return False
            
            logger.info(f"✓ All {len(required_tables)} required tables present")
            
            # Check views
            cursor = conn.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='view' 
                ORDER BY name
            """)
            views = [row[0] for row in cursor.fetchall()]
            
            required_views = [
                'v_evaluations_detailed',
                'v_hitl_queue_detailed',
                'v_batch_summary'
            ]
            
            missing_views = [v for v in required_views if v not in views]
            
            if missing_views:
                logger.warning(f"Missing views: {missing_views}")
            else:
                logger.info(f"✓ All {len(required_views)} required views present")
            
            # Check seed data
            cursor = conn.execute("SELECT COUNT(*) FROM evaluation_profiles WHERE is_default=1")
            default_profile_count = cursor.fetchone()[0]
            
            if default_profile_count == 0:
                logger.error("No default evaluation profile found")
                return False
            
            logger.info(f"✓ Default evaluation profile exists")
            
            # Check WAL mode
            cursor = conn.execute("PRAGMA journal_mode")
            journal_mode = cursor.fetchone()[0]
            
            if journal_mode.lower() != 'wal':
                logger.warning(f"WAL mode not enabled (current: {journal_mode})")
            else:
                logger.info("✓ WAL mode enabled")
            
            logger.info("\n✓ Database verification passed!")
            return True
            
        except Exception as e:
            logger.error(f"Database verification failed: {e}")
            return False
        finally:
            conn.close()
    
    def add_sample_data(self):
        """Add sample data for testing"""
        logger.info("Adding sample data...")
        
        conn = sqlite3.connect(self.db_path)
        try:
            # Add sample complaints
            sample_complaints = [
                ('COMP001', 'SCRIBE', 'Customer reports unauthorized transaction...', 'Unauthorized transaction reported'),
                ('COMP002', 'TRACE', 'Complaint about delayed wire transfer...', 'Wire transfer delay complaint'),
                ('COMP003', 'SCRIBE', 'Request for account closure due to poor service...', 'Account closure request')
            ]
            
            conn.executemany("""
                INSERT OR IGNORE INTO complaints 
                (complaint_id, source, original_text, summary_text)
                VALUES (?, ?, ?, ?)
            """, sample_complaints)
            
            conn.commit()
            
            inserted = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
            logger.info(f"✓ Added {inserted} sample complaints")
            
        except Exception as e:
            logger.error(f"Failed to add sample data: {e}")
            conn.rollback()
        finally:
            conn.close()
    
    def backup(self, backup_dir: Optional[str] = None):
        """Create database backup"""
        if backup_dir is None:
            backup_dir = Path(__file__).parent.parent / "backups"
        else:
            backup_dir = Path(backup_dir)
        
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"banking_eval_backup_{timestamp}.db"
        
        logger.info(f"Creating backup: {backup_path}")
        self.db_manager.backup_database(str(backup_path))
        logger.info("✓ Backup created successfully")
        
        return str(backup_path)


def main():
    """Main entry point for database initialization"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Database migration and initialization")
    parser.add_argument('command', choices=['init', 'verify', 'backup', 'sample'], 
                       help='Command to execute')
    parser.add_argument('--force', action='store_true', 
                       help='Force re-initialization (deletes existing database)')
    parser.add_argument('--db-path', type=str, 
                       help='Path to database file (default from settings)')
    parser.add_argument('--backup-dir', type=str, 
                       help='Backup directory (default: ./backups)')
    
    args = parser.parse_args()
    
    # Initialize migration manager
    migration_manager = MigrationManager(db_path=args.db_path)
    
    try:
        if args.command == 'init':
            migration_manager.initialize(force=args.force)
            migration_manager.verify()
            
            # Initialize connection pool
            logger.info("Initializing connection pool...")
            pool = initialize_pool(
                db_path=migration_manager.db_path,
                pool_size=settings.DATABASE_POOL_SIZE,
                timeout=settings.DATABASE_TIMEOUT
            )
            pool_status = pool.get_pool_status()
            logger.info(f"✓ Connection pool initialized: {pool_status}")
            pool.close_all()
            
        elif args.command == 'verify':
            migration_manager.verify()
            
        elif args.command == 'backup':
            migration_manager.backup(backup_dir=args.backup_dir)
            
        elif args.command == 'sample':
            migration_manager.add_sample_data()
        
        logger.info("\n✓ Command completed successfully!")
        return 0
        
    except Exception as e:
        logger.error(f"\n✗ Command failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    exit(main())
