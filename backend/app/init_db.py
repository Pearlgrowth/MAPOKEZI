"""Create tables. Run from repo root: python -m backend.app.init_db  (Owner: Solomon)"""
from . import models  # noqa: F401  (registers tables)
from .db import Base, engine


def main() -> None:
    Base.metadata.create_all(engine)
    # TODO(solomon): also apply database/views.sql and the custom unique indexes.
    print(f"Database ready: {engine.url}")


if __name__ == "__main__":
    main()
