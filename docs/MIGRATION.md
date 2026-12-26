# Migration Guide

This guide helps you upgrade between versions of the ecoNET-300 Home Assistant Integration.

---

## Version Compatibility Matrix

| From Version | To Version    | Migration Required | Notes                                      |
| ------------ | ------------- | ------------------ | ------------------------------------------ |
| v1.5.0       | v1.5.1        | No (cleanup only)  | H3 power (#286), numbers (#308), ecoSOL    |
| v1.4.1       | v1.5.0        | No                 | Air valves (#290), custom entities (#301)  |
| v1.4.0       | v1.4.1        | No                 | ecoSOL IDs (#291), DeviceInfo, fan (#286)  |
| v1.3.10      | v1.4.0        | HA 2026.8 or newer | Minimum HA (#296), ecoMAX360i H2 (#294)    |
| v1.3.9       | v1.3.10       | No                 | Legacy setpoints (#285), names (#287)     |
| v1.3.8       | v1.3.9        | No                 | Signal strength statistics again (#275)    |
| v1.3.7       | v1.3.8        | No                 | ecoMAX360i DHW entities are back (#279)    |
| v1.3.6       | v1.3.7        | No (cleanup only)  | 0.1 °C setpoints (#273), DHW (#274)        |
| v1.3.7-beta.1| v1.3.7        | No (cleanup only)  | Adds the ecoMAX360i DHW water heater       |
| v1.3.5       | v1.3.6        | No                 | Login (#267), log (#255), energy (#237)    |
| v1.3.4       | v1.3.5        | No                 | Fixes `via_device` log warning (#264)      |
| v1.3.3       | v1.3.4        | No (cleanup only)  | Delete empty *ecoSTER N* devices (#256)    |
| v1.3.2       | v1.3.3        | Automations only   | `mode` / `transmission` state names (#247) |
| v1.3.1       | v1.3.2        | No                 | New energy sensor after HA restart         |
| v1.2.x       | v1.3.0     | No (cleanup only)  | Delete leftover *Unavailable* entities    |
| v1.1.15      | v1.2.x     | No                 | Auto-discovery of new entities            |
| v1.1.x       | v1.1.15    | No                 | Direct upgrade                            |
| v0.3.3       | v1.x       | Recommended        | Re-add integration for full features      |

---

## Upgrading from v1.5.0

No reinstall or config migration is required. Restart Home Assistant after the update.

- **ecoMAX360i with an H3.0.0 heat pump unit** gets the **Electrical power** sensor
  ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286)).
  If you read this value with your own REST sensor in `configuration.yaml`, compare
  the two before you remove yours.
- **ecoMAX810P-L, ecoMAX860P3-O and ecoMAX920P1-O** get number entities that were
  missing, such as **30% Feeder operation**
  ([#308](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/308)).
  They are disabled by default; enable them on the device page.
- **ecoSOL controllers** no longer get schedule calendars
  ([#307](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/307)).
  Delete the leftover *Unavailable* calendar entities.

## Upgrading from v1.4.1

No reinstall or config migration is required. Restart Home Assistant after the update.

- **ecoMAX860D1-H** gets two new sensors, **Primary air valve** and
  **Secondary air valve**
  ([#290](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/290)).
  Other controllers are unchanged.
- **Custom Entities**: entities you added earlier now always stay ticked in the
  list, even when their parameter has no value at that moment
  ([#301](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/301)).
  Untick them to remove them. Entities already removed by the old bug must be
  added again.
- **Data age** and **Last successful update** use the time Home Assistant
  received the data
  ([#303](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/303)),
  so they can show slightly smaller values than before.

## Upgrading from v1.4.0

No reinstall or config migration is required. Restart Home Assistant after the update.

- **ecoSOL controllers** no longer log `does not generate unique IDs` errors
  ([#291](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/291)).
  Entity IDs and history do not change.
- **Home Assistant 2026.12** no longer logs device info deprecation warnings
  for this integration
  ([#292](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/292)).
- **ecoMAX360i with an H3.0.0 heat pump unit**: **Fan speed** shows the real rpm
  instead of a temperature
  ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286)).
  The entity stays the same; its history before the update holds the wrong values.

## Upgrading from v1.3.10 — Home Assistant 2026.8 or newer

v1.4.0 needs Home Assistant **2026.8.0** or newer
([#296](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/296)).

- On Home Assistant 2026.8 or newer, no reinstall or config migration is
  required. Restart Home Assistant after the update.
- On older Home Assistant, HACS and the Marketplace do not offer the update.
  v1.3.10 keeps working. Update Home Assistant first, then the integration.

ecoMAX360i heat pump sensors
([#294](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/294)):

- **H2.0.0 units** show the right **Electrical power**, **Thermal power**,
  **COP**, **SCOP** and **Flow rate**, and get four kWh counters for the
  Energy Dashboard. **Periodic energy consumption** is no longer created there,
  because that slot holds the COP.
- **H4.0.0 units** keep the same sensors.
- **Controllers that report none of these values** no longer get these
  sensors. They always showed unknown. Delete the leftover entities under
  **Settings → Devices & services → Entities**.

## Upgrading from v1.3.9

No reinstall or config migration is required. Restart Home Assistant after the update.

- **Older ecoMAX controllers** without the remote menu, such as ecoMAXX800R3,
  get writable boiler, hot water and mixer temperature setpoints
  ([#285](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/285)).
  Controllers that already have the menu keep their current entities and write path.
- **Setpoint names**
  ([#287](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/287)):
  the boiler, hot water and mixer setpoint numbers get a name. Entity IDs and
  history stay the same.
- **Mixer setpoints** that already exist keep their enabled or disabled state. A mixer setpoint created for the first time is enabled.
- Diagnostics downloads hide the module UID and IP addresses. Nothing to configure.

---

## Upgrading from v1.3.8 — signal strength statistics

No reinstall or config migration is required. Since v1.3.0 the **Signal
strength** sensor had no state class, because the module reports the Wi-Fi
signal as text
([#275](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/275)).
v1.3.9 reads it as a number again, so its long-term statistics continue.

If **Settings → Repairs** shows *The entity no longer has a state class* for
this sensor, do not delete the statistics. Restart Home Assistant after the
update; the repair should go away. If it stays, select *Ignore*.

---

## Upgrading from v1.3.7 — ecoMAX360i DHW entities

Only ecoMAX360i is affected. No reinstall or config migration is required.
v1.3.7 added a **DHW** water heater and a **DHW boost** button
([#274](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/274))
and stopped creating the editParams entities for parameters 103, 115 and 119,
which control the same settings. Automations and dashboards that used them broke
([#279](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/279)).

v1.3.8 creates them again next to the water heater:

- Entities that are still in Home Assistant come back enabled, with the same
  entity IDs and history.
- If you deleted them, check under **Settings → Devices & Services → Entities**
  that they are enabled.
- On new installs they are disabled by default.

To use the new entities instead:

| Old entity                 | New entity and action                      |
| -------------------------- | ------------------------------------------ |
| `HDWTSetPoint (103)`       | **DHW**: `water_heater.set_temperature`    |
| `HDWusermode (119)`        | **DHW**: `water_heater.set_operation_mode` |
| `HDWStartOneLoading (115)` | **DHW boost**: `button.press`              |

The DHW modes are `off`, `on` and `schedule`. The target temperature is the
`temperature` attribute of the water heater, in whole degrees.

---

## Upgrading from v1.3.6 — ecoMAX360i 0.1 °C setpoints

v1.3.7 is the stable release of this change. Only ecoMAX360i is affected.
No reinstall or config migration is required.
Comfort and Eco setpoints of the heating circuits now accept 0.1 °C steps
([#273](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/273));
their entity IDs do not change.

Three kinds of parameters move to another entity type, so a new entity appears
and the old one stays behind as *Unavailable*:

| Parameter                                    | Before                   | Now                       |
| -------------------------------------------- | ------------------------ | ------------------------- |
| *CircuitNDownHist* (circuit hysteresis)      | select, whole numbers    | number, 0-5 in 0.1 steps  |
| *SmartGridIncreaseForRoomHeatingCircuit1*    | select, whole numbers    | number, 0-10 in 0.1 steps |
| *SmartGridDecreaseForRoomCoolingCircuit2*    | select, whole numbers    | number, 0-10 in 0.1 steps |
| *Korekta_temperatury* (temperature correct.) | switch plus number 0-10  | number, -5 to 5 °C        |

### Cleanup steps (recommended)

1. Update the integration from **Settings → Marketplace** (Home Assistant 2026.11
   or newer) or from HACS, then **restart Home Assistant**.
2. Open **Settings → Devices & Services → Entities** and search for `DownHist`,
   `SmartGrid` and `Korekta`.
3. Select the *Unavailable* select and switch entities and delete them.
4. Point automations and dashboards that used them to the new `number.*` entities.

On an ecoMAX360i, v1.3.7 also adds a **DHW** water heater and a **DHW boost**
button ([#274](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/274)).
Do not delete the editParams entities for parameters 103, 115 and 119 if
automations use them; see
[Upgrading from v1.3.7](#upgrading-from-v137--ecomax360i-dhw-entities).
Other controllers do not get the new entities.

---

## Upgrading from v1.3.3 to v1.3.4 — empty ecoSTER slots

No reinstall or config migration is required, and entity IDs of connected ecoSTER
panels do not change. Earlier versions also created entities for empty ecoSTER
slots ([#256](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/256)):
a mode sensor plus contacts and day schedule binary sensors on an extra
*ecoSTER N* device. These entities are no longer created and stay behind as
*Unavailable*.

The new ecoSTER day and night setpoints
([#236](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/236))
appear on each connected *ecoSTER N* device automatically; no action is needed.

### Cleanup steps (recommended)

1. Update the integration (HACS) and **restart Home Assistant**.
2. Open **Settings → Devices & Services → ecoNET300 → Devices** and open the empty
   *ecoSTER N* device.
3. Choose **⋮ → Delete**. Its leftover entities are removed with it. Devices of
   connected panels cannot be deleted.
4. With the **Single** device setting there is no *ecoSTER N* device; delete the
   *Unavailable* ecoSTER entities of the empty slot from the **Entities** tab
   instead.

---

## Upgrading from v1.3.2 to v1.3.3 — mode / transmission state names

No config migration is required, and entity IDs do not change. The `mode` and
`transmission` sensors now share the official ecoNET `Mode{}` table with
`statusCO` ([#247](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/247)),
so some state values are different.

| Raw `mode` | Old HA state      | New HA state   |
| ---------- | ----------------- | -------------- |
| 1          | `fire_up`         | `stop`         |
| 2          | `operation`       | `fire_up`      |
| 3          | `work`            | `operation`    |
| 8          | `manual`          | `alarm`        |
| 9          | `problem`         | `manual`       |
| 11         | `chimney`         | `other`        |
| 13         | `no_transmission` | `purge`        |

Values `0`, `4`, `5`, `6`, `7`, `10`, and `12` keep their names. Mode `6` stays
**cleaning** ([#208](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/208)).
The states `work`, `problem`, `chimney`, and `no_transmission` no longer exist.

### What to update

1. Search your automations, scripts, and dashboards for `sensor.*_mode` and
   `sensor.*_transmission`.
2. Replace the old state strings using the table above. For example, a trigger on
   `to: "work"` becomes `to: "operation"`.
3. History recorded before the upgrade keeps the old state names.

---

## Upgrading from v1.2.x to v1.3.0

No configuration migration is required — your setup keeps working. v1.3.0 does change
**how a few entities are provided**, so some old entities are left behind as **Unavailable**
and should be deleted manually.

### What changed

- **Heating schedules are now Calendar entities.** The old text sensors — *Heating schedule*,
  *Mixer N schedule*, *Water heater schedule* (`sensor.*_schedule`) — are replaced by native
  Home Assistant **Calendar** entities.
- **A few duplicate boiler-output sensors were removed** in favor of running-state binary sensors
  (e.g. *Alarm output*, *Blower fan 1/2*, *Outer boiler*).
- **Registration/config values** (*Product code*, *Register type*, *Remote menu*, etc.) moved into the **Diagnostic** category.

### Cleanup steps (recommended)

Home Assistant never auto-deletes entities on upgrade, so the replaced ones remain as *Unavailable*:

1. Update the integration (HACS) and **restart Home Assistant**.
2. Go to **Settings → Devices & Services → ecoNET300 → Entities**.
3. Filter by **Unavailable**.
4. Delete the old `sensor.*_schedule` entities and any leftover *Unavailable* boiler-output sensors.
   They will **not** come back — the new Calendar and binary-sensor entities take their place.

> Deleting is safe: it only removes the orphaned registry entry. Update any automations/dashboards
> that referenced the old schedule sensors to use the new Calendar entities.

---

## Upgrading from v1.1.15 to v1.2.x

### What's New in v1.2.x

**Major Features:**

- **Dynamic Entity System**: 165+ new entities from the boiler's remote menu (`mergedData` API)
- **Parameter Locking**: Device-locked settings displayed with lock icon (`mdi:lock`)
- **Repair Issues System**: Automatic detection of connection failures with one-click fix
- **Reconfiguration Flow**: Update connection settings via integration options
- **Mixer Device Support**: Entities correctly grouped by mixer device (Mixer 1-4)
- **ecoSTER Panel Detection**: Smart filtering for ecoSTER-related entities

**New Entity Types:**

- Dynamic Number entities (temperature setpoints, heating curves, etc.)
- Dynamic Switch entities (binary on/off parameters)
- Dynamic Select entities (multi-option parameters)
- Read-only sensors for locked parameters

### Upgrade Steps

#### Step 1: Backup (Recommended)

Before upgrading, download your current diagnostics:

1. Go to **Settings → Devices & Services**
2. Find your **ecoNET300** integration
3. Click **Download diagnostics**
4. Save the file for reference

#### Step 2: Update the Integration

**Via Marketplace or HACS:**

1. On Home Assistant 2026.11 or newer, open **Settings → Marketplace**.
   On older versions, open **HACS**.
2. Go to **Integrations**
3. Find **ecoNET300**
4. Click **Update** (or reinstall if needed)

**Manual Installation:**

1. Download the latest release from [GitHub Releases](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/releases)
2. Replace the `custom_components/econet300/` folder with the new version
3. Ensure all files are replaced completely

#### Step 3: Restart Home Assistant

1. Go to **Settings → System → Restart**
2. Click **Restart**
3. Wait for Home Assistant to fully restart

#### Step 4: Verify the Upgrade

1. Go to **Settings → Devices & Services**
2. Find your **ecoNET300** integration
3. Check the device page for new entities
4. Verify existing entities still work correctly

### Entity Changes

| Aspect                | Before (v1.1.15) | After (v1.2.x)                        |
| --------------------- | ---------------- | ------------------------------------- |
| **Entity Count**      | ~50-80 entities  | 165+ entities (dynamic)               |
| **Entity IDs**        | Stable           | Stable (no changes to existing)       |
| **New Entities**      | N/A              | Disabled by default (CONFIG category) |
| **Existing Entities** | Working          | Continue working unchanged            |

### New Entity Categories

v1.2.x introduces entity categories with different default states:

| Category           | Default State | Visibility | Description                                 |
| ------------------ | ------------- | ---------- | ------------------------------------------- |
| **DIAGNOSTIC**     | Enabled       | Visible    | System information and status               |
| **CONFIG**         | Disabled      | Visible    | Configuration parameters (enable as needed) |
| **Uncategorized**  | Enabled       | Visible    | General sensors and controls                |
| **Service**        | Disabled      | Hidden     | Service-level parameters (require password) |
| **Advanced**       | Disabled      | Hidden     | Advanced configuration parameters           |

### Why Are Some Entities Disabled by Default?

Following Home Assistant best practices, configuration entities are **disabled by default** to:

- Keep the user interface clean and manageable
- Prevent accidental changes to boiler settings
- Allow users to enable only the entities they need
- Reduce system load from unused entities

**Affected entity types:**

- **Number entities** (temperature setpoints, heating curves, timers)
- **Switch entities** (on/off configuration parameters)
- **Select entities** (mode selections, multi-option settings)

### Service and Advanced Parameters

**Service Parameters** and **Advanced Parameters** are both **disabled AND hidden** by default:

| Parameter Type | Why Hidden                             | How to Access              |
| -------------- | -------------------------------------- | -------------------------- |
| **Service**    | Require service password on the boiler | Enable via entity registry |
| **Advanced**   | Technical settings for experts only    | Enable via entity registry |

These parameters appear under separate devices:

- **Service Parameters** device
- **Advanced Parameters** device

### How to Enable Disabled Entities

#### Method 1: Via Device Page

1. Go to **Settings → Devices & Services → ecoNET300**
2. Click on your boiler device (or Service/Advanced Parameters device)
3. Scroll down to see all entities
4. Disabled entities appear grayed out with a toggle icon
5. Click the entity → Click **Enable**

#### Method 2: Via Entity Registry

1. Go to **Settings → Devices & Services → Entities**
2. Search for "econet" to filter entities
3. Click on a disabled entity
4. Toggle **Enabled** to ON

#### Method 3: Enable Hidden Entities

For Service and Advanced parameters that are hidden:

1. Go to **Settings → Devices & Services → Entities**
2. Click the filter icon (three lines)
3. Check **Show disabled entities**
4. Find and enable the entities you need

### Parameter Locking

New in v1.2.x: Some parameters may be **locked by the boiler** and cannot be changed remotely.

**How to identify locked parameters:**

- Lock icon (`mdi:lock`) displayed on the entity
- Entity state shows as "unavailable" in Home Assistant
- `lock_reason` attribute explains why it's locked

**Common lock reasons:**

- "Locked by service mode"
- "Locked by hardware configuration"
- "Read-only parameter"

### Repair Issues System

New in v1.2.x: Automatic detection of connection problems.

**How it works:**

1. After 5 consecutive connection failures, a repair issue is created
2. Go to **Settings → System → Repairs**
3. Click on the ecoNET300 repair issue
4. Update connection settings if needed
5. Repair auto-resolves when connection is restored. It is not kept across a
   Home Assistant restart; if the connection still fails, it is created again
   after 5 failed updates

---

## Upgrading from v0.3.3 to v1.x

### Recommended: Fresh Installation

Due to significant architectural changes, we recommend:

1. **Remove** the old integration:
   - Go to **Settings → Devices & Services**
   - Find ecoNET300 → Click **Delete**

2. **Delete** old files:
   - Remove `custom_components/econet300/` folder

3. **Install** the new version:
   - Follow the [Installation Guide](../README.md#installation)

4. **Re-add** the integration:
   - Follow the [Configuration Guide](../README.md#configuration)

### What's Changed Since v0.3.3

- Complete API refactoring with 48+ endpoints
- New entity types (Switches, Selects, Numbers)
- Multi-language support (6 languages)
- Diagnostics support
- ecoSTER thermostat support
- ecoSOL solar collector support
- Boiler ON/OFF control
- Temperature setpoint control

---

## Troubleshooting

### Entities Not Appearing After Upgrade

1. **Clear browser cache**: Hard refresh the Home Assistant UI
2. **Check integration status**: Ensure no errors in Settings → Devices & Services
3. **Review logs**: Check Home Assistant logs for errors
4. **Restart again**: Sometimes a second restart helps

### Entity IDs Changed

Entity IDs should remain stable between versions. If you notice changes:

1. Check if the entity was renamed (old entity may be orphaned)
2. Use **Settings → Devices → ecoNET300 → Entity** to find new IDs
3. Update automations/scripts with new entity IDs

### ecoSOL 301 / ecoSOL 500: critical sensors unavailable

If **temperatures and pump values** became **unavailable** after upgrading from v1.1.16 to v1.2.x
([issue #219](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/219)):

1. **Update** the integration to a release that includes the ecoSOL sensor mapping fix
   (uses register keys `T1`, `P1`, etc., from `regParams`).
2. **Restart** Home Assistant.
3. **Optional**: In **Settings → Devices → ecoNET300 → Entities**, delete orphaned or duplicate
   `sensor` entities that still reference boiler-only keys if the UI shows duplicates after the fix.

### Connection Issues After Upgrade

1. **Verify device IP**: Ensure your ecoNET300 device IP hasn't changed
2. **Check credentials**: Verify local username/password (not econet24.com credentials)
3. **Use Repair Flow**: Go to integration options to update connection settings
4. **Check network**: Ensure Home Assistant can reach the device

### Dynamic Entities Not Loading

If the 165+ dynamic entities don't appear:

1. **Check controller support**: Not all controllers support the RM/mergedData API
2. **Supported controllers**: ecoMAX810P-L, ecoMAX850R2-X, ecoMAX860P2-N, ecoMAX860P3-V
3. **Unsupported controllers**: ecoSOL500, ecoSOL, SControl MK1, ecoMAX360i (limited support)
4. **Legacy-only modules**: Some ecoNET300 module firmware (for example v3.2.3879 on
   ecoMAX860D3-HB and ecoMAXX800R3) has no remote menu. The integration detects
   this and keeps the legacy entities. Since v1.3.10 an `em` ecoMAX in this group
   also gets writable boiler, hot water and mixer temperature setpoints from
   `editParams`. The log line `RM endpoint not available, skipping merged data`
   is expected.
5. **Review logs**: Search for "mergedData" or "RM endpoint" in Home Assistant logs

### Getting Help

If you encounter issues:

1. **Download diagnostics**: Settings → Devices → ecoNET300 → Download diagnostics
2. **Search issues**: Check [GitHub Issues](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues)
3. **Create new issue**: Include diagnostics file and describe the problem

---

## Migration Checklist

Use this checklist when upgrading:

- [ ] Downloaded diagnostics backup
- [ ] Updated integration files
- [ ] Restarted Home Assistant
- [ ] Verified existing entities work
- [ ] Checked for new entities
- [ ] Enabled desired CONFIG entities
- [ ] Updated automations if needed
- [ ] Tested boiler controls

---

## FAQ

### Q: Will I lose my automations?

**A:** No. Entity IDs remain stable, so existing automations continue to work.

### Q: Do I need to reconfigure the integration?

**A:** No. Your existing configuration (host, username, password) is preserved.

### Q: Why are some new entities disabled?

**A:** CONFIG category entities are disabled by default to keep the UI clean. Enable them as needed.

### Q: Can I downgrade back to v1.1.15?

**A:** Yes. Replace the files with the old version and restart. Your config entry is compatible.

### Q: What if my controller isn't supported?

**A:** Basic functionality works on all controllers. Dynamic entities require specific controller support.

---

<!-- Last updated: 2026-04-04 (ecoSOL #219) -->
