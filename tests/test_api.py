"""The client, against a scripted aiohttp stand-in.

Every answer is a body recorded from a real unit (or the exact error shape kvmd
produces), so what is asserted is how the client treats what the device
actually says.
"""

from __future__ import annotations

import asyncio
import hashlib
import json

import aiohttp
import pytest

from tests.pure import fixture, load

api = load("api")


class _Resp:
    def __init__(self, status: int, body: bytes, ctype: str) -> None:
        self.status = status
        self.headers = {"Content-Type": ctype}
        self._body = body

    async def read(self) -> bytes:
        return self._body

    async def __aenter__(self) -> _Resp:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


def _json(name_or_body: str | dict, status: int = 200) -> _Resp:
    body = fixture(name_or_body) if isinstance(name_or_body, str) else name_or_body
    return _Resp(status, json.dumps(body).encode(), "application/json; charset=utf-8")


class _Session:
    """Answers `request` from a script and records every call."""

    def __init__(self, responses: list[_Resp | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    def request(self, method: str, url: str, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def _client(session: _Session, **kwargs) -> api.GlkvmClient:
    kwargs.setdefault("username", "admin")
    kwargs.setdefault("password", "secret")
    return api.GlkvmClient(session, "192.0.2.15", **kwargs)


def _run(coro):
    return asyncio.run(coro)


def test_credentials_travel_as_kvmd_headers():
    session = _Session([_json("auth_check.json")])
    _run(_client(session).check_auth())
    call = session.calls[0]
    assert call["headers"] == {"X-KVMD-User": "admin", "X-KVMD-Passwd": "secret"}
    assert call["url"] == "https://192.0.2.15/api/auth/check"


def test_no_credentials_means_no_auth_headers():
    session = _Session([_json("auth_check.json")])
    _run(_client(session, username=None, password=None).check_auth())
    assert session.calls[0]["headers"] == {}


def test_base_url_honours_a_non_default_port():
    session = _Session([])
    assert _client(session).base_url == "https://192.0.2.15"
    assert _client(session, port=8888).base_url == "https://192.0.2.15:8888"
    assert _client(session).host == "192.0.2.15"


def test_verify_ssl_is_passed_through_to_aiohttp():
    session = _Session([_json("auth_check.json"), _json("auth_check.json")])
    _run(_client(session, verify_ssl=False).check_auth())
    _run(_client(session, verify_ssl=True).check_auth())
    assert session.calls[0]["ssl"] is False
    assert session.calls[1]["ssl"] is True


def test_a_pinned_certificate_is_checked_by_aiohttp_on_every_request():
    pin = hashlib.sha256(b"unit certificate").hexdigest()
    session = _Session([_json("auth_check.json")])
    _run(_client(session, cert_sha256=pin).check_auth())
    ssl = session.calls[0]["ssl"]
    assert isinstance(ssl, aiohttp.Fingerprint)
    assert ssl.fingerprint == bytes.fromhex(pin)


def test_a_fingerprint_mismatch_is_a_connection_error():
    mismatch = aiohttp.ServerFingerprintMismatch(b"a" * 32, b"b" * 32, "host", 443)
    session = _Session([mismatch])
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(session, cert_sha256="ab" * 32).check_auth())


class _Writer:
    def __init__(self, der: bytes | None) -> None:
        self._der = der
        self.closed = False

    def get_extra_info(self, name: str):
        assert name == "ssl_object"
        der = self._der

        class _SslObject:
            def getpeercert(self, binary_form: bool = False):
                assert binary_form
                return der

        return _SslObject()

    def close(self) -> None:
        self.closed = True

    async def wait_closed(self) -> None:
        return None


def test_the_certificate_digest_is_read_from_a_bare_handshake(monkeypatch):
    der = b"unit certificate"
    writer = _Writer(der)
    seen: dict = {}

    async def open_connection(host, port, *, ssl):
        seen.update(host=host, port=port, ssl=ssl)
        return object(), writer

    monkeypatch.setattr(asyncio, "open_connection", open_connection)
    session = _Session([])
    digest = _run(_client(session, port=8443).get_certificate_sha256())
    assert digest == hashlib.sha256(der).hexdigest()
    assert (seen["host"], seen["port"]) == ("192.0.2.15", 8443)
    # A TLS handshake and nothing else: no HTTP request, so no credentials.
    assert session.calls == []
    assert writer.closed


def test_a_failed_or_empty_handshake_is_a_connection_error(monkeypatch):
    async def refused(host, port, *, ssl):
        raise ConnectionRefusedError("refused")

    monkeypatch.setattr(asyncio, "open_connection", refused)
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(_Session([])).get_certificate_sha256())

    async def no_certificate(host, port, *, ssl):
        return object(), _Writer(None)

    monkeypatch.setattr(asyncio, "open_connection", no_certificate)
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(_Session([])).get_certificate_sha256())


