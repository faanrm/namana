"""Storage factory selecting PostgreSQL when DATABASE_URL is set, else JSON."""

from __future__ import annotations

import os
from typing import Union

from namana.services.postgres_storage_service import PostgresStorage
from namana.services.storage_service import NamanaStorage

StorageBackend = Union[NamanaStorage, PostgresStorage]


def get_storage() -> StorageBackend:
    """Return PostgresStorage if DATABASE_URL is configured, otherwise NamanaStorage."""
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return PostgresStorage(database_url=db_url)
    return NamanaStorage()
