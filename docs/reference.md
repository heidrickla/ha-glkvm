# Reference

## Entities

| Entity | Type | What it is |
|---|---|---|
| Host power | switch | On when the ATX board reads the host as powered. On presses the power button; off presses it once, which asks the OS to shut down. |
| Power button, Hold power button, Reset | button | The three front-panel buttons through the ATX board. |
| Screen | camera | The current capture frame as a still image. |
| Video signal | binary sensor | Whether the host is putting out video on HDMI. |
| Capture resolution, Capture frame rate | sensor | What the unit is capturing right now. |
| Virtual media attached | switch | Whether the selected image is plugged into the host as a USB drive. Turning it on with no image selected is refused. |
| Virtual media image | select | Which stored image the drive presents. Changing it while attached is refused; detach first. |
| Media storage free | sensor | Space left on the unit's media partition. |
| Keyboard connected, Mouse connected | binary sensor | Whether the host is talking to each half of the USB gadget. |
| Mouse jiggler | switch | kvmd's jiggler, which keeps the host awake. On means it is running; unavailable when the unit's configuration disables it. |
| Mouse mode | select | Absolute, relative, hybrid or touch. |
| Reset keyboard and mouse | button | Re-plugs the USB gadget. |
| Wake *name* | button | One per Wake-on-LAN target stored on the unit. |
| CPU temperature, CPU usage, Memory usage | sensor | The KVM's own health (firmware 1.10.0 and later). |
| *channel* | switch, button or binary sensor | One per user-GPIO channel configured on the unit: relays, smart plugs, KVM switch ports. |
| Active port | select | Comet X only. Which of the four ports the KVM shows and types into; picking one switches. See [Port switch](#port-switch-comet-x). |
| Active port | sensor | Comet X only. The active port as the number printed on the unit, 1 to 4. |
| Port 1 USB-C ... Port 4 USB-C | binary sensor | Comet X only. Each port reports its USB-C link independently of HDMI and the active port. |
| Port 1 video ... Port 4 video | binary sensor | Comet X only. Whether a source is plugged in and putting out video on that port's HDMI input. |

Memory available, both network rates, the H.264 bitrate and the stream client count are there too, disabled by default.

The switches, buttons and selects operate the host or change the unit's settings, so they answer administrators only. A non-administrator's press is refused; an automation or script runs it.

## Actions

Every action takes the KVM to talk to as `config_entry_id`, because you may have more than one. In the UI it is a picker; in YAML it is the entry id, which the picker fills in for you when you switch the editor to YAML mode. An action called while that KVM is unloaded is refused in words rather than failing silently.

The five actions are administrator actions. A call from a non-administrator is refused; a call from an automation or script runs.

`glkvm.type_text` types text into the host over the USB keyboard. On a Comet X that is the host on the active port: the keyboard and mouse follow the switch, so switch first (select or `set_active_port`) and then type.

| Field | Required | Meaning |
|---|---|---|
| `config_entry_id` | yes | The KVM whose host to type into. |
| `text` | yes | What to type. Newlines are sent as Enter. |
| `slow` | no, default `false` | Add a delay between keys, for hosts that drop fast input. |

`glkvm.send_keys` presses a combination together on the host, then releases it. On a Comet X, the host on the active port.

| Field | Required | Meaning |
|---|---|---|
| `config_entry_id` | yes | The KVM whose host to send the keys to. |
| `keys` | yes | A list of key names as kvmd uses them: `ControlLeft`, `AltLeft`, `Delete`, `MetaLeft`, `KeyA`, `Digit1`, `Enter`, `Escape`, `F5`. At least one non-blank name. |

`glkvm.wake` sends a Wake-on-LAN packet from the KVM to a machine on its network.

| Field | Required | Meaning |
|---|---|---|
| `config_entry_id` | yes | The KVM to send the packet from. |
| `mac` | yes | The target's MAC address, `aa:bb:cc:dd:ee:ff` or `aa-bb-cc-dd-ee-ff`. Anything else is refused before the unit is asked. |

`glkvm.power` is the full set of ATX power actions. It refuses when the unit has no ATX board. On a Comet X it can target any port's host: see [Per-port power](#per-port-power-comet-x).

| Field | Required | Meaning |
|---|---|---|
| `config_entry_id` | yes | The KVM whose host to control. |
| `action` | yes | `on`, `off` (asks the OS to shut down), `off_hard` (cuts power), `reset_hard`. |
| `wait` | no, default `true` | Wait for the KVM to finish the action before returning. |
| `port` | no | Comet X only. The port whose host to control, `1` to `4` as printed on the unit. Without it, the host on the active port. |

`glkvm.set_active_port` switches a Comet X to one of its ports and checks that the KVM reports it as active. It refuses on a unit without the port switch, and refuses a port number the unit does not have.

| Field | Required | Meaning |
|---|---|---|
| `config_entry_id` | yes | The KVM to switch. |
| `port` | yes | The port, numbered as printed on the unit: `1` to `4`. Sent to kvmd as 0 to 3. |

```yaml
action: glkvm.set_active_port
data:
  config_entry_id: 0123456789abcdef0123456789abcdef
  port: 3
```

## Port switch (Comet X)

The GL-RM4PE has a four-port KVM switch built in. The integration reads it from `/api/switch` on every poll; every other Comet answers that endpoint with 404, which reads as "no switch" and creates none of these entities.

| Entity id (device named "KVM") | Unique id | What it is |
|---|---|---|
| `select.kvm_active_port` | `<serial>_active_port` | Options are the port names, and the current option is the active port. Selecting one sends `POST /api/switch/set_active?port=<0-3>` and checks the active port with `GET /api/switch` before reporting success. |
| `sensor.kvm_active_port` | `<serial>_active_port` | The active port as a number, 1 to 4, matching the labels on the unit. Unknown while kvmd reports no active port. |
| `binary_sensor.kvm_port_1_usb_c` ... `_port_4_usb_c` | `<serial>_port_1_usb` ... `<serial>_port_4_usb` | On when the corresponding `usb_otg.links` value is true. Missing values show as unavailable. Check keyboard and mouse operation separately on the selected host. |
| `binary_sensor.kvm_port_1_video` ... `_port_4_video` | `<serial>_port_1_video` ... `<serial>_port_4_video` | On while that port's HDMI input has a source (kvmd's `video.links`). Device class plug. |