def test_a_401_is_an_auth_error():
    session = _Session([_json("unauthorized.json", status=401)])
    with pytest.raises(api.GlkvmAuthError):
        _run(_client(session).check_auth())


def test_a_200_with_ok_false_is_still_an_error():
    # Some of GL.iNet's own endpoints answer this way.
    session = _Session(
        [
            _json(
                {"ok": False, "result": {"error": "BadRequestError", "error_msg": "no"}}
            )
        ]
    )
    with pytest.raises(api.GlkvmResponseError) as excinfo:
        _run(_client(session).get_atx())
    assert excinfo.value.error == "BadRequestError"


def test_a_non_json_answer_is_an_error_not_a_crash():
    session = _Session([_Resp(200, b"<html>login</html>", "text/html")])
    with pytest.raises(api.GlkvmResponseError):
        _run(_client(session).get_atx())


def test_connection_failures_are_connection_errors():
    session = _Session([aiohttp.ClientConnectionError("refused"), TimeoutError()])
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(session).get_atx())
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(session).get_atx())


def test_get_system_asks_only_for_the_cheap_fields():
    session = _Session([_json("info.json")])
    info = _run(_client(session).get_system())
    assert info.serial == "0123456789ABCDEF"
    assert session.calls[0]["params"] == {"fields": "system,meta"}


def test_health_validator_error_means_not_available():
    # Firmware 1.8.1 has no health submanager and says so with a 400.
    session = _Session([_json("info_health_validator_error.json", status=400)])
    assert _run(_client(session).get_health()) is None


def test_health_on_1_10_0():
    session = _Session([_json("info.json")])
    health = _run(_client(session).get_health())
    assert health is not None and health.cpu_temp == 47.03
    assert session.calls[0]["params"] == {"fields": "health"}


def test_gl_only_endpoints_degrade_to_none_when_absent():
    session = _Session(
        [
            _Resp(404, b"<html>nginx 404</html>", "text/html"),
            _Resp(404, b"<html>nginx 404</html>", "text/html"),
            _Resp(404, b"<html>nginx 404</html>", "text/html"),
        ]
    )
    client = _client(session)
    assert _run(client.get_firmware()) is None
    assert _run(client.get_hostname()) is None
    assert _run(client.get_wol_targets()) == ()


def test_gl_endpoints_when_present():
    session = _Session([_json("upgrade_version.json"), _json("get_hostname.json")])
    client = _client(session)
    fw = _run(client.get_firmware())
    assert fw is not None and fw.model == "RM10"
    assert _run(client.get_hostname()) == "GL-RM10-Example"


def test_the_network_config_carries_the_units_own_mac():
    session = _Session([_json("network_config.json")])
    net = _run(_client(session).get_network_config())
    assert net is not None and net.mac == "94:83:c4:00:02:15"
    assert session.calls[0]["url"].endswith("/api/system/get_network_config")


def test_a_firmware_without_the_network_endpoint_reports_no_mac():
    session = _Session([_Resp(404, b"<html>nginx 404</html>", "text/html")])
    assert _run(_client(session).get_network_config()) is None


def test_only_a_404_means_absent_on_the_gl_only_endpoints():
    """Anything else is a fault and has to reach the caller.

    Swallowing a 500 or a 403 the way a 404 is swallowed would read as
    "this firmware does not have it" and hide a unit that is unwell.
    """
    error = {"ok": False, "result": {"error": "Error", "error_msg": "boom"}}
    session = _Session([_json(error, status=500)] * 5)
    client = _client(session)
    for read in (
        client.get_firmware,
        client.get_hostname,
        client.get_network_config,
        client.get_health,
        client.get_wol_targets,
    ):
        with pytest.raises(api.GlkvmResponseError):
            _run(read())


