# Examples

## Turn the host on

Call this from Developer tools -> Actions. The host's power switch turns on.

```yaml
action: switch.turn_on
target:
  entity_id: switch.rack_kvm_host_power
```

## Backup window

Power a server on for a backup window and off afterwards:

```yaml
automation:
  - alias: Backup server on at 02:00
    triggers:
      - trigger: time
        at: "02:00:00"
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.rack_kvm_host_power
  - alias: Backup server off when the backup finishes
    triggers:
      - trigger: state
        entity_id: binary_sensor.backup_running
        to: "off"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.rack_kvm_host_power
```

## Lost video

Notify when the host stops putting out video:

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

## Boot a rescue image

Select it, attach it, reset the host:

```yaml
script:
  boot_rescue:
    sequence:
      - action: select.select_option
        target:
          entity_id: select.rack_kvm_virtual_media_image
        data:
          option: rescue.iso
      - action: switch.turn_on
        target:
          entity_id: switch.rack_kvm_virtual_media_attached
      - action: button.press
        target:
          entity_id: button.rack_kvm_reset
```

## Console login blueprint

Log in to a console that has no network yet. This one is a script blueprint, so the KVM is picked when the script is created from it; `!input` only resolves inside a blueprint.

```yaml
blueprint:
  name: Console login
  description: Type a login at a host's console and clear the screen.
  domain: script
  input:
    kvm:
      name: KVM
      selector:
        config_entry:
          integration: glkvm
sequence:
  - action: glkvm.type_text
    data:
      config_entry_id: !input kvm
      text: "root\n"
  - delay: "00:00:02"
  - action: glkvm.send_keys
    data:
      config_entry_id: !input kvm
      keys: ["ControlLeft", "KeyL"]
```

## Switch a Comet X port

```yaml
action: glkvm.set_active_port
data:
  config_entry_id: 0123456789abcdef0123456789abcdef
  port: 3
```
