from alembic import command
from alembic.config import Config
from sqlalchemy import text

from scoutsignal.database import make_engine
from scoutsignal.models import DEMO_WORKSPACE


def test_upgrade_preserves_v01_workspace_and_review(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'legacy.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config("alembic.ini")
    command.upgrade(config, "0001")
    engine = make_engine(url)
    with engine.begin() as connection:
        for statement in (
            "INSERT INTO client_brands VALUES ('Legacy', 'brand')",
            "INSERT INTO competitors (brand_id, name, id) VALUES ('brand', 'Competitor', 'competitor')",
            "INSERT INTO monitored_pages (competitor_id, url, id) VALUES ('competitor', 'https://example.com', 'page')",
            "INSERT INTO page_snapshots (page_id, timestamp, text, id) VALUES ('page', 1, 'before', 'before'), ('page', 2, 'after', 'after')",
            "INSERT INTO change_events (page_id, before_id, after_id, timestamp, evidence, id) VALUES ('page', 'before', 'after', 2, '[]', 'change')",
            "INSERT INTO analyses (change_id, result, id) VALUES ('change', '{}', 'analysis')",
            "INSERT INTO experiment_proposals (analysis_id, experiment, status, decided_at, id) VALUES ('analysis', '{}', 'approved', 3, 'proposal')",
        ):
            connection.execute(text(statement))
    command.upgrade(config, "head")
    command.check(config)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT workspace_id FROM client_brands")) == DEMO_WORKSPACE
        assert connection.scalar(text("SELECT COUNT(*) FROM page_snapshots")) == 2
        assert connection.scalar(text("SELECT new_status FROM approval_audits")) == "approved"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    engine.dispose()