def test_snapshot_returns_the_jpeg():
    session = _Session([_Resp(200, b"\xff\xd8\xff\xe0jpeg", "image/jpeg")])
    assert _run(_client(session).get_snapshot()) == b"\xff\xd8\xff\xe0jpeg"


def test_snapshot_503_means_no_frame_yet():
    # kvmd answers 503 while its streamer is not running.
    body = {"ok": False, "result": {"error": "UnavailableError", "error_msg": "No"}}
    session = _Session([_json(body, status=503)])
    assert _run(_client(session).get_snapshot()) is None


def test_snapshot_needs_credentials_too():
    session = _Session([_json("unauthorized.json", status=401)])
    with pytest.raises(api.GlkvmAuthError):
        _run(_client(session).get_snapshot())


def test_snapshot_that_is_not_an_image_is_an_error():
    session = _Session([_json({"ok": True, "result": {}})])
    with pytest.raises(api.GlkvmResponseError):
        _run(_client(session).get_snapshot())


def test_type_text_sends_the_text_as_the_body():
    # A ?text= query parameter returns 200 and types nothing.
    session = _Session([_json({"ok": True, "result": {}})])
    _run(_client(session).hid_type_text("echo hi\n"))
    call = session.calls[0]
    assert call["method"] == "POST"
    assert call["url"].endswith("/api/hid/print")
    assert call["data"] == b"echo hi\n"
    assert call["params"] == {"limit": "0", "slow": "0"}


def test_shortcut_joins_the_keys_for_kvmd():
    session = _Session([_json({"ok": True, "result": {}})])
    _run(_client(session).hid_send_shortcut(["ControlLeft", " AltLeft", "Delete"]))
    assert session.calls[0]["url"].endswith("/api/hid/events/send_shortcut")
    assert session.calls[0]["params"] == {"keys": "ControlLeft,AltLeft,Delete"}


def test_shortcut_with_no_keys_is_refused_before_any_request():
    session = _Session([])
    with pytest.raises(ValueError):
        _run(_client(session).hid_send_shortcut(["", "  "]))
    assert session.calls == []


def _atx_state(busy: bool) -> _Resp:
    return _json({"ok": True, "result": {"enabled": True, "busy": busy, "power": "on"}})


@pytest.fixture
def no_sleep(monkeypatch):
    slept: list[float] = []

    async def sleep(delay: float) -> None:
        slept.append(delay)

    monkeypatch.setattr(asyncio, "sleep", sleep)
    return slept


def test_atx_power_validates_the_action_locally(no_sleep):
    session = _Session([_json({"ok": True, "result": {}}), _atx_state(False)])
    client = _client(session)
    with pytest.raises(ValueError):
        _run(client.atx_power("explode"))
    assert session.calls == []
    _run(client.atx_power("off"))
    assert session.calls[0]["url"].endswith("/api/atx/power")
    assert session.calls[0]["params"] == {"action": "off", "wait": "0"}


def test_atx_click():
    session = _Session([_json({"ok": True, "result": {}})])
    client = _client(session)
    with pytest.raises(ValueError):
        _run(client.atx_click("kick"))
    assert session.calls == []
    _run(client.atx_click("power_long", wait=False))
    assert session.calls[0]["url"].endswith("/api/atx/click")
    assert session.calls[0]["params"] == {"button": "power_long", "wait": "0"}
    assert len(session.calls) == 1


def test_no_atx_command_asks_kvmd_to_wait(no_sleep):
    # GL.iNet's ATX plugin answers wait=1 with HTTP 500 (heidrickla/ha-glkvm#2).
    for call in (
        lambda c: c.atx_click("power"),
        lambda c: c.atx_click("reset", wait=True),
        lambda c: c.atx_power("on"),
        lambda c: c.atx_power("reset_hard", wait=False),
    ):
        session = _Session([_json({"ok": True, "result": {}}), _atx_state(False)])
        _run(call(_client(session)))
        assert session.calls[0]["method"] == "POST"
        assert session.calls[0]["params"]["wait"] == "0"


