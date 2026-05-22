from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    """Shared metadata class used by all SQLAlchemy entity tables"""
    pass