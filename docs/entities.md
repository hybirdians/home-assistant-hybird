# Entities

What you get depends on what your panel measures. A value Hybird does not have shows as unknown,
and a device without any reading as unavailable.

## Breakers

| Entity | Meaning |
| --- | --- |
| Power, Energy | What the circuit draws now, and has drawn in total |
| Current, Voltage | Phase A, with the other phases as attributes |
| Temperature | Of the breaker |
| Leakage current | Current that does not return through the circuit |
| **Load** | The most loaded phase as a share of the breaker's rated current |
| **Standby power** | The lowest quarter of an hour in the last 24 hours, on average |
| State | Whether it is on |
| **Alarm** | On while an alarm you set up in Hybird is firing for this breaker. The attribute `alarms` names them |
| Events | Turned on or off, threshold exceeded and back within thresholds. The attribute `reason` tells why it turned off, if the breaker can tell |
| Interval energy, Interval avg power, Flip count, Max leakage | The latest quarter of an hour |

Load needs to know the rated current of the breaker's model. Standby power needs most of a day of
readings, so it can take until the next day to appear on a new panel, and again after an outage.

## Panels

| Entity | Meaning |
| --- | --- |
| Total breaker power, Total breaker energy | The sum of the breakers Hybird lists for the panel. Unknown while one of them has no reading |
| **Highest breaker load** | The load of the most loaded breaker, named in the attribute `breaker` |
| **Standby power** | What the breakers drew together in their quietest quarter of an hour |
| **Alarm** | On while an alarm is firing for anything in the panel. The attribute `alarms` tells which and where |
| Health, Health score | Hybird's latest daily health report |
| Recent events | The time of the latest event, with the last ten as an attribute |
| Connectivity | Whether the panel has reported within five minutes |
| Events | Controller online and offline, alarm triggered and cleared |

Alarms belong to a Hybird account. If you see a panel that another account shares with you, it has
no Alarm entities.

## Meters, RCDs and virtual meters

Meters have power, energy, frequency, power factor and the latest quarter of an hour. RCDs have
State and Events. Breaker sets that are marked as a virtual meter in Hybird get power and energy
for all of their breakers together.

## Dashboards

The **Hybird** dashboard in the sidebar has a view for each panel. It follows your panels by
itself, so it cannot be edited; to change something, use the same entities on a dashboard of your
own.

The **Energy** dashboard gets your breakers, grouped by panel, along with meters and virtual
meters. Nothing you set up there is changed, and what you remove stays removed.