def test_waiting_polls_busy_until_the_press_is_over(no_sleep):
    session = _Session(
        [
            _json({"ok": True, "result": {}}),
            _atx_state(True),
            _atx_state(True),
            _atx_state(False),
        ]
    )
    _run(_client(session).atx_click("power_long"))
    assert [c["method"] for c in session.calls] == ["POST", "GET", "GET", "GET"]
    assert all(c["url"].endswith("/api/atx") for c in session.calls[1:])
    assert no_sleep == [api._ATX_POLL, api._ATX_POLL]


def test_a_press_still_running_at_the_deadline_is_a_connection_error(
    no_sleep, monkeypatch
):
    monkeypatch.setattr(api, "_ATX_WAIT", 0.0)
    session = _Session([_json({"ok": True, "result": {}}), _atx_state(True)])
    with pytest.raises(api.GlkvmConnectionError):
        _run(_client(session).atx_power("off_hard"))
    assert len(session.calls) == 2


def test_a_busy_refusal_is_raised_without_polling(no_sleep):
    busy = {"ok": False, "result": {"error": "AtxIsBusyError", "error_msg": "busy"}}
    session = _Session([_json(busy, status=409)])
    with pytest.raises(api.GlkvmResponseError):
        _run(_client(session).atx_click("reset"))
    assert len(session.calls) == 1


def test_msd_commands():
    session = _Session([_json({"ok": True, "result": {}})] * 2)
    client = _client(session)
    _run(client.msd_select_image("ubuntu.iso"))
    _run(client.msd_set_connected(True))
    assert session.calls[0]["url"].endswith("/api/msd/set_params")
    assert session.calls[0]["params"] == {"image": "ubuntu.iso", "cdrom": "1"}
    assert session.calls[1]["url"].endswith("/api/msd/set_connected")
    assert session.calls[1]["params"] == {"connected": "1"}


def test_hid_params_and_reset():
    session = _Session([_json({"ok": True, "result": {}})] * 3)
    client = _client(session)
    _run(client.hid_set_jiggler(False))
    _run(client.hid_set_mouse_output("usb_rel"))
    _run(client.hid_reset())
    assert session.calls[0]["params"] == {"jiggler": "0"}
    assert session.calls[1]["params"] == {"mouse_output": "usb_rel"}
    assert session.calls[2]["url"].endswith("/api/hid/reset")


def test_gpio_and_wol_commands():
    session = _Session([_json({"ok": True, "result": {}})] * 3)
    client = _client(session)
    _run(client.gpio_switch("relay", True))
    _run(client.gpio_pulse("demo_button"))
    _run(client.wol_wake("02:00:00:00:00:01"))
    assert session.calls[0]["params"] == {"channel": "relay", "state": "1", "wait": "1"}
    assert session.calls[1]["params"] == {"channel": "demo_button", "wait": "1"}
    assert session.calls[2]["params"] == {"mac": "02:00:00:00:00:01"}


def test_no_read_asks_for_the_extras_section():
    """Every /api/info read names its fields, and never `extras`.

    On GL.iNet's firmware the extras submanager asks a systemd D-Bus that
    does not exist and logs an error on the unit for every call while still
    answering 200; a bare /api/info includes it. Measured in kvmd.log by the
    firmware session, 2026-09-02.
    """
    ok = _json({"ok": True, "result": {}})
    session = _Session([ok] * 11 + [_Resp(200, b"\xff\xd8\xff", "image/jpeg")])
    client = _client(session)
    for read in (
        client.check_auth,
        client.get_system,
        client.get_firmware,
        client.get_hostname,
        client.get_health,
        client.get_atx,
        client.get_msd,
        client.get_streamer,
        client.get_hid,
        client.get_gpio,
        client.get_wol_targets,
        client.get_snapshot,
    ):
        _run(read())
    info_calls = [c for c in session.calls if c["url"].endswith("/api/info")]
    assert info_calls, "the identity and health reads go through /api/info"
    for call in info_calls:
        fields = (call["params"] or {}).get("fields", "")
        assert fields, f"bare /api/info requested: {call['url']}"
        assert "extras" not in fields.split(",")


# ------------------------------------------------------------ two-factor


RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # base32 of "12345678901234567890"


