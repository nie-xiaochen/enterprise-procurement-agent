import pytest

import purchase_config as config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("PURCHASE_DATABASE_URL", raising=False)
    return tmp_path


def test_config_from_file(isolated_config):
    (isolated_config / ".env.business").write_text("PURCHASE_DATABASE_URL=postgresql://localhost/demo\n")
    assert config.get_purchase_dsn() == "postgresql://localhost/demo"


def test_env_takes_precedence(isolated_config, monkeypatch):
    (isolated_config / ".env.business").write_text("PURCHASE_DATABASE_URL=postgresql://localhost/file\n")
    monkeypatch.setenv("PURCHASE_DATABASE_URL", "postgresql://localhost/env")
    assert config.get_purchase_dsn() == "postgresql://localhost/env"


def test_missing_config_is_lazy():
    assert config.purchase_config(".env.business") == {}
    with pytest.raises(RuntimeError, match="PURCHASE_DATABASE_URL"):
        config.get_purchase_dsn()


def test_placeholder_rejected(monkeypatch):
    monkeypatch.setenv("PURCHASE_DATABASE_URL", "REPLACE_WITH_POSTGRESQL_DSN")
    with pytest.raises(RuntimeError, match="PURCHASE_DATABASE_URL"):
        config.get_purchase_dsn()


def test_purchase_model_config_from_env(monkeypatch):
    monkeypatch.setenv("AUTODL_MODEL", "GLM-5")
    assert config.purchase_config(".env.purchase_ai")["AUTODL_MODEL"] == "GLM-5"
    assert "AUTODL_MODEL" not in config.purchase_config(".env.business")
