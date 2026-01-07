"""
Database abstraction layer supporting both MongoDB and SQLite.
Provides a unified interface for database operations across different backends.
"""

import os
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from contextlib import contextmanager

# MongoDB imports
try:
    from pymongo import MongoClient, ASCENDING, DESCENDING
    from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
    MONGODB_AVAILABLE = True
except ImportError:
    MONGODB_AVAILABLE = False

# SQLite imports
import sqlite3
from sqlite3 import Row

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """Base exception for database operations."""
    pass


class ConnectionError(DatabaseError):
    """Raised when database connection fails."""
    pass


class Database(ABC):
    """Abstract base class for database implementations."""

    @abstractmethod
    def connect(self) -> None:
        """Establish database connection."""
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """Close database connection."""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if database is connected."""
        pass

    @abstractmethod
    def insert_one(self, collection: str, document: Dict[str, Any]) -> str:
        """Insert a single document."""
        pass

    @abstractmethod
    def insert_many(self, collection: str, documents: List[Dict[str, Any]]) -> List[str]:
        """Insert multiple documents."""
        pass

    @abstractmethod
    def find_one(self, collection: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find a single document."""
        pass

    @abstractmethod
    def find_many(self, collection: str, query: Dict[str, Any] = None, limit: int = 0, skip: int = 0) -> List[Dict[str, Any]]:
        """Find multiple documents."""
        pass

    @abstractmethod
    def update_one(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update a single document."""
        pass

    @abstractmethod
    def update_many(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update multiple documents."""
        pass

    @abstractmethod
    def delete_one(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete a single document."""
        pass

    @abstractmethod
    def delete_many(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete multiple documents."""
        pass

    @abstractmethod
    def count(self, collection: str, query: Dict[str, Any] = None) -> int:
        """Count documents matching query."""
        pass

    @abstractmethod
    def create_index(self, collection: str, field: str, ascending: bool = True) -> None:
        """Create an index on a field."""
        pass


class MongoDBDatabase(Database):
    """MongoDB implementation of the database abstraction layer."""

    def __init__(self, uri: str = None, database_name: str = None):
        """
        Initialize MongoDB connection.

        Args:
            uri: MongoDB connection string (defaults to MONGO_URI env variable)
            database_name: Database name (defaults to MONGO_DB env variable)
        """
        if not MONGODB_AVAILABLE:
            raise ImportError("pymongo is required for MongoDB support. Install with: pip install pymongo")

        self.uri = uri or os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.database_name = database_name or os.getenv("MONGO_DB", "hiba_traders")
        self.client = None
        self.db = None

    def connect(self) -> None:
        """Establish MongoDB connection."""
        try:
            self.client = MongoClient(self.uri, serverSelectionTimeoutMS=5000)
            # Verify connection
            self.client.admin.command('ping')
            self.db = self.client[self.database_name]
            logger.info(f"Connected to MongoDB database: {self.database_name}")
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise ConnectionError(f"MongoDB connection failed: {e}")

    def disconnect(self) -> None:
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("Disconnected from MongoDB")

    def is_connected(self) -> bool:
        """Check if MongoDB is connected."""
        try:
            if self.client:
                self.client.admin.command('ping')
                return True
        except Exception:
            pass
        return False

    def insert_one(self, collection: str, document: Dict[str, Any]) -> str:
        """Insert a single document into MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            document['_created_at'] = document.get('_created_at', datetime.utcnow())
            result = self.db[collection].insert_one(document)
            logger.debug(f"Inserted document into {collection}: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting document into {collection}: {e}")
            raise DatabaseError(f"Insert failed: {e}")

    def insert_many(self, collection: str, documents: List[Dict[str, Any]]) -> List[str]:
        """Insert multiple documents into MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            for doc in documents:
                doc['_created_at'] = doc.get('_created_at', datetime.utcnow())

            result = self.db[collection].insert_many(documents)
            logger.debug(f"Inserted {len(result.inserted_ids)} documents into {collection}")
            return [str(id) for id in result.inserted_ids]
        except Exception as e:
            logger.error(f"Error inserting documents into {collection}: {e}")
            raise DatabaseError(f"Insert many failed: {e}")

    def find_one(self, collection: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find a single document in MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            result = self.db[collection].find_one(query)
            return result
        except Exception as e:
            logger.error(f"Error finding document in {collection}: {e}")
            raise DatabaseError(f"Find failed: {e}")

    def find_many(self, collection: str, query: Dict[str, Any] = None, limit: int = 0, skip: int = 0) -> List[Dict[str, Any]]:
        """Find multiple documents in MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            query = query or {}
            cursor = self.db[collection].find(query).skip(skip)

            if limit > 0:
                cursor = cursor.limit(limit)

            return list(cursor)
        except Exception as e:
            logger.error(f"Error finding documents in {collection}: {e}")
            raise DatabaseError(f"Find many failed: {e}")

    def update_one(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update a single document in MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            update['_updated_at'] = datetime.utcnow()
            result = self.db[collection].update_one(query, {"$set": update})
            logger.debug(f"Updated {result.modified_count} document(s) in {collection}")
            return result.modified_count
        except Exception as e:
            logger.error(f"Error updating document in {collection}: {e}")
            raise DatabaseError(f"Update failed: {e}")

    def update_many(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update multiple documents in MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            update['_updated_at'] = datetime.utcnow()
            result = self.db[collection].update_many(query, {"$set": update})
            logger.debug(f"Updated {result.modified_count} document(s) in {collection}")
            return result.modified_count
        except Exception as e:
            logger.error(f"Error updating documents in {collection}: {e}")
            raise DatabaseError(f"Update many failed: {e}")

    def delete_one(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete a single document from MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            result = self.db[collection].delete_one(query)
            logger.debug(f"Deleted {result.deleted_count} document(s) from {collection}")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting document from {collection}: {e}")
            raise DatabaseError(f"Delete failed: {e}")

    def delete_many(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete multiple documents from MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            result = self.db[collection].delete_many(query)
            logger.debug(f"Deleted {result.deleted_count} document(s) from {collection}")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting documents from {collection}: {e}")
            raise DatabaseError(f"Delete many failed: {e}")

    def count(self, collection: str, query: Dict[str, Any] = None) -> int:
        """Count documents in MongoDB collection."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            query = query or {}
            return self.db[collection].count_documents(query)
        except Exception as e:
            logger.error(f"Error counting documents in {collection}: {e}")
            raise DatabaseError(f"Count failed: {e}")

    def create_index(self, collection: str, field: str, ascending: bool = True) -> None:
        """Create an index on a field in MongoDB."""
        if not self.is_connected():
            raise ConnectionError("Not connected to MongoDB")

        try:
            direction = ASCENDING if ascending else DESCENDING
            self.db[collection].create_index([(field, direction)])
            logger.debug(f"Created index on {field} in {collection}")
        except Exception as e:
            logger.error(f"Error creating index on {field}: {e}")
            raise DatabaseError(f"Index creation failed: {e}")


class SQLiteDatabase(Database):
    """SQLite implementation of the database abstraction layer."""

    def __init__(self, db_path: str = None):
        """
        Initialize SQLite connection.

        Args:
            db_path: Path to SQLite database file (defaults to sqlite.db)
        """
        self.db_path = db_path or os.getenv("SQLITE_DB", "sqlite.db")
        self.connection = None

    def connect(self) -> None:
        """Establish SQLite connection."""
        try:
            self.connection = sqlite3.connect(self.db_path)
            self.connection.row_factory = Row
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            logger.info(f"Connected to SQLite database: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to SQLite: {e}")
            raise ConnectionError(f"SQLite connection failed: {e}")

    def disconnect(self) -> None:
        """Close SQLite connection."""
        if self.connection:
            self.connection.close()
            logger.info("Disconnected from SQLite")

    def is_connected(self) -> bool:
        """Check if SQLite is connected."""
        try:
            if self.connection:
                self.connection.execute("SELECT 1")
                return True
        except Exception:
            pass
        return False

    @contextmanager
    def _get_cursor(self):
        """Context manager for database cursor."""
        cursor = self.connection.cursor()
        try:
            yield cursor
            self.connection.commit()
        except Exception as e:
            self.connection.rollback()
            raise e
        finally:
            cursor.close()

    def insert_one(self, collection: str, document: Dict[str, Any]) -> str:
        """Insert a single document into SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            self._ensure_table(collection, document)
            document['_created_at'] = document.get('_created_at', datetime.utcnow().isoformat())

            columns = ', '.join(document.keys())
            placeholders = ', '.join(['?' for _ in document])
            sql = f"INSERT INTO {collection} ({columns}) VALUES ({placeholders})"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(document.values()))
                logger.debug(f"Inserted document into {collection}")
                return str(cursor.lastrowid)
        except Exception as e:
            logger.error(f"Error inserting document into {collection}: {e}")
            raise DatabaseError(f"Insert failed: {e}")

    def insert_many(self, collection: str, documents: List[Dict[str, Any]]) -> List[str]:
        """Insert multiple documents into SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        if not documents:
            return []

        try:
            self._ensure_table(collection, documents[0])

            for doc in documents:
                doc['_created_at'] = doc.get('_created_at', datetime.utcnow().isoformat())

            columns = ', '.join(documents[0].keys())
            placeholders = ', '.join(['?' for _ in documents[0]])
            sql = f"INSERT INTO {collection} ({columns}) VALUES ({placeholders})"

            ids = []
            with self._get_cursor() as cursor:
                for doc in documents:
                    cursor.execute(sql, tuple(doc.values()))
                    ids.append(str(cursor.lastrowid))

            logger.debug(f"Inserted {len(ids)} documents into {collection}")
            return ids
        except Exception as e:
            logger.error(f"Error inserting documents into {collection}: {e}")
            raise DatabaseError(f"Insert many failed: {e}")

    def find_one(self, collection: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find a single document in SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()])
            sql = f"SELECT * FROM {collection} WHERE {where_clause} LIMIT 1"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(query.values()))
                row = cursor.fetchone()
                return dict(row) if row else None
        except sqlite3.OperationalError:
            return None
        except Exception as e:
            logger.error(f"Error finding document in {collection}: {e}")
            raise DatabaseError(f"Find failed: {e}")

    def find_many(self, collection: str, query: Dict[str, Any] = None, limit: int = 0, skip: int = 0) -> List[Dict[str, Any]]:
        """Find multiple documents in SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            query = query or {}
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()]) if query else "1=1"
            sql = f"SELECT * FROM {collection} WHERE {where_clause}"

            if skip > 0:
                sql += f" OFFSET {skip}"
            if limit > 0:
                sql += f" LIMIT {limit}"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(query.values()))
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except sqlite3.OperationalError:
            return []
        except Exception as e:
            logger.error(f"Error finding documents in {collection}: {e}")
            raise DatabaseError(f"Find many failed: {e}")

    def update_one(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update a single document in SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            update['_updated_at'] = datetime.utcnow().isoformat()
            set_clause = ', '.join([f"{k} = ?" for k in update.keys()])
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()])
            sql = f"UPDATE {collection} SET {set_clause} WHERE {where_clause} LIMIT 1"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(list(update.values()) + list(query.values())))
                logger.debug(f"Updated {cursor.rowcount} document(s) in {collection}")
                return cursor.rowcount
        except Exception as e:
            logger.error(f"Error updating document in {collection}: {e}")
            raise DatabaseError(f"Update failed: {e}")

    def update_many(self, collection: str, query: Dict[str, Any], update: Dict[str, Any]) -> int:
        """Update multiple documents in SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            update['_updated_at'] = datetime.utcnow().isoformat()
            set_clause = ', '.join([f"{k} = ?" for k in update.keys()])
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()])
            sql = f"UPDATE {collection} SET {set_clause} WHERE {where_clause}"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(list(update.values()) + list(query.values())))
                logger.debug(f"Updated {cursor.rowcount} document(s) in {collection}")
                return cursor.rowcount
        except Exception as e:
            logger.error(f"Error updating documents in {collection}: {e}")
            raise DatabaseError(f"Update many failed: {e}")

    def delete_one(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete a single document from SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()])
            sql = f"DELETE FROM {collection} WHERE {where_clause} LIMIT 1"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(query.values()))
                logger.debug(f"Deleted {cursor.rowcount} document(s) from {collection}")
                return cursor.rowcount
        except Exception as e:
            logger.error(f"Error deleting document from {collection}: {e}")
            raise DatabaseError(f"Delete failed: {e}")

    def delete_many(self, collection: str, query: Dict[str, Any]) -> int:
        """Delete multiple documents from SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()])
            sql = f"DELETE FROM {collection} WHERE {where_clause}"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(query.values()))
                logger.debug(f"Deleted {cursor.rowcount} document(s) from {collection}")
                return cursor.rowcount
        except Exception as e:
            logger.error(f"Error deleting documents from {collection}: {e}")
            raise DatabaseError(f"Delete many failed: {e}")

    def count(self, collection: str, query: Dict[str, Any] = None) -> int:
        """Count documents in SQLite table."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            query = query or {}
            where_clause = ' AND '.join([f"{k} = ?" for k in query.keys()]) if query else "1=1"
            sql = f"SELECT COUNT(*) as count FROM {collection} WHERE {where_clause}"

            with self._get_cursor() as cursor:
                cursor.execute(sql, tuple(query.values()))
                result = cursor.fetchone()
                return result['count'] if result else 0
        except sqlite3.OperationalError:
            return 0
        except Exception as e:
            logger.error(f"Error counting documents in {collection}: {e}")
            raise DatabaseError(f"Count failed: {e}")

    def create_index(self, collection: str, field: str, ascending: bool = True) -> None:
        """Create an index on a field in SQLite."""
        if not self.is_connected():
            raise ConnectionError("Not connected to SQLite")

        try:
            index_name = f"idx_{collection}_{field}"
            order = "ASC" if ascending else "DESC"
            sql = f"CREATE INDEX IF NOT EXISTS {index_name} ON {collection} ({field} {order})"

            with self._get_cursor() as cursor:
                cursor.execute(sql)
                logger.debug(f"Created index on {field} in {collection}")
        except Exception as e:
            logger.error(f"Error creating index on {field}: {e}")
            raise DatabaseError(f"Index creation failed: {e}")

    def _ensure_table(self, collection: str, document: Dict[str, Any]) -> None:
        """Ensure table exists for the collection."""
        try:
            # Check if table exists
            cursor = self.connection.cursor()
            cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{collection}'")

            if not cursor.fetchone():
                # Create table based on document structure
                columns = []
                for key, value in document.items():
                    col_type = "TEXT"
                    if isinstance(value, int):
                        col_type = "INTEGER"
                    elif isinstance(value, float):
                        col_type = "REAL"
                    elif isinstance(value, bool):
                        col_type = "INTEGER"

                    columns.append(f"{key} {col_type}")

                columns.append("id INTEGER PRIMARY KEY AUTOINCREMENT")
                sql = f"CREATE TABLE {collection} ({', '.join(columns)})"

                with self._get_cursor() as cursor:
                    cursor.execute(sql)
                    logger.debug(f"Created table {collection}")
        except Exception as e:
            logger.error(f"Error ensuring table {collection}: {e}")
            raise DatabaseError(f"Table creation failed: {e}")


