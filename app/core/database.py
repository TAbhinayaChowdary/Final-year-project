from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
import time
import logging
from app.core.config import settings

# Configure logger
logger = logging.getLogger("sqlalchemy.engine")
logger.setLevel(logging.INFO)

# ==========================================================
# Database Connection Configuration
# ==========================================================
DATABASE_URL = settings.DATABASE_URL

# Create SQLAlchemy engine with connection pooling
# QueuePool ensures optimal performance under concurrent load
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
    echo=False,
    future=True
)

# Session factory for ORM operations
SessionLocal = scoped_session(
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
)

# Base class for ORM models
Base = declarative_base()


# ==========================================================
# Scoped Session Utility
# ==========================================================
def get_db():
    """
    Dependency injector for FastAPI routes.
    Provides a clean session for each request lifecycle.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        db.rollback()
        logger.error(f"DB Session error: {e}")
        raise
    finally:
        db.close()


# ==========================================================
# Database Health Check
# ==========================================================
def verify_connection(max_retries: int = 3, delay: int = 2):
    """
    Verifies that the database connection is available and healthy.
    Retries on failure for resilience during container startup.
    """
    attempt = 0
    while attempt < max_retries:
        try:
            with engine.connect() as conn:
                conn.execute("SELECT 1")
            print("✅ Database connection verified.")
            return True
        except Exception as e:
            attempt += 1
            logger.warning(f"Database connection failed (attempt {attempt}): {e}")
            time.sleep(delay)
    raise ConnectionError("❌ Could not connect to database after multiple attempts.")


# ==========================================================
# ORM Initialization Helper
# ==========================================================
def init_db():
    """
    Initializes the database schema. 
    Can be called during app startup or migrations.
    """
    try:
        Base.metadata.create_all(bind=engine)
        print("📦 Database schema initialized successfully.")
    except Exception as e:
        logger.error(f"Error initializing database schema: {e}")
        raise
