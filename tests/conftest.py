"""Unit tests are intentionally isolated from external services."""
import socket

import pytest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Tests must not access the network")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