def _twofa(enabled: bool) -> _Resp:
    """/api/2fa/is_enabled as kvmd answers it, recorded off on a GL-RM10."""
    return _json({"ok": True, "result": {"enabled": enabled}})


def test_a_totp_secret_appends_the_current_code_to_the_password():
    # RFC 6238's SHA-1 vector at T=59 is 94287082; kvmd checks six digits.
    session = _Session([_twofa(True), _json("auth_check.json")])
    client = _client(session, totp_secret=RFC_SECRET, clock=lambda: 59.0)
    _run(client.check_auth())
    assert session.calls[0]["url"] == "https://192.0.2.15/api/2fa/is_enabled"
    assert session.calls[1]["headers"] == {
        "X-KVMD-User": "admin",
        "X-KVMD-Passwd": "secret287082",
    }


def test_the_code_is_computed_afresh_for_every_request():
    now = [59.0]
    session = _Session([_twofa(True), _json("auth_check.json"), _json("atx.json")])
    client = _client(session, totp_secret=RFC_SECRET, clock=lambda: now[0])
    _run(client.check_auth())
    now[0] = 1111111109.0
    _run(client.get_atx())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "secret287082"
    assert session.calls[2]["headers"]["X-KVMD-Passwd"] == "secret081804"


def test_the_secret_is_accepted_as_an_authenticator_app_shows_it():
    session = _Session([_twofa(True), _json("auth_check.json")])
    written = "gezd gnbv gy3t qojq gezd gnbv gy3t qojq"
    client = _client(session, totp_secret=written, clock=lambda: 59.0)
    _run(client.check_auth())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "secret287082"


def test_an_empty_password_with_a_secret_sends_only_the_code():
    session = _Session([_twofa(True), _json("auth_check.json")])
    client = _client(session, password=None, totp_secret=RFC_SECRET, clock=lambda: 59)
    _run(client.check_auth())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "287082"


def test_a_unit_with_two_factor_off_gets_the_bare_password_despite_a_secret():
    # 2FA turned off on the unit with the secret still stored: kvmd would read
    # an appended code as part of the password and refuse every login.
    session = _Session(
        [_json("twofa_is_enabled.json"), _json("auth_check.json"), _json("atx.json")]
    )
    client = _client(session, totp_secret=RFC_SECRET, clock=lambda: 59.0)
    _run(client.check_auth())
    _run(client.get_atx())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "secret"
    assert session.calls[2]["headers"]["X-KVMD-Passwd"] == "secret"


def test_two_factor_turned_back_on_is_seen_at_the_next_check():
    session = _Session(
        [
            _twofa(False),
            _json("auth_check.json"),
            _twofa(True),
            _json("auth_check.json"),
        ]
    )
    client = _client(session, totp_secret=RFC_SECRET, clock=lambda: 59.0)
    _run(client.check_auth())
    _run(client.check_auth())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "secret"
    assert session.calls[3]["headers"]["X-KVMD-Passwd"] == "secret287082"


def test_firmware_without_the_two_factor_endpoint_still_gets_the_code():
    session = _Session(
        [_Resp(404, b"<html>nginx 404</html>", "text/html"), _json("auth_check.json")]
    )
    client = _client(session, totp_secret=RFC_SECRET, clock=lambda: 59.0)
    _run(client.check_auth())
    assert session.calls[1]["headers"]["X-KVMD-Passwd"] == "secret287082"


def test_a_two_factor_answer_without_a_flag_reads_as_unknown():
    session = _Session([_json({"ok": True, "result": {}})])
    assert _run(_client(session).get_twofa_enabled()) is None


def test_a_two_factor_endpoint_error_other_than_404_fails_the_check():
    session = _Session([_json("unauthorized.json", status=500)])
    client = _client(session, totp_secret=RFC_SECRET)
    with pytest.raises(api.GlkvmResponseError):
        _run(client.check_auth())


def test_a_blank_secret_means_no_second_factor():
    # Nor a question about it: the 2FA state is read only with a secret stored.
    session = _Session([_json("auth_check.json")])
    _run(_client(session, totp_secret="").check_auth())
    assert len(session.calls) == 1
    assert session.calls[0]["headers"]["X-KVMD-Passwd"] == "secret"


def test_a_malformed_secret_is_refused_at_construction():
    with pytest.raises(ValueError):
        _client(_Session([]), totp_secret="not base32!")


