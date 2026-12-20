# GL.iNet KVM for Home Assistant

Control a GL.iNet Comet KVM-over-IP unit from Home Assistant over your LAN, with no cloud: host power, screen, virtual USB drive, keyboard and mouse, Wake-on-LAN and the KVM's own health, as entities on one device.

![The GL.iNet KVM device page with power, virtual media and capture entities](docs/images/device.png)

The device page, captured against the test suite's recorded kvmd answers.

## Install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=heidrickla&repository=ha-glkvm&category=integration)

Press the button, download, and restart Home Assistant when it asks.

Manual install: copy `custom_components/glkvm/` into your Home Assistant `config/custom_components/` directory and restart.

Under Settings → Devices & services, select Add on a discovered unit or start setup here.

[![Open your Home Assistant instance and start setting up GL.iNet KVM.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=glkvm)

## Requirements

| Need | Detail |
|---|---|
| Device | GL.iNet Comet KVM: GL-RM1 Comet, GL-RM10 Comet Pro (firmware 1.8.1 or 1.10.0), GL-RM4PE Comet X (firmware 1.10.1 to 1.10.5). See [supported devices](docs/reference.md#supported-devices). |
| Firmware | Stock GL.iNet firmware, reached over `https://<unit>` on your LAN. |
| Account | The password of the unit's web interface, unless authentication is disabled on the unit. |
| Power control | GL.iNet's ATX board; on a Comet X, one per port. |
| Home Assistant | 2026.3 or newer. |

## Setup

| Field | What to enter |
|---|---|
| Host | The unit's LAN IP address. A discovered unit has it already. |
| Password | The password you log in to the unit's web interface with. Empty if authentication is disabled. |
| Port (Advanced) | 443 unless you have moved the web interface. |
| Username (Advanced) | `admin`, the one login stock firmware has. |
| Verify the KVM's certificate (Advanced) | Off by default; turn on only if you have installed your own certificate. |
| Two-factor secret (Advanced) | Only with two-factor authentication on: the base32 text under the QR code the unit showed at 2FA setup. |

Use Reconfigure to change the address, port, credentials, two-factor secret or certificate check.

## What you get

| Kind | Name | What it shows or does |
|---|---|---|
| switch | Host power | On when the host is powered; on and off press the power button (admin). |
| button | Power button, Hold power button, Reset | The front-panel buttons through the ATX board (admin). |
| camera | Screen | The current capture frame as a still image. |
| binary sensor | Video signal | Whether the host is putting out video. |
| sensor | Capture resolution, Capture frame rate | What the unit is capturing. |
| switch | Virtual media attached | Plugs the selected image into the host as a USB drive (admin). |
| select | Virtual media image | Which stored image the drive presents (admin). |
| sensor | Media storage free | Space left on the unit's media partition. |
| binary sensor | Keyboard connected, Mouse connected | Whether the host is talking to each half of the USB gadget. |
| switch | Mouse jiggler | Keeps the host awake (admin). |
| select | Mouse mode | Absolute, relative, hybrid or touch (admin). |
| button | Reset keyboard and mouse | Re-plugs the USB gadget (admin). |
| button | Wake *name* | One per Wake-on-LAN target stored on the unit (admin). |
| sensor | CPU temperature, CPU usage, Memory usage | The KVM's own health. |
| switch, button, binary sensor | *channel* | One per user-GPIO channel configured on the unit (admin for switches and buttons). |
| select, sensor | Active port | Comet X only: shows and switches the active port (select is admin). |
| binary sensor | Port 1 video to Port 4 video | Comet X only. Whether each HDMI input has a source. |
| binary sensor | Port 1 USB-C to Port 4 USB-C | Comet X only. Whether the KVM detects a USB-C link on each port. |
| action | `glkvm.type_text` | Types text into the host (admin). |
| action | `glkvm.send_keys` | Presses a key combination on the host (admin). |
| action | `glkvm.wake` | Sends a Wake-on-LAN packet from the KVM (admin). |
| action | `glkvm.power` | On, off, hard off or hard reset, on a Comet X for any port's host (admin). |
| action | `glkvm.set_active_port` | Switches a Comet X to a port (admin). |

Admin means a non-administrator's press or call is refused; automations and scripts run it. Full entity and action detail is in [docs/reference.md](docs/reference.md).

## Example

Get a notification when the host stops putting out video:

```yaml
automation:
  - alias: Rack host lost video
    triggers:
      - trigger: state
        entity_id: binary_sensor.rack_kvm_video_signal
        to: "off"
        for: "00:02:00"
    actions:
      - action: notify.mobile_app_phone
        data:
          message: The rack host has had no video for two minutes.
```

## Documentation

| Page | Covers |
|---|---|
| [docs/configuration.md](docs/configuration.md) | Setup screens, discovery, two-factor login, reconfigure, reauthentication, removal |
| [docs/reference.md](docs/reference.md) | Every entity and action, Comet X port switch and per-port power, supported devices, device behavior |
| [docs/examples.md](docs/examples.md) | Automations, scripts and a console-login blueprint |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Symptoms and fixes, debug logging, diagnostics |
| [docs/how-it-works.md](docs/how-it-works.md) | Polling, entity lifecycle, quality scale |
| [docs/development.md](docs/development.md) | Tests, checks and contributing |
| [Issues](https://github.com/heidrickla/ha-glkvm/issues) | Bug reports and requests |
| [CHANGELOG.md](CHANGELOG.md) | Changes by version |
| [LICENSE](LICENSE) | MIT |
