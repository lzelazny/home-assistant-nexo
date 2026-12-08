[![en](https://img.shields.io/badge/lang-en-red.svg)](https://github.com/lzelazny/home-assistant-nexo/blob/main/README.md)
[![pl](https://img.shields.io/badge/lang-pl-yellow.svg)](https://github.com/lzelazny/home-assistant-nexo/blob/main/README.pl.md)

# home-assistant-nexo – Unofficial Home Assistant Integration for Nexwell/Nexo System

**Simple, unofficial integration for exposing devices managed by the Nexwell/Nexo system via the Multimedia Card.**

## Supported Features


This integration currently supports:

- **Lights and LEDs** – On/Off and brightness for dimmable resources
- **Dimmers and lighting groups** – Brightness, including LED groups
- **Switches and output groups** – On/Off
- **Binary Sensors** – On/Off  
- **Analog Sensors**
- **Blinds** – Open / Close / Stop / Set Position
- **Temperature**
- **Thermostats**  
- **Gates**  
- **Alarm Partitions**
- **Local weather station** – Temperature, wind and light observations
- **External commands** – Buttons for Nexo automations

### External command buttons

Commands announced by the bridge are added automatically, including commands
received after startup. To add command names manually, open the Nexo integration's
**Configure** page and enter comma separated names under
**Saved command names**.
Saving options reloads that integration entry. Each button targets its own bridge
and uses the current connection after reconnecting.

### Nexo control page

Open the gear on the Nexo integration to access one page with three collapsible
sections: **General Information**, **Send command**, and
**Inspect Init JSON**. The page has no sidebar entry and selects the bridge whose gear
you opened. Administrators can send a known or manually entered command, save
comma separated command names for button entities, and search, copy or download
the latest `initial_data` response. Saving command names reloads that bridge.

The overview shows the host, port, connection status, init receipt time, resource
counts by type, known command count and JSON size. The page refreshes every three
seconds. The snapshot is retained while reconnecting; reloading the integration
or restarting Home Assistant clears it until a new init response arrives.

The entry's **Download diagnostics** menu includes the snapshot with common
credential fields and the host redacted. The page's JSON download contains the
original payload; review it before sharing.

### Local weather

Weather observations come from the multimedia card's `set_weather` messages.
The weather entity becomes available when the station reports observations.
Temperature is reported in °C and wind speed in m/s, with unit conversion handled
by Home Assistant. No external forecast service is required.


## Installation

Requires **Home Assistant 2026.11.0 or newer** and a Nexwell Multimedia Card reachable on your network.

### Marketplace / HACS (recommended)

Nexo is available in the default **Marketplace / HACS catalog**. You do not need to add a custom repository. It remains a community integration installed through HACS, rather than a built-in Home Assistant Core integration.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=lzelazny&repository=home-assistant-nexo&category=integration)

1. Open Marketplace / HACS and search for **Nexo**, or use the button above.
2. Download the integration and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Nexo** and enter the card's IP address and port (default: **8766**).

### Updates

New GitHub releases are distributed through Marketplace / HACS. Read the release notes, install the update through HACS or its Home Assistant update entity, and restart Home Assistant. Updating Home Assistant Core alone does not update this integration.

**Already installed through a custom repository?** If you used `lzelazny/home-assistant-nexo`, keep your existing installation. No reinstallation, reconfiguration or manual removal of the custom repository entry is required. Catalog inclusion does not change your configuration, entity IDs or automations. Future updates continue to come from the same repository; check each release's notes for any changes that require action.

If you installed by copying files manually, download Nexo through Marketplace / HACS to let it manage future updates, then restart Home Assistant. Keep your existing Nexo configuration entry.

For maintainers: merge changes, update `version` in `custom_components/nexo/manifest.json`, pass tests and validation, then publish a GitHub Release with a matching version tag and release notes. Each release does not require another catalog submission.

### Manual installation


To install the integration:

1. **Copy the `nexo` folder** into your Home Assistant `custom_components` directory.

   ![Folder structure](img/folder_structure.jpg)

2. **Restart Home Assistant.**
3. Go to **Settings → Add Integration → nexo**.

   ![Add integration](img/add_integration.jpg)

4. **Enter the IP address** of your Nexwell Multimedia Card.

   ![Configuration wizard](img/config_wizard.jpg)
   
5. **You're all set! Enjoy your integration.**

   ![Enjoy](img/enjoy.jpg)

    
## License

This project is licensed under the [Apache 2.0 License](https://github.com/lzelazny/home-assistant-nexo/blob/main/LICENSE).


## Blind slats (1.6.2)

Blinds with `time_pulse > 0` gain tilt positioning on their existing cover entity. Resource IDs and existing height controls are unchanged. `blind_slope` reports the slat percentage directly (0–100); 255 or a missing value means unknown. A command does not optimistically change the reported position: the integration waits for a resource update. Ordinary blinds without a positive pulse time do not gain tilt controls.

```yaml
action: cover.set_cover_tilt_position
target:
  entity_id: cover.your_blind
data:
  tilt_position: 50
```

This sends `{"type":"resource","id":10226944,"cmd":{"blind_op":64,"blind_level":255,"blind_slope":50}}` for resource 10226944. Height is preserved. Use tilt positioning after height movement has stopped, as in TouchPanel. Percentages follow Nexo directly; the physical orientation at the endpoints depends on the installation and has not been verified on hardware.

## Individual weather sensors

In addition to the weather entity, `nexo_weather_sensors.py` exposes seven sensors using the same connection and weather model:

| Measurement | Source | Unit |
|---|---|---|
| Temperature | `air.temperature` | °C |
| Wind speed | `air.wind` | m/s |
| General illuminance | `light.low` | lx |
| North / east / south / west illuminance | `light.north/east/south/west` | klx |

The light units were confirmed against the installation. `light.intensity` is a calculated quantity and is not used as general illuminance. Values are not rescaled. Directional sensors use generic measurement entities with a light icon to preserve klx; HA's illuminance device class accepts lx only. All seven support measurement statistics.

New unique IDs are `{entry_id}_nexoweather_temperature`, `{entry_id}_nexoweather_wind_speed`, `{entry_id}_nexoweather_light`, and `{entry_id}_nexoweather_light_north/east/south/west`. Names start with `NexoWeather`; actual entity IDs are assigned by HA and can be renamed. Existing weather and other entity IDs are unchanged.

Both initial snapshots and live messages update the sensors. Missing readings remain unknown, zero is a valid measurement, and connection loss makes the weather entity and sensors unavailable. A new connection waits for fresh weather; old readings are not reused. One set of seven sensors is created per configured bridge, including when a station has not reported yet.
