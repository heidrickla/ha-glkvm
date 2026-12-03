# Development

- `custom_components/glkvm/api.py`, `models.py` and `totp.py` import nothing from Home Assistant. `tests/test_api.py`, `tests/test_models.py` and `tests/test_totp.py` load them by path and run on a bare interpreter against `tests/fixtures/`, which are the bodies a real GL-RM10 sent, with its serial, hostname and the household's MAC and IP addresses replaced. `switch_rm4pe.json` and `system_get_config.json` are written in the shape a GL-RM4PE answers with, with invented port names; `test_totp.py` checks the code generator against the RFC 6238 test vectors.
- `tests/ha/` covers the Home Assistant layer with the client replaced by a fake that answers from the same fixtures. The GitHub `Tests` workflow runs it on every push against Home Assistant 2026.8.3 (pytest-homeassistant-custom-component 0.13.357) on Python 3.14, with mypy in strict mode and both suites measured into one coverage figure that fails the job under 95%. The suite skips where the Home Assistant test harness is absent.
- `python tools/validate_local.py` is the offline half of the hassfest and HACS checks plus every cross-file consistency check, including a scan for user-facing exceptions raised without a translation key. Its published-tree scan reads every file git lists except the binary suffixes, and refuses private IPv4 and IPv6 address literals, private-suffix and dotless URL hosts, and any host name listed in `HA_DEV_HOST_NAMES`, comma separated. The ordinary Forge lint job runs the validator on every push and pull request. The manually dispatched Home Assistant layer job also supplies the private name list. For the local landing gate, install PyYAML under Python 3.14 or set `GLKVM_VALIDATE_PYTHON` to the path of a Python 3.14 interpreter with PyYAML.
- `python tools/make_brand.py` regenerates the brand images and checks their sizes, transparency and fill.

```bash
python -m pytest tests/ -q
python -m ruff check . && python -m ruff format --check .
python -m mypy custom_components/glkvm
python tools/validate_local.py
```

The firmware work this was built on, including the provisioning that addresses the two stock-firmware behaviors in [docs/reference.md](reference.md#device-behavior), lives in the [glkvm-firmware](https://github.com/heidrickla/glkvm-firmware) repository.

Open an issue before a large change. Run the four commands above before sending one; the same checks run in CI. Commit messages follow Conventional Commits (`type(scope): description`).
