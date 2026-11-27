from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    wishlist = relationship("Wishlist", back_populates="user", cascade="all, delete-orphan")


class Game(Base):
    __tablename__ = "games"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True, nullable=False)  # CheapShark GameID
    title = Column(String, nullable=False)
    thumb_url = Column(String)

    wishlists = relationship("Wishlist", back_populates="game", cascade="all, delete-orphan")
    price_history = relationship(
        "PriceHistory",
        back_populates="game",
        order_by="PriceHistory.recorded_at.asc()",
        cascade="all, delete-orphan",
    )


class Wishlist(Base):
    __tablename__ = "wishlists"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    game_id = Column(Integer, ForeignKey("games.id"))
    target_price = Column(Float, nullable=True)  # Send alert if price drops below this
    notify_active = Column(Boolean, default=True)

    user = relationship("User", back_populates="wishlist")
    game = relationship("Game", back_populates="wishlists")


class PriceHistory(Base):
    """Stores chronological price snapshots for games across digital stores."""
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, index=True)
    game_id = Column(Integer, ForeignKey("games.id"), nullable=False, index=True)
    store_id = Column(String, nullable=False)
    store_name = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    retail_price = Column(Float, nullable=False)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    game = relationship("Game", back_populates="price_history")


class GameCache(Base):
    """Local SQLite cache for CheapShark API responses to support offline/rate-limit resilience."""
    __tablename__ = "game_cache"

    id = Column(Integer, primary_key=True, index=True)
    cache_key = Column(String, unique=True, index=True, nullable=False)
    payload_json = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