class DatabaseFactory:
    """Factory for creating database instances."""

    @staticmethod
    def create(db_type: str = None, **kwargs) -> Database:
        """
        Create a database instance.

        Args:
            db_type: Type of database ('mongodb' or 'sqlite'). 
                    Defaults to HIBA_DB_TYPE environment variable or 'mongodb'
            **kwargs: Additional arguments passed to database constructor

        Returns:
            Database instance

        Raises:
            ValueError: If db_type is invalid
        """
        db_type = db_type or os.getenv("HIBA_DB_TYPE", "mongodb").lower()

        if db_type == "mongodb":
            return MongoDBDatabase(**kwargs)
        elif db_type == "sqlite":
            return SQLiteDatabase(**kwargs)
        else:
            raise ValueError(f"Unsupported database type: {db_type}")


# Global database instance
_db_instance: Optional[Database] = None


def get_database(db_type: str = None, **kwargs) -> Database:
    """
    Get or create a global database instance.

    Args:
        db_type: Type of database ('mongodb' or 'sqlite')
        **kwargs: Additional arguments for database creation

    Returns:
        Database instance
    """
    global _db_instance

    if _db_instance is None:
        _db_instance = DatabaseFactory.create(db_type, **kwargs)
        _db_instance.connect()

    return _db_instance


def close_database() -> None:
    """Close the global database connection."""
    global _db_instance

    if _db_instance:
        _db_instance.disconnect()
        _db_instance = None
