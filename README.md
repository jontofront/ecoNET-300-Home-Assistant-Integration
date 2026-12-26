<!-- pyml disable md013 -->
# ecoNET-300 Home Assistant Integration

[![Code Formatter](https://img.shields.io/badge/Code%20Formatter-Ruff-000000?style=for-the-badge&logo=python)](https://github.com/astral-sh/ruff)
[![Latest Release](https://img.shields.io/github/v/release/jontofront/ecoNET-300-Home-Assistant-Integration?style=for-the-badge)](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/releases)
[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5?style=for-the-badge&logo=homeassistant)](https://github.com/hacs/integration)
[![Active Installs](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.econet300.total&label=Active%20Installs&style=for-the-badge&logo=homeassistant&color=41BDF5)](https://analytics.home-assistant.io)
[![HACS Action](https://img.shields.io/badge/HACS%20Action-passing-brightgreen?style=for-the-badge&logo=github)](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/actions/workflows/hacs.yml)
[![Stability](https://img.shields.io/badge/Stability-Stable-2ecc71?style=for-the-badge)](https://guidelines.denpa.pro/stability#stable)
[![Hassfest](https://img.shields.io/badge/Hassfest-Validated-brightgreen?style=for-the-badge&logo=homeassistant)](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/actions/workflows/hassfest.yaml)

> [!WARNING]
> **Do not update the ecoNET300 module to firmware 3.23.** Firmware 3.23.x (for example 3.23.5108) removes most of the module's local API: it no longer reports temperatures, the controller menu or editable settings, and it does not accept changes. This integration cannot work with it ([#269](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/269)).
>
> - Your version is shown as *Firmware* on the **PLUM ecoNET300** device page in Home Assistant, for example `3.2.3886`.
> - If econet24 offers to update the ecoNET300 software to 3.23, do not install it. Plum service has also updated some modules remotely.
> - Already on 3.23? Follow [#269](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/269) for the current status.

**Note:** This repository is a fork of the original [pblxptr/ecoNET-300-Home-Assistant-Integration](https://github.com/pblxptr/ecoNET-300-Home-Assistant-Integration). Most of the work was done by [@pblxpt](https://github.com/pblxpt), and we are very grateful for their efforts. Additionally, I maintained and supported this code up to version v0.3.3.

<div align="center">

| Home Assistant                                                                                                                                 | ecoNET300                                                                                                                                         | device                                                                                                                                                       |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| <img src="https://raw.githubusercontent.com/jontofront/ecoNET-300-Home-Assistant-Integration/master/images/ha.png" width="100" height="100" /> | <img src="https://raw.githubusercontent.com/jontofront/ecoNET-300-Home-Assistant-Integration/master/images/econet.webp" width="95" height="95" /> | <img src="https://raw.githubusercontent.com/jontofront/ecoNET-300-Home-Assistant-Integration/master/images/econet300_device.jpg" width="100" height="100" /> |

</div>

## Overview

The **ecoNET300 Home Assistant Integration** allows local control and monitoring of ecoNET300 devices directly from Home Assistant. It communicates over your local network via the ecoNET-300's native REST API, avoiding any external cloud services.

### ✨ Features

- **Local Operation**: No dependency on econet24.com cloud services
- **Easy Configuration**: Integrate directly via Home Assistant UI
- **Dynamic Entity Creation**: 165+ entities auto-discovered from your boiler's menu (v1.2.0+)
- **Boiler Control**: Turn your boiler ON/OFF directly from Home Assistant
- **Real-time Monitoring**: Monitor temperatures, fuel levels, and system status
- **Comprehensive API Access**: Access to 80+ API endpoints
- **Multiple Entity Types**: Sensors, Binary Sensors, Calendars, Events, Switches, Select, and Number entities
- **Parameter Locking**: Device-side locks reflected in Home Assistant UI
- **Repair Issues**: Automatic connection failure detection with one-click fix
- **Diagnostics Support**: Download diagnostics with core API data plus optional RM/`editParams` snapshots (v1.2.5+)

### 🌐 Language Support

The integration supports **7 languages** with comprehensive translations:

| Language     | Code | Status      | Coverage         |
| ------------ | ---- | ----------- | ---------------- |
| 🇬🇧 English   | `en` | ✅ Complete | Base language    |
| 🇵🇱 Polish    | `pl` | ✅ Complete | Full translation |
| 🇨🇿 Czech     | `cs` | ✅ Complete | 348 parameters   |
| 🇫🇷 French    | `fr` | ✅ Complete | 876 parameters   |
| 🇺🇦 Ukrainian | `uk` | ✅ Complete | 855 parameters   |
| 🇩🇪 German    | `de` | ✅ Complete | Full translation |

### 🏠 Supported Devices

- **ecoMAX810P-L TOUCH** controller from [Plum Sp. z o.o.](https://www.plum.pl/)
- **ecoMAX850R2-X** pellet boiler controller
- **ecoMAXX800R3** pellet boiler controller (`em` protocol, setpoints via `editParams`)
- **ecoMAX360** boiler controller
- **ecoMAX860P2-N** boiler controller
- **ecoMAX860P3-V** boiler controller
- **ecoSOL 500** solar collector system controller
- **ecoSOL 301** solar controller (flat `regParams` / `T1`, `P1`, …)
- **ecoSOL** solar thermal controller
- **SControl MK1** control module
- Other ecoNET300 compatible devices

---

## 📋 Table of Contents

1. [Installation](#-installation)
2. [Upgrading](#-upgrading)
3. [Configuration](#-configuration)
4. [Entities](#-entities)
5. [Diagnostics](#-diagnostics)
6. [Documentation](#-documentation)
7. [Versions](#-versions)
8. [Contributing](#-contributing)
9. [Support](#-support)

---

## 🚀 Installation

Requires Home Assistant **2026.8.0** or newer.

### Marketplace or HACS

From Home Assistant **2026.11**, HACS is built in. Open **Settings → Marketplace**.
On **2026.10 and older**, install [HACS](https://hacs.xyz/) first. The repository
is the same either way.

1. Add this repository as a custom repository, category **Integration**:

   ```text
   https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration
   ```

2. Search for **ecoNET300** and install it.
3. Restart Home Assistant.

### Manual Installation

1. Download or clone this repository.
2. Copy `custom_components/econet300` into your `<config_directory>/custom_components/`.
3. Restart Home Assistant.

---

## 🔄 Upgrading

**v1.2.0+ introduces significant new features** including 165+ dynamic entities, parameter locking, and the repair issues system. **No manual migration is required** — your existing configuration keeps working.

After upgrading:

1. Restart Home Assistant
2. Check **Settings → Devices & Services → ecoNET300** for new entities
3. New configuration entities are disabled by default. Mixer temperature setpoints are enabled. Enable the others as needed.

**📖 [Complete Migration Guide](docs/MIGRATION.md)**

---

## 🧰 Configuration

Integrate ecoNET300 via the user interface:

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=econet300)

Enter your local device **Host** (IP/domain) and **local** credentials — not your econet24.com cloud login.

After setup, open **Settings → Devices & Services → ecoNET300 → Configure** to adjust connection settings, polling intervals, device grouping, custom entities, and to generate diagnostics reports.

> Tip: For better graph granularity, lower the **regParams polling interval** in **Polling settings** (default 15s, minimum 5s).

**📖 [Complete Configuration Guide](docs/CONFIGURATION.md)** — manual setup steps, polling, device grouping, and custom entities.

---

## 🏠 Entities

The integration provides multiple entity types:

| Type           | Count | Description                            |
| -------------- | ----- | -------------------------------------- |
| Sensors        | 50+   | Temperature, status, alarms            |
| Binary Sensors | 25+   | Pumps, fans, connections, alarms       |
| Calendars      | 1-20  | Weekly heating schedules per component |
| Events         | 1     | Boiler alarm triggered / cleared       |
| Water Heater   | 1     | DHW temperature, target and work mode (ecoMAX360i) |
| Buttons        | 1     | DHW one-shot boost trigger (ecoMAX360i) |
| Switches       | 1     | Boiler ON/OFF control                  |
| Select         | 1+    | Heater mode, dynamic parameters        |
| Number         | 15+   | Temperature setpoints                  |

Starting with v1.2.0, the integration automatically discovers **165+ additional entities** from your boiler's remote menu via the `mergedData` API endpoint, with automatic type detection, category grouping, parameter locking, and mixer/ecoSTER support.

**📖 [Complete Entity Reference](docs/ENTITIES.md)** — full list of all entities with descriptions.

Related usage guides:

- **[Heating Schedules](docs/SCHEDULES.md)** — display weekly schedules as calendar entities
- **[Alarms & Events](docs/ALARMS_AND_EVENTS.md)** — alarm monitoring and push notifications
- **[Fuel Consumption](docs/FUEL_CONSUMPTION.md)** — track total fuel usage with the Riemann Sum helper
- **[Boiler Dashboard Example](examples/dashboard/README.md)** — ready-to-use `picture-elements` boiler and DHW dashboard example

---

## 🔧 Diagnostics

The integration includes comprehensive diagnostics support to help troubleshoot issues. Downloads include coordinator data, core endpoint snapshots, and **extended snapshots** (v1.2.5+): RM endpoints plus optional `editParams`, with automatic sensitive-data redaction.

To download: **Settings → Devices & Services → ecoNET300 → Download diagnostics**. For a one-click triage report (useful for GitHub issues, heat pumps, and controller variants), use **Configure → Generate diagnostics report**.

**📖 [Complete Diagnostics Documentation](docs/DIAGNOSTICS.md)**

---

## 📚 Documentation

All documentation lives in the [`docs/`](docs/) folder. Start here:

### Setup & Usage

| Guide | Description |
| ----- | ----------- |
| [Configuration](docs/CONFIGURATION.md) | Configure menu, polling, device grouping, custom entities |
| [Migration](docs/MIGRATION.md) | Upgrading between versions |
| [Entities](docs/ENTITIES.md) | Complete entity reference |
| [Heating Schedules](docs/SCHEDULES.md) | Display weekly schedules as calendar entities |
| [Alarms & Events](docs/ALARMS_AND_EVENTS.md) | Alarm monitoring and automations |
| [Fuel Consumption](docs/FUEL_CONSUMPTION.md) | Track total fuel usage |
| [Boiler Control](docs/BOILER_CONTROL_README.md) | Boiler ON/OFF switch behavior |
| [Boiler Dashboard Example](examples/dashboard/README.md) | `picture-elements` boiler, mixer and DHW dashboard example |
| [Diagnostics](docs/DIAGNOSTICS.md) | Diagnostics and troubleshooting |

### Reference & API

| Guide | Description |
| ----- | ----------- |
| [API v1 Documentation](docs/API_V1_DOCUMENTATION.md) | Complete API documentation (80+ endpoints) |
| [API Construction Guide](docs/API_CONSTRUCTION_GUIDE.md) | How API requests are built |
| [Dynamic Entity Validation](docs/DYNAMIC_ENTITY_VALIDATION.md) | Dynamic entity system (v1.2.0+) |
| [New API Endpoints](docs/NEW_API_ENDPOINTS_DISCOVERED.md) | Newly discovered endpoints |

### Device-Specific

| Device | Description |
| ------ | ----------- |
| [ecoMAX810P-L](docs/devices/ecoMAX810P-L/README.md) | Most feature-rich pellet controller |
| [ecoMAX360](docs/devices/ecoMAX360/README.md) | Boiler / heat pump controller |
| [ecoSOL 500](docs/devices/ecoSOL500/README.md) | Solar collector controller |
| [ecoMAX850R2-X](docs/ecoMAX850R2-X_DOCUMENTATION.md) | Pellet boiler controller |
| [ecoSOL Discovery](docs/ecoSOL_DISCOVERY_SUMMARY.md) | ecoSOL line discovery summary |

### Developer

| Guide | Description |
| ----- | ----------- |
| [Architecture](docs/ARCHITECTURE.md) | High-level integration architecture |
| [Developer Tools](docs/DEVELOPER_TOOLS_GUIDE.md) | Scripts and tooling |
| [Cloud Translations](docs/CLOUD_TRANSLATIONS.md) | Translation references and workflow |

---

## 📋 Versions

### What's New in v1.5.1

- **ecoMAX360i electrical power on H3.0.0 heat pump units ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286))**: **Electrical power** in kW, read from a part of the module's data that the integration did not use before. Thanks to [@BackuGL](https://github.com/BackuGL).
- **Missing number entities on pellet boilers ([#308](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/308))**: for example **30% Feeder operation** on ecoMAX810P-L. They are disabled by default. Thanks to [@plaaski](https://github.com/plaaski).
- **ecoSOL schedule calendars ([#307](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/307))**: no longer created, because ecoSOL uses another schedule format and they only gave errors. Thanks to [@kleszczeDerma](https://github.com/kleszczeDerma).
- **Diagnostics download ([#304](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/304))**: also works when the integration could not load. Thanks to [@The-Darjeeling](https://github.com/The-Darjeeling).

### What's New in v1.5.0

- **ecoMAX860D1-H air valves ([#290](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/290))**: **Primary air valve (PAV)** and **Secondary air valve (SAV)** opening in percent. Thanks to [@dangu](https://github.com/dangu).
- **Custom entities no longer disappear ([#301](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/301))**: adding a custom entity keeps the ones whose parameter has no value at that moment. Thanks to [@alpargarib](https://github.com/alpargarib).
- **Data age ([#303](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/303))**: counted from the time Home Assistant received the data, so a slow module no longer makes fresh data look older. Thanks to [@manana79](https://github.com/manana79).

### What's New in v1.4.1

- **ecoSOL `does not generate unique IDs` errors ([#291](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/291))**: the network binary sensors are created once. Thanks to [@WIIW](https://github.com/WIIW).
- **Device info deprecation warnings on Home Assistant 2026.12 ([#292](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/292))**: gone. Devices and entities do not change.
- **ecoMAX360i fan speed on H3.0.0 heat pump units ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286))**: shows the real rpm instead of a temperature. Thanks to [@BackuGL](https://github.com/BackuGL).

### What's New in v1.4.0

- **Home Assistant 2026.8.0 or newer is required ([#296](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/296))**: on older Home Assistant, HACS and the Marketplace do not offer this update and v1.3.10 keeps working. See the [Migration Guide](docs/MIGRATION.md).
- **ecoMAX360i H2.0.0 heat pump units ([#294](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/294))**: **Electrical power** showed the flow rate, and **Thermal power**, **COP**, **SCOP** and **Flow rate** stayed unknown. They now show the right values. Thanks to [@casimp](https://github.com/casimp). H4.0.0 units are unchanged.
- **ecoMAX360i energy counters**: electricity used and heat delivered, each for hot water and heating, in kWh for the **Energy Dashboard** (H2.0.0 units).

### What's New in v1.3.10

- **Temperature setpoints on older ecoMAX controllers ([#285](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/285))**: ecoMAXX800R3 and similar `em` controllers without the remote menu get writable boiler, hot water and mixer setpoints. Thanks to [@m-przybylski](https://github.com/m-przybylski). Controllers that already have the menu are unchanged. See [Temperature setpoints](docs/ENTITIES.md#temperature-setpoints).
- **Setpoint names ([#287](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/287))**: the boiler, hot water and mixer setpoint numbers now have names. They were shown as "Temperature" or as the mixer device name. Entity IDs stay the same.
- **New mixer setpoints are enabled**: a mixer setpoint created for the first time is visible immediately. One you already had keeps its enabled or disabled state.
- **Diagnostics**: the module UID and IP addresses are hidden in a downloaded diagnostics file.

### What's New in v1.3.9

- **Signal strength statistics ([#275](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/275))**: the Wi-Fi signal is read as a number again, so its long-term statistics continue. If Home Assistant shows the repair *The entity no longer has a state class*, do not delete the statistics; it should go away after the update and a restart.
- **Firmware 3.23 warning ([#269](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/269))**: do not update the ecoNET300 module to firmware 3.23, see the warning at the top.

### What's New in v1.3.8

- **ecoMAX360i DHW setpoint is back ([#279](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/279))**: `HDWTSetPoint (103)`, `HDWusermode (119)` and `HDWStartOneLoading (115)` are created again next to the **DHW** water heater, so automations and dashboards that used them work again. On new installs they are disabled by default. See [MIGRATION.md](docs/MIGRATION.md#upgrading-from-v137--ecomax360i-dhw-entities).

### What's New in v1.3.7

- **ecoMAX360i DHW water heater ([#274](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/274))**: a water heater for the cylinder temperature, the target and Off / On / Schedule, plus a **DHW boost** button. Only ecoMAX360i heat pumps. Other controllers keep `tempCWU` and `tempCWUSet`. See [Water heater and DHW boost](docs/ENTITIES.md#water-heater-and-dhw-boost-ecomax360i).
- **ecoMAX360i setpoints in 0.1 °C steps ([#273](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/273))**: Comfort and Eco setpoints of the heating circuits accept 21.5 °C like the ecoNET app, instead of being rounded to 22 °C. Circuit hysteresis and *Korekta_temperatury* become number entities; delete the old *Unavailable* ones as described in [MIGRATION.md](docs/MIGRATION.md#upgrading-from-v136--ecomax360i-01-c-setpoints).
- **Home Assistant 2026.11**: install and update from **Settings → Marketplace**. Older Home Assistant still uses HACS. Same repository.

### What's New in v1.3.6

- **Ready for aiohttp 4.0 ([#267](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/267))**: the integration logs in to the ecoNET300 module without aiohttp's deprecated `BasicAuth`, so it keeps working when Home Assistant updates aiohttp. Nothing changes for you.
- **Quiet log when the device is offline ([#255](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/255))**: one line when the module stops answering and one when it is back, instead of an error every 15 seconds. See [When the device is offline](docs/CONFIGURATION.md#when-the-device-is-offline).
- **Electric boilers in the Energy Dashboard ([#237](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/237))**: `totalEnergy` and `periodicEnergy` are kWh energy sensors, and the weather temperature shows *unknown* instead of 999 when the outdoor sensor is not connected. See [Electric and induction boilers](docs/ENTITIES.md#electric-and-induction-boilers).
- **Fuel consumption per day ([#203](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/discussions/203))**: [how to chart the kg burned per day, week or month](docs/FUEL_CONSUMPTION.md#consumption-per-day-week-or-month).

### What's New in v1.3.5

- **Ready for Home Assistant 2027.8 (#264)**: mixers, ecoSTER panels and the other sub-devices link to the *PLUM ecoNET300* controller with `via_device_id`, so the `via_device` deprecation warning on Home Assistant 2026.8 or newer is gone. Older Home Assistant versions work as before.
- **Alarm active**: the binary sensor was shown as *Problem* in English, Polish and German.
- **Connection repair**: *Connection to ecoNET300 device failed* no longer stays in **Repairs** after a restart when the connection works again.
- **HACS**: installs without the `Could not save ZIP file` log error.
- **No second *PLUM ecoNET300* device**: a module that was still starting could create one with unavailable `_2` entities. It is removed on the next start.

### What's New in v1.3.4

- **🌡️ ecoSTER setpoints (#236)**: change the day and night temperature of each ecoSTER room panel from Home Assistant. Party, holiday and antifreeze setpoints are available too (disabled by default).
- **No extra ecoSTER devices (#256)**: empty panel slots no longer get an *ecoSTER N* device. A leftover one can be deleted from its device page — see [Migration](docs/MIGRATION.md#upgrading-from-v133-to-v134--empty-ecoster-slots).

### What's New in v1.3.3

- **🇩🇪 German translation (#250)**: full German UI, thanks to @UlrichBoehm.
- **⚠️ Boiler mode mapping (#247, #244, #249)**: `mode: 1` is **Stop**, not Fire up. `mode` / `transmission` now use the official ecoNET `Mode{}` table (same as `statusCO`). Mode `6` stays **Cleaning**. Several state names changed (e.g. `work` → `operation`), so update automations that compare them — see [Migration](docs/MIGRATION.md#upgrading-from-v132-to-v133--mode--transmission-state-names).

### What's New in v1.3.2

- **ecoMAX360i periodic energy consumption**: native `ENERGY` sensor from `informationParams` 204 (Wh, `total_increasing`), so Energy dashboard no longer needs a Riemann sum over electrical power.

### What's New in v1.3.0

- **Schedule Calendar entities**: heating, mixer, and hot-water schedules are now native Home Assistant **Calendar** entities instead of text-based sensors.
- **Configurable polling and device grouping**: tune polling intervals per endpoint, and choose split (default) or single device grouping — via the options flow.
- **Health diagnostics**: `Data age`, `Consecutive failures`, `Last successful update`, and a `Live polling` connectivity sensor.
- **More heat-pump / Phoenix sensors** and an `editParams` catalog of editable parameters.
- **Cleaner entity list**: duplicate boiler-output sensors removed (running-state binary sensors kept), and registration/config values moved to **Diagnostics**.

> **Upgrading?** Old `*_schedule` text sensors and a few removed duplicate sensors may show as **Unavailable** — delete them manually. See the [Migration guide](docs/MIGRATION.md).

**📖 [Full Changelog](CHANGELOG.md)** — complete version history and release notes.

---

## 🤝 Contributing

We welcome contributions! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create a feature branch
3. Make your changes and test thoroughly
4. Submit a pull request

See the [Architecture](docs/ARCHITECTURE.md) and [Developer Tools](docs/DEVELOPER_TOOLS_GUIDE.md) guides to get started.

---

## 🙏 Acknowledgments

- **[@jontofront](https://github.com/jontofront)** - Current maintainer and developer
- **[@pblxpt](https://github.com/pblxpt)** - Original developer and maintainer up to v0.3.3
- **[@m-przybylski](https://github.com/m-przybylski)** - Legacy ecoMAX setpoint support (v1.3.10)
- **[@casimp](https://github.com/casimp)** - ecoMAX360i H2.0.0 heat pump support (v1.4.0)
- **[@dangu](https://github.com/dangu)** - ecoMAX860D1-H air valve sensors (v1.5.0)
- **[@alpargarib](https://github.com/alpargarib)** - Custom entities fix (v1.5.0)
- **[@manana79](https://github.com/manana79)** - Data age fix (v1.5.0)
- **[@KirilKurkianec](https://github.com/KirilKurkianec)** - Contributor and supporter
- **ecoNET300 Community** - For testing, feedback, and support
- **Plum Sp. z o.o.** - For creating the ecoNET300 system

---

## ⚠️ Disclaimer

This integration is not officially affiliated with or endorsed by Plum Sp. z o.o. Use at your own risk. The developers are not responsible for any damage to your equipment or system.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

## 📞 Support

If you encounter any issues or have questions:

1. Check the [Documentation](#-documentation)
2. Search existing [Issues](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues)
3. Create a new issue with detailed information about your problem (attach a diagnostics report when possible)

---

*This README was last updated on 2026-12-26 for v1.5.1.*
