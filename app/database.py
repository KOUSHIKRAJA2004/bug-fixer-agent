import os
from typing import List
from sqlalchemy import Column, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from .models import BugRunRecord

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:pass@postgres:5432/bugfix")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class BugHistory(Base):
    __tablename__ = "bug_history"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    fix_status = Column(String)
    attempts = Column(Integer, default=1)
    patch = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    lesson = Column(Text, nullable=True)
    timeline = Column(Text, nullable=True)


def init_db() -> None:
    try:
        Base.metadata.create_all(bind=engine)
    except Exception:
        # Allows API boot in partial environments; DB-backed features degrade gracefully.
        return


def store_run(record: BugRunRecord) -> int:
    db = SessionLocal()
    try:
        row = BugHistory(
            title=record.title,
            fix_status=record.status,
            attempts=record.attempts,
            patch=record.patch,
            notes=record.notes,
            lesson=record.lesson,
            timeline=" | ".join(record.timeline),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row.id
    except Exception:
        return -1
    finally:
        db.close()


def fetch_lessons(limit: int = 25) -> List[str]:
    db = SessionLocal()
    try:
        rows = (
            db.query(BugHistory)
            .filter(BugHistory.lesson.isnot(None))
            .order_by(BugHistory.id.desc())
            .limit(limit)
            .all()
        )
        return [row.lesson for row in rows if row.lesson]
    except Exception:
        return []
    finally:
        db.close()
