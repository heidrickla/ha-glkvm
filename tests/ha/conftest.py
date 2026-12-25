"""Fixtures for the Home Assistant layer tests.

These run against Home Assistant on Linux. They skip when the harness is
absent, so the pure suite one level up still runs on a bare checkout.

THIS CONFTEST LIVES IN ITS OWN DIRECTORY ON PURPOSE. Its autouse fixture pulls
in Home Assistant machinery, and a conftest applies to everything at or below
its directory; in tests/ it would attach to the pure tests and error them all.

The client is replaced by FakeClient, which answers from the same recorded
bodies the pure tests use, parsed by the real models. Commands are recorded
rather than sent.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.glkvm.api import GlkvmConnectionError
from custom_components.glkvm.const import DOMAIN
from custom_components.glkvm.models import (
    AtxState,
    FirmwareInfo,
    GpioState,
    Health,
    HidState,
    MsdState,
    NetworkConfig,
    StreamerState,
    SwitchState,
    SystemInfo,
    WolTarget,
)
from tests.pure import result

SERIAL = "0123456789ABCDEF"
HOST = "192.0.2.15"
WOL_MAC = "02:00:00:00:00:01"
# The unit's own MAC, as /api/system/get_network_config reports it and as the
# mDNS TXT record carries it (base64 of the twelve hex digits).
UNIT_MAC = "94:83:c4:00:02:15"
UNIT_MAC_TXT = "OTQ4M2M0MDAwMjE1"
# A GL-RM4PE's switch, from the shape it answers /api/switch with.
RM4PE_SWITCH = SwitchState.from_result(result("switch_rm4pe.json"))
# SHA-256 of the certificate the unit presents, as the entry stores it.
UNIT_CERT_SHA256 = "5f" * 32

ENTRY_DATA = {
    CONF_HOST: HOST,
    CONF_PORT: 443,
    CONF_USERNAME: "admin",
    CONF_PASSWORD: "secret",
    CONF_VERIFY_SSL: False,
}


@dataclass
class FakeClient:
    """Stands in for GlkvmClient. State comes from the recorded bodies."""

    host: str = HOST
    base_url: str = f"https://{HOST}"
    system: SystemInfo = field(
        default_factory=lambda: SystemInfo.from_info(result("info.json"))
    )
    firmware: FirmwareInfo | None = field(
        default_factory=lambda: FirmwareInfo.from_result(result("upgrade_version.json"))
    )
    hostname: str | None = "GL-RM10-Example"
    health: Health | None = field(
        default_factory=lambda: Health.from_info(result("info.json"))
    )
    atx: AtxState = field(
        default_factory=lambda: AtxState.from_result(result("atx.json"))
    )
    msd: MsdState = field(
        default_factory=lambda: MsdState.from_result(result("msd_with_image.json"))
    )
    streamer: StreamerState = field(
        default_factory=lambda: StreamerState.from_result(result("streamer.json"))
    )
    hid: HidState = field(
        default_factory=lambda: HidState.from_result(result("hid.json"))
    )
    gpio: GpioState = field(
        default_factory=lambda: GpioState.from_result(result("gpio_rich.json"))
    )
    wol: tuple[WolTarget, ...] = field(
        default_factory=lambda: WolTarget.list_from_result(result("wol_list.json"))
    )
    network: NetworkConfig | None = field(
        default_factory=lambda: NetworkConfig.from_result(result("network_config.json"))
    )
    # The GL-RM10 the fixtures come from has no port switch; a test that
    # wants one sets RM4PE_SWITCH (and port names) here.
    switch: SwitchState | None = None
    port_names: tuple[str | None, ...] | None = None
    # A GL-RM4PE's ATX board per 0-based port. Only the active port's board
    # is powered, so when this is set get_atx answers for the active port
    # (and with ATX disabled for a port that has no board).
    atx_by_port: dict[int, AtxState] | None = None
    # Called on every get_atx, before it answers: a test uses it to make a
    # board enumerate late or to switch the port mid-wait.
    on_get_atx: Callable[[FakeClient], None] | None = None
    snapshot: bytes | None = b"\xff\xd8\xff\xe0jpeg"
    # The certificate whatever answers presents. A client built pinned to
    # another one fails before any request: see fake_client below.
    cert_sha256: str = UNIT_CERT_SHA256
    # The addresses that certificate is valid for. None is any address; when
    # set, a client that verifies the certificate (and is not pinned) fails
    # against any other address, the way a hostname mismatch does.
    certificate_names: set[str] | None = None
    # When set, every call raises it - the way a whole unit fails.
    fail: Exception | None = None
    # One read at a time, keyed by the name below - the way a single endpoint
    # fails while the rest of the unit answers.
    read_fail: dict[str, Exception] = field(default_factory=dict)
    calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = field(
        default_factory=list
    )
    # Every credentialed read attempted, in order, whether or not it failed.
    reads: list[str] = field(default_factory=list)
    # The keyword arguments of every GlkvmClient construction, in order.
    constructed: list[dict[str, Any]] = field(default_factory=list)

    def _check(self, read: str | None = None) -> None:
        if read is not None:
            self.reads.append(read)
        if self.fail is not None:
            raise self.fail
        if read is not None and read in self.read_fail:
            raise self.read_fail[read]

    def _record(self, name: str, *args: Any, **kwargs: Any) -> None:
        self._check()
        self.calls.append((name, args, kwargs))

    def names(self) -> list[str]:
        return [name for name, _args, _kwargs in self.calls]

    # reads
    async def get_certificate_sha256(self) -> str:
        self._check("certificate")
        return self.cert_sha256

    async def check_auth(self) -> None:
        self._check("check_auth")

    async def get_system(self) -> SystemInfo:
        self._check("system")
        return self.system

    async def get_firmware(self) -> FirmwareInfo | None:
        self._check("firmware")
        return self.firmware

    async def get_hostname(self) -> str | None:
        self._check("hostname")
        return self.hostname

    async def get_network_config(self) -> NetworkConfig | None:
        self._check("network")
        return self.network

    async def get_health(self) -> Health | None:
        self._check("health")
        return self.health

    async def get_atx(self) -> AtxState:
        self._check("atx")
        if self.on_get_atx is not None:
            self.on_get_atx(self)
        if self.atx_by_port is not None and self.switch is not None:
            return self.atx_by_port.get(self.switch.active_port or 0, AtxState())
        return self.atx

    async def get_msd(self) -> MsdState:
        self._check("msd")
        return self.msd

    async def get_streamer(self) -> StreamerState:
        self._check("streamer")
        return self.streamer

    async def get_hid(self) -> HidState:
        self._check("hid")
        return self.hid

    async def get_gpio(self) -> GpioState:
        self._check("gpio")
        return self.gpio

    async def get_wol_targets(self) -> tuple[WolTarget, ...]:
        self._check("wol")
        return self.wol

    async def get_switch(self) -> SwitchState | None:
        self._check("switch")
        return self.switch

    async def get_port_names(self) -> tuple[str | None, ...] | None:
        self._check("port_names")
        return self.port_names

    async def get_snapshot(self) -> bytes | None:
        self._check()
        return self.snapshot

    # commands
    async def atx_power(self, action: str, *, wait: bool = True) -> None:
        self._record("atx_power", action, wait=wait)

    async def atx_click(self, button: str, *, wait: bool = True) -> None:
        self._record("atx_click", button, wait=wait)

    async def msd_set_connected(self, connected: bool) -> None:
        self._record("msd_set_connected", connected)

    async def msd_select_image(self, name: str, *, cdrom: bool = True) -> None:
        self._record("msd_select_image", name, cdrom=cdrom)

    async def hid_type_text(self, text: str, *, slow: bool = False) -> None:
        self._record("hid_type_text", text, slow=slow)

    async def hid_send_shortcut(self, keys) -> None:
        self._record("hid_send_shortcut", list(keys))

    async def hid_set_jiggler(self, enabled: bool) -> None:
        self._record("hid_set_jiggler", enabled)

    async def hid_set_mouse_output(self, output: str) -> None:
        self._record("hid_set_mouse_output", output)

    async def hid_reset(self) -> None:
        self._record("hid_reset")

    async def gpio_switch(
        self, channel: str, state: bool, *, wait: bool = True
    ) -> None:
        self._record("gpio_switch", channel, state, wait=wait)

    async def gpio_pulse(self, channel: str, *, wait: bool = True) -> None:
        self._record("gpio_pulse", channel, wait=wait)

    async def wol_wake(self, mac: str) -> None:
        self._record("wol_wake", mac)

    async def switch_set_active(self, port: int) -> None:
        self._record("switch_set_active", port)
        if self.switch is not None:
            self.switch = replace(self.switch, active_port=port)


@pytest.fixture(autouse=True)
async def enable_event_loop_debug() -> None:
    """The plugin's loop checks without the call stack every future would record.

    set_debug switches on the checks for callbacks on the wrong thread. get_debug is
    what each new future and task asks before it walks the stack, a third of a run.
    """
    loop = asyncio.get_running_loop()
    loop.set_debug(True)
    loop.get_debug = lambda: False  # type: ignore[method-assign]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Required for Home Assistant to load a custom component in tests."""
    return


