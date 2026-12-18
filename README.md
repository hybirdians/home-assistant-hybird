# Hybird Energy for Home Assistant

See every circuit in your [Hybird](https://hybird.energy/) smart panel in Home Assistant: what
each breaker draws, how close it is to its limit, what never switches off, and why a breaker
tripped.

![The Hybird dashboard](docs/images/dashboard.png)

- **Per breaker**: power, energy, current, voltage, temperature, leakage current, load and
  standby power
- **Per panel**: totals, the most loaded breaker, standby power, alarms, health and events
- **Meters, RCDs and virtual meters**, as you named them in Hybird
- **A dashboard and the Energy dashboard**, filled in without any setup
- **[Blueprints](docs/automations.md)** for tripped breakers, high load, finished appliances and
  alarms

It only reads. Switching breakers is not possible from Home Assistant.

You need a Hybird panel and Home Assistant 2026.11 or newer.

<!-- ha-marketplace:exclude-start -->

## Install

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=hybirdians&repository=home-assistant-hybird&category=integration)

Open the link, choose **Download**, and restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Set up

1. In Hybird, find yourself under **Users**, open **Tokens** and choose **Create API token**. Copy
   the token, as it is shown only once.
2. In Home Assistant, go to **Settings** → **Devices & services** → **Add integration** and pick
   **Hybird Energy**.
3. Enter the address you use for Hybird, such as `your-company.hybird.energy`, and the token.
4. Choose your panels.

Add a panel later with **Add panel** on the integration's page. Replace the token with
**Reconfigure** in the menu next to your Hybird address; Home Assistant asks for a new one by
itself if Hybird stops accepting it.

## Good to know

- Readings are updated every 30 seconds. Consumption per quarter of an hour, standby power and
  health are updated every 15 minutes.
- This is for insight and comfort, not for protection. Your breakers protect your installation,
  with or without Home Assistant.
- Panel totals add up the breakers. Meters are shown on their own, because Hybird does not know
  which circuits a meter covers.

[What every entity means](docs/entities.md) · [Automations](docs/automations.md) ·
[Changes](CHANGELOG.md)

## Help

If something is wrong with the integration, [open an
issue](https://github.com/hybirdians/home-assistant-hybird/issues) and attach the diagnostics:
**Settings** → **Devices & services** → **Hybird Energy** → menu → **Download diagnostics**. They
hold readings, but no names, addresses or tokens.

For help with your panel or your Hybird account, see [Hybird's help](https://help.hybird.energy).

## Contributing

Contributions are welcome. Install [mise](https://mise.jdx.dev/), then `mise run setup` installs
the dependencies and the git hooks, `mise run ci` runs the linter, the tests and the check that
nothing private gets published, and `mise run qa --keep` starts a real Home Assistant in Docker
with a made-up home in it, which is the easiest way to see a change. The test data is made up
too; never add data from a real installation.

The integration is made by Hybird and licensed under [Apache 2.0](LICENSE). It is not part of
Home Assistant itself.
