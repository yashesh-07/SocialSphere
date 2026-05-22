from sqlalchemy import Column, Integer, String, Text, ForeignKey, CheckConstraint, UniqueConstraint, DateTime
from sqlalchemy.sql import func
from app.database.base_model import Base

class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Friendship(Base):
    __tablename__ = "friendships"

    user_id_1 = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    user_id_2 = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    status = Column(String(20), server_default="ACCEPTED", nullable=False) # PENDING, ACCEPTED
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Industry-standard optimization constraint:
    # Forces user_id_1 to always be numeric less than user_id_2.
    # This prevents duplicate mirrored rows representing the same friendship bond (e.g., storing both 1-2 and 2-1).
    __table_args__ = (
        CheckConstraint("user_id_1 < user_id_2", name="check_user_id_order"),
    )

class Post(Base):
    __tablename__ = "posts"

    post_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    media_url = Column(String(255), nullable=True) # Supports image/video artifacts
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)