# Troubleshooting

| Symptom | Cause |
|---|---|
| Setup says "Could not reach a KVM at that address" | Home Assistant cannot route to the unit, or the port is wrong. Try the unit's web UI from the Home Assistant host's network. |
| Setup says the credentials were rejected, and they are right | The unit has locked the account after failed logins. Wait it out, or log in through the unit's web UI. If the unit has two-factor authentication on, the two-factor secret under Advanced is missing or wrong, or Home Assistant's clock is more than about 30 seconds off. |
| Setup says the two-factor secret is not base32 | Copy the text under the QR code the unit showed at 2FA setup, not a six-digit code. |
| No Active port or Port video entities | The unit has no port switch (only the GL-RM4PE has one), or its switch has not answered a read yet. |
| Everything is unavailable | The unit is unreachable. The log has one line saying so and one when it recovers. |
| One group of entities is unavailable while the rest are fine | The endpoint behind that group failed on the last poll. Turn on debug logging: the coordinator names each failed section. |
| The KVM is not discovered | Home Assistant sees mDNS only on networks it is attached to, and the announcement is filtered on the model. Add the unit by address. |
| A KVM that changed address is not followed | Its entry has no stored certificate yet, or the unit presents a different certificate (after a reset, or a firmware that regenerates it). Use Reconfigure to set the new address. |
| A discovered KVM you already have is offered as a new device | Its entry has no stored MAC yet. Adding it anyway is safe: it is recognised by its serial and updates the entry you have. |
| Camera and capture sensors unavailable, the rest fine | The streamer is not running on the unit. See [Device behavior](reference.md#device-behavior). |
| Virtual media entities unavailable, the rest fine | The mass-storage gadget is offline. See [Device behavior](reference.md#device-behavior). |
| Power entities unavailable, the rest fine | No ATX board is attached to the unit. On a Comet X, none on the active port's USB-A socket. |
| `power` with a `port` says no ATX board answered | That port has no board in its own USB-A socket on the back, or the board took longer than 15 seconds to appear. |
| No CPU temperature, CPU usage or Memory usage sensors | The firmware has no health section (1.8.1), or the unit has not answered a health read yet. They appear on the first poll that has one. |
| A Wake button vanished | The target was removed from the unit's Wake-on-LAN list. |
| An action fails with "is not loaded" | The KVM's entry is unloaded or still retrying setup. Check its card under Devices & Services. |
| Typed text arrives garbled or not at all | Try `slow: true`, and check Keyboard connected. `kvmd-otgconf --reset-gadget` on the unit re-plugs a gadget the host has stopped polling. |

## Debug logging

```yaml
logger:
  logs:
    custom_components.glkvm: debug
```

## Diagnostics

Download diagnostics from the device page for a report with the host, serial, credentials (the two-factor secret included), every MAC and IP address, every Wake-on-LAN target name, every user-GPIO channel name and every switch port name redacted. Stored image filenames are left in clear.
