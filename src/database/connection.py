from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, declarative_base
from src.config import settings

# Create SQLite engine
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # Needed for SQLite
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def init_db() -> None:
    """Creates missing tables and safely backfills new columns on existing SQLite DBs."""
    import src.database.models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    if inspector.has_table("price_history"):
        existing_cols = {col["name"] for col in inspector.get_columns("price_history")}
        migrations = []
        if "store_id" not in existing_cols:
            migrations.append("ALTER TABLE price_history ADD COLUMN store_id VARCHAR NOT NULL DEFAULT ''")
        if "retail_price" not in existing_cols:
            migrations.append("ALTER TABLE price_history ADD COLUMN retail_price FLOAT NOT NULL DEFAULT 0.0")
        if migrations:
            with engine.begin() as conn:
                for stmt in migrations:
                    conn.execute(text(stmt))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
