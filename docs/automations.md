# Automations

## Blueprints

Import one, and Home Assistant asks for the rest. Each comes with a notification that you can
replace with any action.

| | |
| --- | --- |
| **Breaker tripped** — tells which breaker turned off, and why | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fhybirdians%2Fhome-assistant-hybird%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fhybird%2Fbreaker_tripped.yaml) |
| **Breaker near its limit** — acts when a breaker carries too much for a while, and again once there is room after that | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fhybirdians%2Fhome-assistant-hybird%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fhybird%2Fbreaker_overload.yaml) |
| **Appliance finished** — acts when a washing machine or the like has run and stopped | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fhybirdians%2Fhome-assistant-hybird%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fhybird%2Fappliance_finished.yaml) |
| **Alarm** — acts on the alarms you set up in Hybird | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fhybirdians%2Fhome-assistant-hybird%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fhybird%2Falarm.yaml) |

### Let the car wait for the oven

Hybird measures, and Home Assistant switches whatever else it knows. With **Breaker near its
limit**:

- **Load**: *Highest breaker load* of the panel, or *Load* of one breaker
- **When too high**: pause the charger, such as turning off its switch
- **When there is room again**: turn it back on

The second actions follow every time the first have run. A charger that may be off already is
best saved as a scene and restored: when too high, `scene.create` with its switch in
`snapshot_entities` and then turn it off, and when there is room again, turn that scene on.

Readings arrive every 30 seconds, so this spares you a trip now and then. It does not protect
anything; the breaker does.

## Your own

Breakers, RCDs and panels have an **Events** entity. For a trigger on one kind of event, use its
attributes:

```yaml
triggers:
  - trigger: state
    entity_id: event.oven_events
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.oven_events
    attribute: event_type
    state: breaker_flipped_off
```

Every event in your Hybird account, including those without an entity, is also fired as
`hybird_event` with `event_type`, `created_at`, `subject_type`, `subject_id`, `message` and
`reason`.
