"""Tests for the GitHub org invite endpoint (endpoints/invite.py)"""
import asyncio
import types

import aiohttp
import pytest

import endpoints.invite
import plugins.configuration
import plugins.session


class FakeResponse:
    """The object returned by `async with session.post(...) as rv`."""

    def __init__(self, status, payload):
        self.status = status
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self):
        return self._payload


class FakeClientSession:
    """Stands in for aiohttp.ClientSession and returns a canned invite response."""

    status = 201
    payload: dict = {}
    posted: list = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def post(self, url, headers=None, json=None):
        FakeClientSession.posted.append((url, json))
        return FakeResponse(FakeClientSession.status, FakeClientSession.payload)


def fake_github(monkeypatch, status, payload=None):
    FakeClientSession.status = status
    FakeClientSession.payload = payload or {}
    FakeClientSession.posted = []
    monkeypatch.setattr(aiohttp, "ClientSession", FakeClientSession)


class FakeServer:
    def __init__(self):
        self.data = plugins.configuration.InterData()
        self.config = types.SimpleNamespace(
            github=types.SimpleNamespace(org="apache", token="x" * 40)
        )
        self.database = types.SimpleNamespace(client=None)


def make_session(github_login="gh-user", github_id=4242):
    session = plugins.session.SessionObject.__new__(plugins.session.SessionObject)
    session.credentials = plugins.session.SessionCredentials(
        uid="user", name="A User", email="user@apache.org", github_login=github_login
    )
    session.credentials.github_id = github_id
    return session


def test_invite_sent_on_201(monkeypatch):
    fake_github(monkeypatch, 201)
    rv = asyncio.run(endpoints.invite.process(FakeServer(), make_session(), {}))
    assert rv["okay"] is True
    assert "Invitation sent" in rv["message"]
    # the numeric id went to the org invitations endpoint as a direct member
    assert FakeClientSession.posted == [
        ("https://api.github.com/orgs/apache/invitations", {"invitee_id": 4242, "role": "direct_member"})
    ]


def test_already_invited_422_is_pending_not_error(monkeypatch):
    fake_github(monkeypatch, 422, {"message": "Validation Failed"})
    rv = asyncio.run(endpoints.invite.process(FakeServer(), make_session(), {}))
    assert rv["okay"] is True
    assert rv["pending"] is True
    assert "pending invitation" in rv["message"]


def test_other_status_reports_github_detail(monkeypatch):
    fake_github(monkeypatch, 500, {"message": "Server Error"})
    rv = asyncio.run(endpoints.invite.process(FakeServer(), make_session(), {}))
    assert rv["okay"] is False
    assert "500" in rv["message"]
    assert "Server Error" in rv["message"]


def test_missing_github_id_triggers_reauth(monkeypatch):
    server = FakeServer()
    server.data.people = []
    rv = asyncio.run(endpoints.invite.process(server, make_session(github_id=0), {}))
    assert rv["okay"] is False
    assert rv["reauth"] is True


def test_no_credentials_is_rejected():
    session = plugins.session.SessionObject.__new__(plugins.session.SessionObject)
    session.credentials = None
    rv = asyncio.run(endpoints.invite.process(FakeServer(), session, {}))
    assert rv["okay"] is False
