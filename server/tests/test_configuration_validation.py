import pytest

from plugins.configuration import GitHubConfig, TaskConfig
from plugins.repositories import RepoConfig


def test_rejects_invalid_external_configuration(tmp_path):
    with pytest.raises(ValueError, match="Refresh rate"):
        TaskConfig({"refresh_rate": 1})
    with pytest.raises(ValueError, match="GitHub token"):
        GitHubConfig({"token": None})
    with pytest.raises(ValueError, match="Public repo"):
        RepoConfig({"public": str(tmp_path / "missing")})


def test_accepts_valid_configuration(tmp_path):
    assert TaskConfig({"refresh_rate": 60}).refresh_rate == 60
    assert RepoConfig({"public": str(tmp_path), "private": str(tmp_path)}).public == str(tmp_path)
