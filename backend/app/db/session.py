from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def create_db_engine(database_url: str) -> Engine:
    """Create a lazy SQLAlchemy engine without opening an eager DB connection."""
    return create_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a bound session factory with expire_on_commit disabled."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@lru_cache
def get_default_session_factory() -> sessionmaker[Session]:
    """Build and cache the default session factory from application settings."""
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured; set it in backend/.env or environment variables."
        )
    engine = create_db_engine(settings.database_url)
    return create_session_factory(engine)


def get_db_session() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session and close it when done."""
    session_factory = get_default_session_factory()
    with session_factory() as session:
        yield session
