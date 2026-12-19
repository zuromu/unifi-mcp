"""One unparseable optional device field must not fail the whole Protect bootstrap.

uiprotect 16 types ``anonymousDeviceId`` as a UUID, but an Intercom Viewer
reports a value that is not one, and the SDK raised while parsing the
bootstrap: every device and the connection itself were lost.
"""

import json
from typing import Any
from uuid import UUID

import pytest
from uiprotect import ProtectApiClient
from unifi_core.protect.managers import connection_manager as module

ANONYMOUS_DEVICE_ID = UUID("6f1c2a3e-4b5d-4c7e-8f90-123456789abc")


def _bootstrap(anonymous_device_id: Any) -> dict[str, Any]:
    """A bootstrap the SDK parses, with one viewer carrying the given field."""
    return {
        "authUserId": "fixture-user",
        "accessKey": "fixture-key",
        "nvr": {
            "id": "fixture-nvr",
            "mac": "AA:BB:CC:DD:EE:FF",
            "type": "NVR",
            "version": "5.0.0",
            "hosts": ["192.0.2.1"],
        },
        "viewers": [
            {
                "id": "fixture-viewer",
                "mac": "11:22:33:44:55:66",
                "type": "Viewer",
                "anonymousDeviceId": anonymous_device_id,
            }
        ],
        "ringtones": [],
        "lastUpdateId": "0",
        "cameras": [],
        "users": [],
        "groups": [],
        "liveviews": [],
        "lights": [],
    }


def _client_answering(payload: dict[str, Any]) -> ProtectApiClient:
    """A real client whose HTTP exchange returns ``payload`` for the bootstrap."""
    client = ProtectApiClient(
        "controller.invalid",
        443,
        "fixture-user",
        "fixture-password",
        store_sessions=False,
        override_connection_host=True,
    )

    async def api_request_raw(url: str, method: str = "get", **kwargs: Any) -> bytes:
        assert url == "bootstrap"
        return json.dumps(payload).encode()

    client.api_request_raw = api_request_raw  # type: ignore[method-assign]
    return client


def _manager(monkeypatch: pytest.MonkeyPatch, client: ProtectApiClient) -> module.ProtectConnectionManager:
    monkeypatch.setattr(module, "ProtectApiClient", lambda *args, **kwargs: client)
    return module.ProtectConnectionManager(
        host="controller.invalid", username="fixture-user", password="fixture-password"
    )


@pytest.mark.asyncio
async def test_connect_keeps_a_viewer_with_a_non_uuid_anonymous_device_id(monkeypatch):
    client = _client_answering(_bootstrap("not-a-uuid"))
    manager = _manager(monkeypatch, client)
    try:
        assert await manager._connect_once() is None
        viewer = manager._client.bootstrap.viewers["fixture-viewer"]
        assert viewer.anonymous_device_id is None
    finally:
        await client.close_session()


@pytest.mark.asyncio
async def test_connect_keeps_a_valid_anonymous_device_id(monkeypatch):
    client = _client_answering(_bootstrap(str(ANONYMOUS_DEVICE_ID)))
    manager = _manager(monkeypatch, client)
    try:
        assert await manager._connect_once() is None
        viewer = manager._client.bootstrap.viewers["fixture-viewer"]
        assert viewer.anonymous_device_id == ANONYMOUS_DEVICE_ID
    finally:
        await client.close_session()
