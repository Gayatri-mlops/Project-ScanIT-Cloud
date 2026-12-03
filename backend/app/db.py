from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config

_connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from app import models  # noqa: F401  (register tables)

    Base.metadata.create_all(bind=engine)
    # Fail fast when the app accidentally opens an empty/wrong SQLite DB.
    with engine.connect() as connection:
        try:
            count = connection.execute(text('SELECT COUNT(*) FROM allergen_reference')).scalar_one()
        except Exception as exc:
            raise RuntimeError(
                'The allergen_reference table is missing. Place the merged scanit.db '
                'in backend/ and start the server from that folder, or set '
                'SCANIT_DATABASE_URL to its absolute path.'
            ) from exc
        if count < 1:
            raise RuntimeError('The allergen_reference table is empty; use the merged ScanIT database.')


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
