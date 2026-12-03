# How it works

## Polling

Every 30 seconds the integration reads the unit's ATX, virtual media, streamer, HID, GPIO, health, Wake-on-LAN and port switch state, each from its own endpoint. A single endpoint failing leaves the rest live and makes only the entities that read it unavailable, so a section the unit has stopped answering for shows as unavailable rather than as the value it last confirmed. Only the unit being unreachable for all eight marks everything unavailable. A unit without the port switch answers that endpoint with 404, which is absence, not a failure. On a Comet X the port names are read alongside the switch; a failed names read keeps the names from the last one and is never counted as a failure. The camera fetches a frame when something asks for one.

Three sets of entities follow the unit between polls. Wake buttons are created for targets added on the unit and removed from the entity registry for targets deleted there, including deletions made while Home Assistant was not running. The health sensors are created the first time the unit's health section answers, so a read that failed at startup does not hide them until the next reload. The port switch entities are created the same way, the first time the switch answers.

The interval is thirty seconds because host power, video signal and attached media change at human speed, and the unit's CPU belongs to its video encoder. The unit also carries the same state as a push stream over `/api/ws`.

Everything talks to the unit over your LAN through the same API its own web interface uses.

## Quality scale

Built to Home Assistant's Integration Quality Scale, tracked rule by rule in [`quality_scale.yaml`](../custom_components/glkvm/quality_scale.yaml). All 54 rules are met; the six that do not apply here are marked `exempt` with the reason written out. `tools/validate_local.py` checks the file against the pinned rule list, so a rule that is simply missing fails rather than reading as complete, and it refuses a rule marked `done` that the rest of the repository contradicts. The scale is a core-integration concept; a custom integration builds to the rules and is not scored.