def test_without_a_username_no_code_is_sent_either():
    session = _Session([_twofa(True), _json("auth_check.json")])
    client = _client(session, username=None, totp_secret=RFC_SECRET)
    _run(client.check_auth())
    assert session.calls[1]["headers"] == {}


# ---------------------------------------------------------------- switch


def test_the_switch_is_read_from_api_switch():
    session = _Session([_json("switch_rm4pe.json")])
    state = _run(_client(session).get_switch())
    assert session.calls[0]["method"] == "GET"
    assert session.calls[0]["url"] == "https://192.0.2.15/api/switch"
    assert state is not None
    assert state.active_port == 0
    assert state.port_count == 4
    assert state.video_links == (True, False, True, True)


def test_a_unit_without_the_switch_answers_404_and_has_none():
    # Every Comet but the GL-RM4PE: kvmd does not register the route.
    session = _Session([_Resp(404, b"404: Not Found", "text/plain")])
    assert _run(_client(session).get_switch()) is None


def test_any_other_switch_error_reaches_the_caller():
    error = {"ok": False, "result": {"error": "Error", "error_msg": "boom"}}
    session = _Session([_json(error, status=500), _json("unauthorized.json", 401)])
    client = _client(session)
    with pytest.raises(api.GlkvmResponseError):
        _run(client.get_switch())
    with pytest.raises(api.GlkvmAuthError):
        _run(client.get_switch())


@pytest.mark.parametrize("port", range(4))
def test_set_active_sends_and_confirms_the_zero_based_port(port):
    switch = fixture("switch_rm4pe.json")
    switch["result"]["summary"]["active_port"] = port
    session = _Session([_json({"ok": True, "result": {}}), _json(switch)])
    _run(_client(session).switch_set_active(port))
    call, readback = session.calls
    assert call["method"] == "POST"
    assert call["url"] == "https://192.0.2.15/api/switch/set_active"
    assert call["params"] == {"port": str(port)}
    assert call["data"] is None
    # Switching waits for the hardware; it gets the command timeout.
    assert call["timeout"] is api._TIMEOUT_COMMAND
    assert readback["method"] == "GET"
    assert readback["url"] == "https://192.0.2.15/api/switch"


@pytest.mark.parametrize("reported_port", [0, -1])
def test_set_active_fails_when_the_hardware_does_not_confirm_the_target(reported_port):
    switch = fixture("switch_rm4pe.json")
    switch["result"]["summary"]["active_port"] = reported_port
    session = _Session([_json({"ok": True, "result": {}}), _json(switch)])
    with pytest.raises(api.GlkvmError, match="did not confirm port 3"):
        _run(_client(session).switch_set_active(2))


def test_set_active_fails_if_the_switch_disappears_before_readback():
    session = _Session(
        [_json({"ok": True, "result": {}}), _Resp(404, b"404: Not Found", "text/plain")]
    )
    with pytest.raises(api.GlkvmError, match="did not confirm port 3"):
        _run(_client(session).switch_set_active(2))


@pytest.mark.parametrize("port", [-1, True, 1.5, "2"])
def test_set_active_refuses_a_bad_port_before_any_request(port):
    session = _Session([])
    with pytest.raises(ValueError):
        _run(_client(session).switch_set_active(port))
    assert session.calls == []


def test_port_names_come_from_gl_user_config():
    session = _Session([_json("system_get_config.json")])
    names = _run(_client(session).get_port_names())
    assert session.calls[0]["url"].endswith("/api/system/get_config")
    assert names == ("Workstation", None, "Build box", "Media player")


def test_port_names_absent_endpoint_or_key_is_none():
    session = _Session(
        [
            _Resp(404, b"404: Not Found", "text/plain"),
            _json({"ok": True, "result": {"success": True, "config": {}}}),
        ]
    )
    client = _client(session)
    assert _run(client.get_port_names()) is None
    assert _run(client.get_port_names()) is None


def test_port_names_other_errors_reach_the_caller():
    error = {"ok": False, "result": {"error": "BadRequestError", "error_msg": "x"}}
    session = _Session([_json(error, status=502)])
    with pytest.raises(api.GlkvmResponseError):
        _run(_client(session).get_port_names())
