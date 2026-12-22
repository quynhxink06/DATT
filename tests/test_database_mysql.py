"""Offline compatibility checks for MySQL URL handling and ORM DDL."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects.mysql import dialect as mysql_dialect

from app.database import get_database_engine_name, resolve_database_url
from app.models import Base


class DatabaseUrlTests(unittest.TestCase):
    def resolve(self, url: str) -> str:
        with patch.dict(os.environ, {"DATABASE_URL": url}):
            return resolve_database_url()

    def test_normalizes_mysql_and_preserves_existing_driver_and_query(self) -> None:
        self.assertEqual(
            self.resolve("mysql://user:pass@db/app"),
            "mysql+pymysql://user:pass@db/app?charset=utf8mb4",
        )
        self.assertEqual(
            self.resolve("mysql+pymysql://user:pass@db/app?charset=latin1&ssl=true"),
            "mysql+pymysql://user:pass@db/app?charset=latin1&ssl=true",
        )
        self.assertEqual(
            self.resolve("mysql+mysqldb://user:pass@db/app?ssl=true&charset=utf8mb4"),
            "mysql+mysqldb://user:pass@db/app?ssl=true&charset=utf8mb4",
        )
        self.assertEqual(
            self.resolve("mysql+pymysql://user:pass@db/app?ssl=true"),
            "mysql+pymysql://user:pass@db/app?ssl=true&charset=utf8mb4",
        )

    def test_preserves_postgresql_and_sqlite_normalization(self) -> None:
        self.assertEqual(
            self.resolve("postgres://user:pass@db/app"),
            "postgresql+psycopg2://user:pass@db/app",
        )
        self.assertEqual(
            self.resolve("postgresql://user:pass@db/app"),
            "postgresql+psycopg2://user:pass@db/app",
        )
        self.assertEqual(self.resolve("sqlite:///:memory:"), "sqlite:///:memory:")

    def test_engine_name_for_database_families(self) -> None:
        self.assertEqual(get_database_engine_name("mysql+pymysql://db/app"), "mysql")
        self.assertEqual(get_database_engine_name("sqlite:///app.db"), "sqlite")
        self.assertEqual(get_database_engine_name("postgresql+psycopg2://db/app"), "postgresql")


class MySQLDdlTests(unittest.TestCase):
    def test_all_tables_compile_with_mysql_types_and_cascades(self) -> None:
        dialect = mysql_dialect()
        expected_tables = {"users", "conversations", "messages"}
        self.assertEqual(set(Base.metadata.tables), expected_tables)

        compiled = {
            table_name: str(CreateTable(Base.metadata.tables[table_name]).compile(dialect=dialect))
            for table_name in expected_tables
        }
        full_ddl = "\n".join(compiled.values())

        self.assertIn("created_at DATETIME(6)", compiled["users"])
        self.assertIn("updated_at DATETIME(6)", compiled["users"])
        self.assertIn("created_at DATETIME(6)", compiled["conversations"])
        self.assertIn("updated_at DATETIME(6)", compiled["conversations"])
        self.assertIn("created_at DATETIME(6)", compiled["messages"])
        for column in ("content", "citations_json", "filters_json"):
            self.assertIn(f"{column} LONGTEXT", compiled["messages"])
        self.assertIn("ON DELETE CASCADE", full_ddl)


if __name__ == "__main__":
    unittest.main()
