"""Shared pytest fixtures using an isolated temporary SQLite database."""

import pytest

from app import create_app
from config import Config


@pytest.fixture
def app_instance(tmp_path):
    db_file = tmp_path / "test_daily_brew.db"
    app = create_app(
        {
            "TESTING": True,
            "DB_PATH": db_file,
            "DATA_DIR": Config.DATA_DIR,
            "LLM_API_KEY": "",
            "SKIP_SEED": False,
        }
    )
    return app


@pytest.fixture
def client(app_instance):
    return app_instance.test_client()
