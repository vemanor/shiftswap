"""Connecting to PostgreSQL. Small file, but the transaction rule here matters most."""
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

# ON THE JOB: settings that change between your laptop and production come from ENVIRONMENT
# VARIABLES. The code stays the same everywhere and real passwords stay out of Git.
# This default is only for your own computer.
DEFAULT_URL = "postgresql://postgres:postgres@localhost:15432/shifts"
SCHEMA = Path(__file__).parent.parent / "db" / "schema.sql"


def connect():
    # dict_row makes each row a dict, so we write row["status"] instead of row[3].
    return psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_URL), row_factory=dict_row)


def get_db():
    """Give each web request one connection and one TRANSACTION.

    `with` is Python's version of Java's try-with-resources: cleanup always runs.
      - Endpoint returns normally  -> COMMIT: all of its changes become permanent together.
      - Endpoint raises any error  -> ROLLBACK: none of its changes happened.

    `yield` hands the connection to the endpoint, then resumes here once it finishes.

    INTERVIEW: "How would this handle more traffic?" Opening a connection every time is slow.
    A CONNECTION POOL keeps some open and reuses them. (Later: look up psycopg_pool.)
    """
    with connect() as conn:
        yield conn


def create_tables():
    # ON THE JOB: teams use a MIGRATION tool (Alembic in Python) that records every table
    # change in order, so an existing database can be upgraded without losing data.
    with connect() as conn:
        conn.execute(SCHEMA.read_text())