The select and the sensor share a unique id; Home Assistant keys entities by platform as well, so they do not collide. The binary sensors are named and keyed by the printed port number, never by the port's name, so renaming a port changes neither.

Port names come from GL.iNet's web UI, which stores them in its own user config (`/api/system/get_config`, `port_names`). Where a port has no name there, kvmd's own port name is used, and failing that "Port 1" to "Port 4". Two ports with the same name get their port number appended, `Laptop (1)` and `Laptop (2)`, because a select's options must differ. Names changed in the web UI show at the next poll. The integration never writes names: GL's config endpoint replaces the whole document, and kvmd's `/api/switch/set_port_params` names do not survive a kvmd restart on this unit.

## Per-port power (Comet X)

A Comet X takes one GL.iNet ATX board per port. Each board plugs into the USB-A socket on the back that belongs to its port, and the unit powers only the active port's socket. So only the active port's host can be powered at a time, which is also what GL.iNet's own console says. The Host power switch and the Power button, Hold power button and Reset buttons act on the host on the active port, and follow the switch.

`glkvm.power` with a `port` powers a host on any port:

1. The KVM switches to that port, unless it is already active.
2. The action waits, for up to 15 seconds, for kvmd to report that port's board present. The board needs to enumerate once its socket is powered.
3. It checks the KVM is still on that port. Then it runs the action.

The KVM stays on that port afterwards. Switching back straight away would cut the board's USB power, possibly in the middle of a press. If no board answers on that port, or the port was switched away during the wait, nothing is pressed and the action fails with a message saying which. Port switches made through the select or `set_active_port` wait for a per-port power action in progress to finish.

