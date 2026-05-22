from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from app.config.settings import settings

# Pool size set to 20 connections with up to 10 overflow connections under spikes
engine = create_engine(
    settings.database_url,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db_context():
    """
    FastAPI Dependency Injector providing isolated request lifetime database transactions.
    Ensures safe resource closing at completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()