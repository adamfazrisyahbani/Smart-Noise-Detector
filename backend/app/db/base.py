"""Declarative base untuk seluruh model ORM CNMS."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Kelas dasar untuk seluruh tabel database."""

    pass