```yaml
action: glkvm.power
data:
  config_entry_id: 0123456789abcdef0123456789abcdef
  port: 3
  action: "on"
```

kvmd also has its own per-port endpoints, `/api/switch/atx/power` and `/api/switch/atx/click`. On GL.iNet's firmware they answer `ok` but do nothing: the RM4PE's switch backend implements them as empty stubs, and the ATX lists in `/api/switch` are always empty. The integration does not use them.

## Supported devices

| Device | Firmware | Notes |
|---|---|---|
| GL-RM10 Comet Pro | 1.10.0 | Every entity and action is built against recorded answers from this unit. |
| GL-RM10 Comet Pro | 1.8.1 | No health sensors: that firmware has no `health` section, and a test covers an answer shaped that way. |
| GL-RM1 Comet | any | Same kvmd fork and API. |
| GL-RM4PE Comet X | 1.10.1, 1.10.3, 1.10.5 | Adds the port switch and per-port power. Port switching and two-factor login were tested on 1.10.1 hardware, and the 1.10.3 firmware was checked offline. On 1.10.5 the port switch, port names, camera, capture, virtual media and the HDMI and USB-C link sensors were checked on a unit driving four hosts. For per-port power, the rear USB-A socket follows the active port. |

The unit's kvmd is GL.iNet's fork of PiKVM 4.82. Upstream PiKVM units are not a target: the integration relies on GL.iNet's additions (`hdmi.signal`, the ATX board's power reading, the firmware version and hostname endpoints, the Wake-on-LAN list), and degrades where they are absent rather than guessing.

Stock firmware is what the integration expects. Every call goes to stock kvmd and GL.iNet endpoints over `https://<unit>`. No module the [glkvm-firmware](https://github.com/heidrickla/glkvm-firmware) project patches (Redfish, OCR, VNC, port 8888, Prometheus export) is on a path this integration uses. Two settings change what you see, both lines in the unit's `/etc/kvmd/override.yaml`; [Device behavior](#device-behavior) names them.

Home Assistant 2026.3 is the minimum because it is the release that reads a custom integration's brand images from its own folder.

## Device behavior

- The Screen camera is a still-image camera. kvmd serves the current frame as a JPEG; GL.iNet's live path is WebRTC and its raw H.264 stream is not something the camera platform can play. Cards refresh the still every two seconds.
- On stock firmware the camera has a picture only while GL.iNet's own web UI is watching, otherwise it reports no image. Their firmware starts kvmd's streamer on demand. Setting `kvmd: {streamer: {forever: true}}` in `/etc/kvmd/override.yaml` on the unit keeps it running, so the still is there at every refresh; a repair issue says so when the streamer has been stopped for three polls.
- Virtual media is offline on a stock 1.10.0 unit. That firmware ships the mass-storage functions unlinked from the USB gadget. Enabling USB functions in GL.iNet's own web UI fixes it without a shell (it writes the same keys to the unit's `boot.yaml`); so does setting `otg: {devices: {msd: {start_cdrom: true, start_flash: true}}}` in `override.yaml` and rebooting. A repair issue says so. Images smaller than 614,400 bytes are rejected by the unit's kernel.
- Power control needs GL.iNet's ATX board. Without it the power switch and the three buttons are unavailable, and the `power` action refuses.
- Keyboard connected and Mouse connected are lazy. kvmd updates them on the next successful write, so a host that has stopped polling the gadget still reads connected until something is typed.
- Port names are read-only here. Set them in GL.iNet's web UI; the integration picks them up at the next poll.
- On a Comet X, the camera, capture sensors, Video signal, keyboard and mouse, virtual media drive, and power entities follow the active port. The image library and its free space are shared by all ports. One ATX board answers at a time.
- Discovery needs mDNS to reach Home Assistant. The announcement is filtered on the model, so only Comet KVMs are offered; a unit on a segment that does not forward mDNS has to be added by address. A unit whose entry has no stored MAC yet is offered as a new device until its serial is read, at which point it is recognised and its address updated rather than duplicated.