class MismatchedCertificateClient:
    """A client pinned to a certificate the address does not present.

    aiohttp refuses such a connection before the request is written, so
    every call fails and nothing reaches the unit.
    """

    def __getattr__(self, name: str) -> Any:
        async def refuse(*_args: Any, **_kwargs: Any) -> None:
            raise GlkvmConnectionError(f"{name}: certificate fingerprint mismatch")

        return refuse


@pytest.fixture
def fake_client(monkeypatch) -> FakeClient:
    """Replace the real client wherever it is constructed."""
    fake = FakeClient()

    def client(*args: Any, cert_sha256: str | None = None, **kwargs: Any) -> Any:
        fake.constructed.append({**kwargs, "cert_sha256": cert_sha256})
        if cert_sha256 is not None and cert_sha256 != fake.cert_sha256:
            return MismatchedCertificateClient()
        host = args[1] if len(args) > 1 else kwargs.get("host")
        if (
            cert_sha256 is None
            and kwargs.get("verify_ssl")
            and fake.certificate_names is not None
            and host not in fake.certificate_names
        ):
            return MismatchedCertificateClient()
        return fake

    monkeypatch.setattr("custom_components.glkvm.GlkvmClient", client)
    monkeypatch.setattr("custom_components.glkvm.config_flow.GlkvmClient", client)
    return fake


@pytest.fixture
def config_entry() -> MockConfigEntry:
    # Titled "KVM" so entity ids read kvm_<name>.
    return MockConfigEntry(
        domain=DOMAIN, title="KVM", unique_id=SERIAL, data=dict(ENTRY_DATA)
    )


async def setup_entry(hass, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
