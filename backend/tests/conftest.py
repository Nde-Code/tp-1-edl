import logging
import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

_test_db_directory = tempfile.TemporaryDirectory()
TEST_DB_FILE = os.path.join(_test_db_directory.name, "test.db")
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from src.app import app
from src.database import Base, get_db
from src.models import TaskModel

# N'affiche pas chaque requête HTTP du client de test sous les tests en échec
logging.getLogger("httpx2").setLevel(logging.WARNING)

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session")
def setup_test_database():
    """Crée les tables une seule fois pour tous les tests."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    _test_db_directory.cleanup()


@pytest.fixture(autouse=True)
def clear_test_data(setup_test_database):
    """Nettoie les données entre chaque test."""
    db = TestSessionLocal()
    try:
        db.query(TaskModel).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def client(setup_test_database):
    """Client de test avec base de données isolée."""
    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def pytest_configure(config):
    """Enregistre le marker e2e du TP 2 (exercice 6)."""
    config.addinivalue_line("markers", "e2e: mark test as end-to-end test (slow)")
