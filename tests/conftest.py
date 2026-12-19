import inspect
import socket

import pytest

from public_evidence_lab.service import Lab


@pytest.fixture(autouse=True)
def no_network(monkeypatch, request):
    """Offline tests fail on any socket connection, including inherited telemetry."""
    if request.node.get_closest_marker("local_model"):
        return

    original_connect = socket.socket.connect

    def denied(*args, **kwargs):
        # Windows implements asyncio's internal socketpair using a loopback pair.
        # Permit only that stdlib call site, never an application network connection.
        caller = inspect.currentframe().f_back
        fallback = getattr(socket, "_fallback_socketpair", None)
        if fallback and caller.f_code is fallback.__code__:
            return original_connect(*args, **kwargs)
        raise AssertionError("unexpected network access")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(socket.socket, "connect_ex", denied)
    monkeypatch.setattr(socket, "create_connection", denied)


@pytest.fixture
def lab(tmp_path):
    return Lab(tmp_path / "state")
