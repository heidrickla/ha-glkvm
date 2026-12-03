# Configuration

![The GL.iNet KVM setup screen asking for the address and password](images/setup.png)

Setup asks for the address and password; a discovered unit asks only for the password.

## Adding a unit

1. Install through HACS (or the Marketplace) and restart Home Assistant when it asks. Without the button: search for GL.iNet KVM, download it and restart.
2. A unit on the same network as Home Assistant usually shows up by itself under Settings -> Devices & Services as Discovered. Press Add on it and go to step 4.
3. Otherwise go to Settings -> Devices & Services -> Add Integration -> GL.iNet KVM.
4. GL.iNet KVM: enter the unit's IP address (a discovered unit has it already) and the password you log in to its web interface with, and press Submit.

The Advanced section of that screen holds the port, the username and the certificate check; the defaults fit a stock unit. If the unit cannot be reached or refuses the login, the screen says so, opens Advanced and keeps what you typed.

## Discovery

Units on the same network as Home Assistant announce themselves over mDNS (`_glinet._tcp.local.`) and appear under Settings -> Devices & Services as a discovered device. Adding one that way asks only for the password; the address and port come from the announcement, and the serial the entry is keyed on is read from the unit once the login is accepted.

The announcement carries the unit's MAC address, and Home Assistant stores it with the entry. That is what lets a unit that changes IP address, on a DHCP lease renewal or a move to another subnet, be recognised as the one you already have: the entry follows it to the new address instead of offering you a second copy of the same KVM. A unit added by hand gets its MAC stored at setup, so it is discoverable when it later moves.

The entry follows only a unit that proves it is the same one. At every setup the entry stores the SHA-256 of the certificate the unit presents. The entry's credentials go to an announced address only over a connection presenting that certificate, and the serial read there must be the entry's. An address that fails either check is ignored and the entry stays where it is; Reconfigure moves it by hand.

If your network does not carry mDNS between Home Assistant and the unit, add it by address instead. Nothing else depends on discovery.

## Setup fields

| Field | Where | Meaning |
|---|---|---|
| Host | First screen (by hand only) | The unit's LAN IP address. Prefer the IP to a `.local` name: with more than one unit, mDNS can answer for the wrong one. |
| Password | First screen | The password you log in to the unit's web interface with. Leave it empty if authentication is disabled on the unit, which then accepts any login. |
| Port | Advanced (by hand only) | 443 unless you have moved the web interface. |
| Username | Advanced | `admin`, the one login stock firmware has. |
| Verify the KVM's certificate | Advanced | Off by default. The unit ships a self-signed certificate for `localhost`; turn this on only if you have installed your own. |
| Two-factor secret | Advanced | Only when two-factor authentication is on: the base32 secret the unit showed when 2FA was set up (the text under the QR code, also what kvmd keeps in its `totp.secret`). Spaces, dashes, lower case and missing `=` padding are accepted; it is stored normalised. Leave it empty otherwise. |

With a secret set, every request sends the password followed by the current six-digit code (RFC 6238: HMAC-SHA1, 30-second step), computed fresh for that request. Each poll first asks the unit whether two-factor is on (`/api/2fa/is_enabled`, which answers without credentials), and while it is off the password goes without a code, so a secret left stored after 2FA is turned off on the unit does no harm. That is what kvmd's own check expects: it takes the last six characters of the password as the code and accepts the current step or one either side. Home Assistant's clock has to be right to within about 30 seconds of the unit's. The secret is never logged and is redacted from diagnostics, and it never goes back to the browser, including after a form error.

Setup checks the credentials against the unit and reads its serial number before the entry is created, so a wrong password or a wrong address is caught on the form. The serial is the entry's unique id: adding a unit that is already configured updates its existing entry with the address, port and credentials you just entered instead of creating a second one. When the form comes back with an error, everything you typed is kept except the password.

## Reconfiguring

Settings -> Devices & Services -> GL.iNet KVM -> Reconfigure changes the address, port, credentials, two-factor secret or certificate check. The address must still answer as the same unit, and a blank password or a blank two-factor secret keeps the current one. Reconfigure and reauthentication fill an empty username with `admin`. There are no options beyond these.

When the unit starts refusing the credentials, Home Assistant stops polling and asks for them again. It stops rather than retrying because GL.iNet's firmware locks the account after repeated failed logins. Each poll checks the credentials once before its concurrent reads, so a changed password costs one failed login. Reauthentication, like reconfigure, keeps the stored two-factor secret when its field is left blank, so a changed password is all that needs typing. The new credentials are checked against the serial the entry was set up for: if a different KVM has been put at that address, the form says so rather than quietly handing this entry's device, entities and history to another unit.

## Removing it

Settings -> Devices & Services -> GL.iNet KVM -> Delete. That removes the entry, its device and every entity. Nothing is written to the unit.
