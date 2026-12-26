<!-- pyml disable md013 -->
# Changelog

## [Unreleased]

## [v1.5.1] - 2026-12-26

Electrical power for ecoMAX360i H3.0.0 heat pump units, number entities that were missing on
pellet boilers, and fixes for ecoSOL calendars and the diagnostics download. Thanks to
[@BackuGL](https://github.com/BackuGL), [@plaaski](https://github.com/plaaski),
[@kleszczeDerma](https://github.com/kleszczeDerma) and
[@The-Darjeeling](https://github.com/The-Darjeeling) for the reports.

### Added

- **Electrical power on ecoMAX360i with an H3.0.0 heat pump unit ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286))**: these units report the electrical power only in the `tilesParams` part of `regParams`, which the integration did not read. H2.0.0 and H4.0.0 units are unchanged. Thanks to [@BackuGL](https://github.com/BackuGL) for finding the value and sending the data.

### Fixed

- **Missing number entities on pellet boilers ([#308](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/308))**: a parameter was skipped as "already created" when its internal ID matched a mixer setpoint ID (1287-1292), although no such entity existed. This adds **30% Feeder operation** on ecoMAX810P-L, **Boiler minimum power hysteresis H1** on ecoMAX860P3-O and two boiler parameters on ecoMAX920P1-O. The new entities are disabled by default, like other configuration numbers; enable them on the device page.
- **`KeyError` from schedule calendars on ecoSOL controllers ([#307](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/307))**: ecoSOL stores its schedules in a different format (24 hourly values), but calendars were created for them and failed. ecoSOL controllers no longer get schedule calendars, and the `econet300.get_schedule` action skips them. Calendars left from an earlier version can be deleted.
- **Diagnostics download failing when the integration did not load ([#304](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/304))**: the download ended with "Unknown error" exactly when it was needed most. It now asks the module directly and includes every response it gives, or the error type if the module cannot be reached. **Configure > Generate diagnostics report** shows a message instead of an error in the same situation.

## [v1.5.0] - 2026-12-26

Air valve sensors for ecoMAX860D1-H wood boilers, a fix for disappearing custom entities and
a more accurate **Data age**. Thanks to [@dangu](https://github.com/dangu),
[@alpargarib](https://github.com/alpargarib) and [@manana79](https://github.com/manana79).

### Added

- **ecoMAX860D1-H air valves**: **Primary air valve (PAV)** and **Secondary air valve (SAV)** opening in percent (`regParamsData` 132 and 133). Only created on ecoMAX860D1-H, because these IDs hold other values on other controllers ([#290](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/290)). Thanks to [@dangu](https://github.com/dangu).

### Changed

- **Diagnostics include the full `regParams` response** under `extended_endpoints.raw_probes.reg_params_full`. The integration reads only `curr`; the extra `tilesParams`, `schemaParams` and `currUnits` show values that some heat pumps report nowhere else, such as the electrical power of ecoMAX360i H3.0.0 units ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286)).

### Fixed

- **Data age counted from the start of the poll**: **Data age** and **Last successful update** now use the time Home Assistant received `regParams`, so a slow module no longer makes fresh data look older. If a later request in the same poll fails, the previous data keeps its own time ([#303](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/303)). Thanks to [@manana79](https://github.com/manana79).
- **Custom entities disappearing after adding another one**: saving **Custom Entities** replaces the entities of the chosen endpoint with the ticked ones, but a parameter without a value at that moment was not in the list. Adding an entity while the controller did not report an earlier one removed the earlier one without a warning. Configured entities now always stay in the list and ticked; untick them to remove them ([#301](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/301)). Thanks to [@alpargarib](https://github.com/alpargarib).

## [v1.4.1] - 2026-12-11

Bug fixes for ecoSOL controllers, ecoMAX360i H3.0.0 heat pump units and Home Assistant
2026.12. Thanks to [@WIIW](https://github.com/WIIW) and [@BackuGL](https://github.com/BackuGL)
for the reports.

### Fixed

- **`does not generate unique IDs` errors on ecoSOL controllers ([#291](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/291))**: the *Econet24.com server*, *LAN*, *Wi-Fi*, *Fuel consumption calculator* and *ecoNET server HTTPS* binary sensors were created twice on ecoSOL controllers, so Home Assistant logged `ID <uid>-wifi already exists - ignoring` and similar errors at every start. They are now created once. Entity IDs and history do not change. Thanks to [@WIIW](https://github.com/WIIW) for the report.
- **Device info deprecation warnings on Home Assistant 2026.12 ([#292](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/292))**: since 2026.11 a device info is a dataclass, and 2026.12 warns when it is used like a dict (`Detected code that sets DeviceInfo['model_id'] ... which is deprecated as device infos are dataclasses`). Home Assistant 2027.12 stops accepting it. The integration now builds the device info in one step and registers the controller device from a plain dict, which works on every supported Home Assistant version. Devices and entities do not change. Thanks to [@WIIW](https://github.com/WIIW) for the report.
- **ecoMAX360i fan speed showing a temperature on H3.0.0 units ([#286](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/286))**: on these heat pump units `informationParams` 22 is a temperature and the fan speed is 35, so **Fan speed** showed about 10 instead of about 850 rpm. The slot is now picked by its unit, as for electrical power since v1.4.0. H2.0.0 and H4.0.0 units are unchanged. Thanks to [@BackuGL](https://github.com/BackuGL) for the report.

### Changed

- **Controller binary sensors** are chosen per controller by one helper, like the controller sensors: ecoSOL controllers use the ecoSOL key set, all other controllers the default set. A binary sensor whose value is `null` is no longer created on any controller; before, this was only checked on ecoSOL.

## [v1.4.0] - 2026-12-11

Home Assistant **2026.8.0** or newer is now required. Thanks to
[@casimp](https://github.com/casimp) for the ecoMAX360i H2.0.0 heat pump fix
([#294](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/294)).

### Breaking changes

- **Home Assistant 2026.8.0 or newer is required** (was 2025.6.0). HACS and the Marketplace do not offer this release on older Home Assistant; v1.3.10 keeps working there. CI now tests Home Assistant 2026.8.3 as the oldest version, and development targets Python 3.14, which Home Assistant 2026.3 and newer require. See [MIGRATION.md](docs/MIGRATION.md).

### Added

- **ecoMAX360i energy counters (H2.0.0 heat pump units)**: electricity used and heat delivered, each split into hot water and heating (`informationParams` 191, 192, 194 and 195). They are kWh totals with the `total_increasing` state class, so they work in the **Energy Dashboard**.

### Fixed

- **ecoMAX360i electrical power showing the flow rate**: the `informationParams` numbering depends on the heat pump unit behind the controller. On an H2.0.0 unit, 211 is the flow rate in L/min and the electrical power is 201, so **Electrical power** showed the flow rate, **Periodic energy consumption** showed the COP, and **Thermal power**, **COP**, **SCOP** and **Flow rate** stayed unknown. Each value is now read from the slot whose unit matches. H4.0.0 units keep the same slots as before. On H2.0.0 units **Periodic energy consumption** is no longer created, because slot 204 holds the COP there.

### Changed

- **ecoMAX360i heat pump sensors without data are no longer created**: when `informationParams` has no matching slot, **Electrical power**, **Thermal power**, **COP**, **SCOP**, **Flow rate** and **Periodic energy consumption** are not created. Before, they were created but always showed unknown. If your controller reports none of these values, remove the old entities from **Settings → Devices & services → Entities**.

## [v1.3.10] - 2026-12-01

Feature release. Thanks to [@m-przybylski](https://github.com/m-przybylski)
for the legacy ecoMAX temperature setpoints
([#285](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/285)).

### Added

- **ecoMAXX800R3 temperature setpoints**: legacy `em`-protocol ecoMAX controllers without RM/`mergedData` support now get writable boiler, hot-water and mixer setpoint numbers from `/econet/editParams`. The values are written through `/econet/newParam?newParamName=...`; the unsupported static `rmCurrNewParam` path is not used. Only temperature setpoints are exposed, not service parameters. Mixer setpoints keep their existing **Mixer N** device and use the same named write path when the controller does not support `rmCurrNewParam`. Controllers with RM keep using `rmCurrNewParam` and do not poll `editParams` unless an ecoSTER panel is connected. If the startup RM probe is inconclusive, it is retried and the integration reloads once the result is definitive, so an RM controller is not left with legacy entities.

### Fixed

- **Setpoint numbers without a name** ([#287](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/287)): the boiler and hot water setpoints showed up as just "Temperature", and a mixer setpoint showed only its device name ("Mixer device1"). They are now called **Boiler temperature setpoint**, **Hot water temperature setpoint** and **Mixer N target temperature**, in all seven languages. Entity IDs do not change.
- **Mixer setpoints disabled by default**: mixer temperature setpoints are user controls, but were registered disabled because they use the Configuration category. They are now enabled by default for new entities. Existing entities keep their registry state and can be enabled manually once.
- **Module UID and IP addresses in diagnostics**: diagnostics only hid values under known keys such as `uid` or `eth0`. Heat pump controllers (ecoMAX360i, ecoTRONIC) also show the module UID or serial number, the IP address and the gateway in the `informationParams` of `editParams`, under plain menu numbers, and ecoMAX controllers list the network addresses in `regParamsData`. Diagnostics now also hide every IPv4 address, every UID-like value and any value that already appears under a sensitive key.

## [v1.3.9] - 2026-11-17

Bug fix release. Thanks to [@philgyford](https://github.com/philgyford) for
reporting it.

### Fixed

- **Signal strength without long-term statistics ([#275](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/275))**: the ecoNET300 module reports the Wi-Fi signal as text, for example `"-79"`. Since 1.3.0 the sensor dropped its state class for text values, so Home Assistant stopped the long-term statistics and showed the repair *The entity no longer has a state class*. The value is now read as a number in whole dBm and the statistics continue. Do not delete the old statistics.

### Docs

- **Warning about ecoNET300 firmware 3.23 ([#269](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/269))**: the README asks users not to update the ecoNET300 module to firmware 3.23. It removes most of the local API, so the integration cannot work with it.

## [v1.3.8] - 2026-11-15

Bug fix release for the ecoMAX360i water heater added in 1.3.7. Thanks to
[@rizsher](https://github.com/rizsher) for reporting it.

### Fixed

- **ecoMAX360i DHW setpoint entity gone after 1.3.7 ([#279](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/279))**: when 1.3.7 added the **DHW** water heater, it stopped creating the generic `HDWTSetPoint (103)`, `HDWusermode (119)` and `HDWStartOneLoading (115)` entities, so automations and dashboards that used them broke. They are created again next to the water heater, with the same entity IDs and history. On new installs they are disabled by default, because the water heater and the **DHW boost** button control the same parameters. Other controllers are unchanged.

## [v1.3.7] - 2026-11-14

Stable release. It includes the `1.3.7-beta.1` setpoint fix and the ecoMAX360i
water heater. Thanks to [@rizsher](https://github.com/rizsher) for testing the
0.1 °C setpoints and to [@mattsavin](https://github.com/mattsavin) for the
water heater.

### Added

- **Native water heater entity and DHW boost button for ecoMAX360i heat pumps ([#274](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/274))**: the controller's DHW temperature, target setpoint and work mode (*Off / On / Schedule*) are combined into a proper `water_heater` entity, and a *DHW boost* button triggers the controller's one-shot DHW loading (`HDWStartOneLoading`). Both are created only on ecoMAX360i controllers with the `gm3_pomp` protocol and writable DHW metadata; writes are validated against the controller's own limits and rejected when data is stale or parameters are locked. A new target or mode stays on the entity until the controller confirms it, instead of jumping back to the previous value. The generic editParams entities for parameters 103, 115 and 119 are not created alongside it. Other controllers are unchanged. Names in English, Polish and German.

### Fixed

- **ecoMAX360i setpoints rounded to whole degrees ([#273](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/273))**: Comfort and Eco setpoints of the heating circuits accept 0.1 °C in the ecoNET app, but Home Assistant only allowed 1 °C steps and sent 21.5 °C as 22 °C. The step comes from the `editableParams` menu entries of `editParams`. Those entries are keyed by menu item, and the parameter id is their first element, but the integration looked them up by parameter id, so it missed the step and guessed 1 °C from whole-number values like `21.0`. It now finds them by parameter id and uses their min, max and step like the ecoNET app does. Values are rounded to the step before they are sent, so 21.5 is not sent as `21.500000000000004`.
- **ecoMAX360i entities with limits of another parameter ([#273](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/273))**: the same lookup gave some parameters the min, max and step of an unrelated parameter, for example *BuforSetTempDownHist* 0-100 in 0.1 steps. These limits are gone.
- **ecoMAX360i entity types ([#273](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/273))**: the circuit hysteresis (*CircuitNDownHist*) and the SmartGrid room heating and cooling adjustments are now numbers with 0.1 steps instead of selects with whole numbers. *Korekta_temperatury* (temperature correction) is a number from -5 to 5 °C instead of a switch. The old select and switch entities stay behind as *Unavailable*; see [MIGRATION.md](docs/MIGRATION.md).

### Changed

- **Home Assistant 2026.11 Marketplace**: HACS now ships with Home Assistant as **Settings → Marketplace**. This repository, `hacs.json` and updates stay the same. Home Assistant 2026.10 and older still use HACS. The manifest lists the categories Heating, Heat pumps and Water heaters so the Marketplace can file the integration. Empty unused `homekit`, `ssdp` and `zeroconf` keys are removed. You still add the integration yourself.

### Tests

- **editParams limits**: `editableParams` entries are matched by parameter id; Comfort, Eco and hysteresis parameters of the ecoMAX360i fixtures get a 0.1 step; writes of 21.5, 21.0 and 21.56 send `21.5`, `21` and `21.6`.

## [v1.3.6] - 2026-10-11

Stable release consolidating the `1.3.6-beta.1` … `1.3.6-beta.3` pre-releases.
Thanks to [@fsaidl](https://github.com/fsaidl) for testing the pre-releases on an
ecoMAX860D3-HB with two ecoSTER panels.

### Added

- **Electric and induction boilers in the Energy Dashboard ([#237](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/237))**: `totalEnergy` (*Energy consumption (total)*) and `periodicEnergy` (*Energy consumption (period)*) from `regParams` were plain numbers without a unit. They are now energy sensors in kWh with `total_increasing`, so they can be added to the Energy Dashboard. Names in English, Polish, German, Czech, French and Ukrainian.

### Fixed

- **Login ready for aiohttp 4.0 ([#267](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/267))**: requests to the ecoNET300 module send an `Authorization` header built by the integration instead of aiohttp's `BasicAuth`, which is deprecated and removed in aiohttp 4.0. Without this change the integration could not log in once Home Assistant ships aiohttp 4.0. The header is the same as before, so nothing changes for the module or your settings.
- **Log flooded while the device is offline ([#255](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/255))**: every failed update (every 15 s by default) logged an `ERROR` such as `API error: sysParams endpoint returned no usable data`, plus up to five `Timeout error, retry` warnings and `Failed to fetch data ... after 5 attempts`. Now the log shows one `info` line when the module stops answering (`Device <host> is unavailable: <reason>`) and one when it answers again (`Device <host> is available again after <N> failed updates`), as the Home Assistant *log-when-unavailable* rule asks. The failed updates in between, and the request retries, are logged at `debug` level. The *Connection to ecoNET300 device failed* repair after 5 failed updates is unchanged.
- **Single `regParams` answer without data counted as a failure ([#255](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/255))**: the module sometimes answers `regParams` without `curr`. The integration now asks once more after 1 second, so such an answer no longer marks the device offline.
- **`was never awaited` while the module is offline**: cancelling an update left the RM menu requests unawaited, so the log showed `RuntimeWarning: coroutine 'Econet300Api.fetch_rm_current_data_params' was never awaited` on every poll. Those requests are now started inside `asyncio.gather`, so a cancelled update does not leave them behind. Found by [@fsaidl](https://github.com/fsaidl) while testing the pre-release.
- **Weather temperature showed 999 ([#237](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/237))**: the controller reports `TempWthr = 999` when the outdoor sensor is not connected. The sensor now shows *unknown* instead of 999 °C, so graphs and statistics are not spoiled.
- **`Service authentication successful` logged on every update**: with a service password the message was written at `info` level every poll. It is now at `debug` level.

### Changed

- **Unused code removed from `api.py`**: `fetch_rm_current_data_params_edits()`, `fetch_merged_rm_data_with_names()` and `fetch_merged_rm_data_with_names_and_descs()` were never called, `fetch_merged_rm_data()` does the whole merge. Also removed: a quote replacement in `get_with_fix_quotes()` that replaced a character with itself, and `API_RM_CURRENT_DATA_PARAMS_EDITS_URI`, which had the same value as `API_EDITABLE_PARAMS_LIMITS_URI`.

### Docs

- **pymarkdown reads the project settings ([#268](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/268))**: `[tool.pymarkdown]` in `pyproject.toml` uses pymarkdown's `plugins.<rule>.<setting>` keys, so line length 120 and the disabled rules now apply. `README.md` and `CHANGELOG.md` turn the line length rule off for their one-line bullets; long lines in `docs/MIGRATION.md` are wrapped.
- `docs/CONFIGURATION.md`: what happens and what is logged when the device is offline.
- `docs/ENTITIES.md`: new section *Electric and Induction Boilers*.
- `docs/FUEL_CONSUMPTION.md` ([#203](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/discussions/203)): how to chart the fuel burned per day, week or month with a Statistics graph card; the fuel total sensor uses the `TOTAL` state class (the page said `TOTAL_INCREASING`).

### Tests

- **Authorization header**: matches the header `BasicAuth` built, for ASCII and latin-1 credentials, and is sent by every request method, including the service password request (`rmAccess`).

## [v1.3.5] - 2026-10-10

Stable release consolidating the `1.3.5-beta.1` … `1.3.5-beta.3` pre-releases.
Thanks to [@fsaidl](https://github.com/fsaidl) for testing the pre-releases.

### Fixed

- **`via_device` deprecation warning on Home Assistant 2026.8 or newer ([#264](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/264))**: mixer, ecoSTER, lambda, hot water, buffer, solar, service parameter and advanced parameter devices now link to the *PLUM ecoNET300* controller device by its registry id (`via_device_id`), because Home Assistant 2027.8 stops accepting `via_device`. The controller device is registered before the platforms add their entities, so the link always points to an existing device. Older Home Assistant versions keep using `via_device`. Device and entity IDs do not change.
- **Second *PLUM ecoNET300* device with unavailable `_2` entities**: an ecoNET300 module that is still starting can answer `sysParams` with `"uid": null`. The integration then started without a device uid, so the controller entities were registered again (unique IDs `None-...`, entity IDs with `_2`) on a second *PLUM ecoNET300* device without an area. The integration now waits until the module reports its uid, and on setup it removes devices left by a uid of `None`, together with their entities. Your real devices and entities are not touched.
- **Repair *Connection to ecoNET300 device failed* stayed after a restart**: the issue was stored across Home Assistant restarts, but only a recovery after failures deletes it, and a restart resets the failure counter. So once the connection worked again after a restart, the issue never went away. It is no longer stored: after a restart it is created again only if 5 updates in a row fail.
- **HACS logged `Could not save ZIP file` on every download**: `hacs.json` had a `filename` entry, which HACS uses for cards and themes. For this integration HACS tried to save the downloaded archive under that path, failed, and fell back to downloading the files one by one. The entry is removed, so HACS now installs the archive without the error.
- **Alarm active binary sensor was named *Problem***: its English, Polish and German names were in the select section of the translation files, so Home Assistant fell back to the device class name. It is now named *Alarm active* (*Alarm aktywny*, *Alarm aktiv*). Existing entity IDs do not change.

### Changed

- **Mixer device identifier** is built by one helper, `mixer_device_identifier()`, for the mixer device, the component device lookup and the ghost device cleanup ([#259](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/259)). The identifier is unchanged.
- **Service and advanced parameter devices** use the shared device info helper, so they now show the configuration URL and software version like the other ecoNET300 devices.
- **Ghost device cleanup** uses `async_get_device_by_identifier()` on Home Assistant 2026.8 or newer; later versions deprecate `async_get_device()`.

### Tests

- **CI runs on `master`** for every push and pull request, against the oldest supported Home Assistant (2025.6.3 on Python 3.13) and the latest one (Python 3.14).
- **Translation check**: CI fails when `en.json`, `pl.json` or `de.json` misses an entity key, or when any language has a key that `strings.json` does not have. Missing keys in `cz.json`, `fr.json` and `uk.json` are only reported.
- **Ruff 0.16.10** is pinned for pre-commit, `requirements_test.txt` and CI.
- **Device links** are tested with and without `via_device_id` support, including the service and advanced parameter devices. Tests also check that the controller device is registered before the platforms and that the ghost device cleanup works with both registry lookups.
- **Device uid**: `api.init()` rejects a missing, `None` or empty uid, and the ghost device cleanup removes devices of the `None` uid.

## [v1.3.4] - 2026-10-05

Stable release consolidating the `1.3.4-alpha.1` … `1.3.4-alpha.3` pre-releases.
Thanks to [@fsaidl](https://github.com/fsaidl) for testing every pre-release on an
ecoMAX860D3-HB with two ecoSTER panels.

### Added

- **ecoSTER setpoint numbers ([#236](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/236))**: each connected ecoSTER panel gets editable day and night setpoints (`STER_TEMP_DAY_N`, `STER_TEMP_NIGHT_N`) on its own device. Party, holiday and antifreeze setpoints are also created but disabled by default. Values come from `editParams` and writes go through `newParam`. A written value is kept, and `editParams` is read again 30 s after the write, when the controller has applied it. Controllers with an ecoSTER now poll `editParams` (default every 300 s) with a single short request; the generic `editParams` entities stay ecoMAX360i-only. If the module does not answer, `editParams` is retried after 1, 3, 9 and 27 minutes and then not requested until the integration is reloaded. Setpoints from a later successful retry are added without a restart.

### Fixed

- **Empty ecoSTER slots created extra *ecoSTER N* devices ([#256](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/256))**: the controller reports every supported slot in `regParams`, so an empty slot (no room temperature, mode `255`) got a mode sensor plus contacts and day schedule binary sensors on its own device. ecoSTER entities are now created only for slots with a room temperature. The leftover device can be deleted from its device page (**⋮ → Delete**); devices of connected panels cannot be deleted. No reinstall is needed, see the [Migration guide](docs/MIGRATION.md#upgrading-from-v133-to-v134--empty-ecoster-slots). Reported by [@fsaidl](https://github.com/fsaidl).

### Changed

- **ecoSTER detection** is shared through `ecoster_exists()` / `is_ecoster_connected()` instead of separate `moduleEcoSTERSoftVer` checks in the sensor and binary sensor platforms.
- **ecoSTER sensor creation** loops over key prefixes instead of repeating one block per key ([#258](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/258)).
- **ecoSTER device identifier** is built by one helper, `ecoster_device_identifier()`, for the device, the device removal check and the ghost device cleanup. The identifier is unchanged.

### Translations

- **EN, PL, DE, CZ, FR, UK** names for the five ecoSTER setpoints.

### Docs

- `docs/ENTITIES.md`: ecoSTER setpoint numbers; `ecosterSetTemp1-8` are listed as read-only sensors (active setpoint), not number entities.
- `docs/MIGRATION.md`: cleanup steps for empty ecoSTER slots.

### Tests

- ecoSTER slot detection is checked on all 17 controller fixtures.
- **ecoMAX860D3-HB fixtures** regenerated from the `v1.3.4-alpha.3` diagnostics (two ecoSTER panels).

### Known issue

- On Home Assistant 2026.8 or newer, the log warns that the integration uses the deprecated `via_device` parameter. The warning is harmless and will be fixed in the next version, well before Home Assistant 2027.8 stops accepting it.

## [v1.3.3] - 2026-09-26

Stable release of `1.3.3-beta.1`.

### Added

- **German translation (`de`)** ([#250](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/250), thanks [@UlrichBoehm](https://github.com/UlrichBoehm)): full coverage of entities, services, config/options flows, repairs and system health. `scripts/check_translations.py` now also checks `de.json`.

### ⚠️ Breaking: `mode` / `transmission` state names

The `mode` and `transmission` sensors now use the official ecoNET `Mode{}` table, so several state values change. Automations, scripts, and dashboards that compare these states must be updated. See the [Migration guide](docs/MIGRATION.md#upgrading-from-v132-to-v133--mode--transmission-state-names).

| Raw value | Old state         | New state   |
| --------- | ----------------- | ----------- |
| 1         | `fire_up`         | `stop`      |
| 2         | `operation`       | `fire_up`   |
| 3         | `work`            | `operation` |
| 8         | `manual`          | `alarm`     |
| 9         | `problem`         | `manual`    |
| 11        | `chimney`         | `other`     |
| 13        | `no_transmission` | `purge`     |

### Fixed

- **Boiler `mode` / `transmission` states match the ecoNET Mode table ([#247](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/247), [#244](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/244), [#249](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/249))**: `mode: 1` is **Stop**, not Fire up. `mode` and `transmission` now reuse `SENSOR_STATUS_CO_MAPPING` (official cloud `Mode{}`), the same table as `statusCO`. Mode `6` stays **Cleaning** ([#208](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/208)). Values 14–26 (e.g. *Check flame*, *Calibration*, *Afterburning*) are now recognized instead of showing *Unknown*.

### Tests

- **ecoMAX850P-R fixtures** from the [#247](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/247) diagnostic dump (separate from ecoMAX850R2-X).

## [v1.3.2] - 2026-08-31

### Added

- **ecoMAX360i periodic energy consumption** ([#246](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/246)): expose `informationParams` 204 as an `ENERGY` sensor in Wh with `state_class` `total_increasing` (resettable via `EreaseEnergy`). Also maps unit indexes 11 (Wh) and 30 (L/min) for the custom-entity flow.

### Translations

- **CZ, FR, UK** names for `periodic_energy_consumption` (EN, PL, and `strings.json` already present).

## [v1.3.1] - 2026-08-25

### Fixed

- **`mode` sensor reports "Stopped" instead of "Cleaning" for mode 6 ([#208](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/208))**: `OPERATION_MODE_NAMES[6]` was incorrectly mapped to `"stop"` instead of `"cleaning"`. Devices entering the cleaning phase (e.g. S.Control EM892, ecoMAX860) now correctly display "Cleaning" / "Czyszczenie" / "Nettoyage" / "Čištění" / "Очищення".

### Translations

- **All 6 languages** (EN, PL, FR, CZ, UK, strings.json) updated with the `cleaning` state for `mode` and `transmission` sensors.

## [v1.3.0] - 2026-07-01

Stable release consolidating the `1.3.0-beta.1` … `1.3.0-beta.7` pre-releases.

### Added

- **Heating schedules as Calendar entities**: boiler, mixer, and hot-water schedules are now exposed as native Home Assistant **Calendar** entities (replacing the old text-based `*_schedule` sensors).
- **Configurable polling intervals** ([#234](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/pull/234)): a **Polling settings** options-flow step to tune `regParams`, `sysParams`, and `editParams` intervals independently (set `editParams` to `0` to disable it).
- **Configurable device grouping**: a **Device settings** options-flow step to choose **split** (separate devices per component) or **single** (one merged `PLUM ecoNET300` device). Entity IDs are unchanged in both modes.
- **Coordinator health diagnostics**: always-present diagnostic entities — `Data age`, `Consecutive failures`, `Last successful update`, and a `Live polling` connectivity binary sensor — so integration health stays observable even when the device is offline or stale.
- **`editParams` catalog**: editable parameters from the `editParams` endpoint exposed as number/select/switch entities (and read-only sensors where appropriate).
- **Phoenix / extended heat-pump sensors**: evaporator/compressor temperatures, compressor frequency, fan speed, cooling/heating/electrical power, buffer/circuit calculated temperatures, extended `HPStatus*` states, and more.
- **Operational (running-now) binary sensors**: `alarmOutputWorks`, `blowFan1Active`, `blowFan2Active`, `fan2ExhaustWorks`, `feeder2AdditionalWorks`, `feederOuterWorks`, `outerBoilerWorks` (device class `RUNNING`).

### Changed

- **Default device grouping is split** (restores the pre-1.3.0 layout); the single merged device is now opt-in.
- **Registration/config values grouped as Diagnostics**: `prodLogo`, `regAllowed`, `regImgID`, `regProd`, `regRefresh`, `regType`, `remoteMenu` moved to the **Diagnostic** category with proper names and icons.
- **Duplicate boiler-output sensors removed**: the ecoNET protocol exposes a base boolean meaning *connected/present* (e.g. `alarmOutput`, `blowFan1`) alongside a `*Works`/`*Active` counterpart meaning *running now*. Only the running-state `RUNNING` binary sensor is kept; the base "connected" boolean is filtered out of the sensor sweep.
- **Stale-data availability**: entities report `unavailable` when the coordinator marks the latest data as stale.
- **Internal refactors**: `EXTRA_SENSORS` decomposed into shared `const.py` maps; `sensor.py` DRY/KISS helpers (`_param_value`, `_running_state_base_keys`, `_append_controller_sensor`). No user-visible entity behavior change.

### Fixed

- **`select.heater_mode` write ID resolved from `mergedData`** ([#235](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/235)): previously wrote to a hardcoded parameter (`55`), wrong on controllers using a different index (e.g. ecoMAX860D3-HB uses `58`), so mode changes silently reverted. Now resolves write ID/name/options from `mergedData`, honors device locks and `minv`/`maxv`, and keeps a legacy fallback.
- **No duplicate heater-mode select**: the heater-mode parameter is skipped in dynamic select creation so it does not shadow `select.heater_mode`.
- **Mixer entities for unconnected mixers no longer created**: mixer temperature/setpoint sensors are owned exclusively by `create_mixer_sensors` (validates presence, groups on the Mixer device); phantom mixer keys are dropped.
- **Duplicate `unique_id` collisions for mixer/lambda sensors fixed**: mixer/lambda keys are excluded from the all-sensors sweep so the correctly device-grouped sensors win.
- **Mixer/HUW schedule sensors grouped on the correct device** under split mode; schedules for unconnected mixers are skipped.
- **Locked mixer setpoints detected and surfaced**: `Mixer N target temperature` numbers now resolve their `mergedData` counterpart, show the lock icon/reason, and raise a user-facing error on writes to locked parameters.
- **Clear error on rejected number writes**: the entity raises a `HomeAssistantError` (UI notification) instead of silently logging.

### Translations

- **EN, PL, CZ, FR, UK** updated for the new heat-pump/Phoenix sensors, health diagnostics, polling/device settings steps, operational binary sensors, and diagnostic config values.

### Migration

- **Heating schedules moved to Calendar entities.** Old `*_schedule` sensors (e.g. *Heating schedule*, *Mixer 1 schedule*, *Water heater schedule*) become **Unavailable**. Delete them manually in **Settings → Devices & Services → ecoNET300 → Entities** (filter *Unavailable*).
- **Some duplicate boiler-output sensors removed** in favor of `RUNNING` binary sensors — delete any leftover **Unavailable** `sensor.*` entries the same way.
- Default **split** grouping restores separate devices; a leftover empty merged `PLUM ecoNET300` device may remain and can be removed via **Settings → Devices & Services → Devices**.

### Tests

- Added/extended coverage: device grouping (split vs single), schedule-sensor routing, absent-mixer suppression, heater-mode helpers, dynamic number/lock detection, and binary-sensor de-duplication.

---

## [v1.2.7] - 2026-05-24

### Fixed

- **ecoMAX360i temperature sensors crash on `"off"` ([#227](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/227))**: `ActualFlowTemp`, `ActualReturnTemp`, `Circuit1DesiredLWT`, and other ecoMAX360i numeric sensors no longer raise `ValueError` when the heat-pump controller reports the literal string `"off"` from `informationParams` / `editParams`. A scoped `_numeric_or_none` value processor now coerces non-numeric API responses to `None`, so HA renders the entity as `unavailable` until a real numeric value arrives, instead of failing entity setup.
- **`rmData` `NoneType` crash in `_lookup_cdp_value`**: Sensor entities no longer raise `AttributeError: 'NoneType' object has no attribute 'get'` when the `rmCurrentDataParams` endpoint returns `None` for a single coordinator update (transient device hiccup, malformed response, etc.). Root cause was fixed in `common.py` — the RM result loops now normalize both exceptions and `None` results to `{}`, so every key in `rm_data` is guaranteed to be a dict for downstream consumers.
- **`mode` / `transmission` enum sensors crash on unknown values ([#223](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/223))**: `SENSOR_ENUM_OPTIONS` for `mode` and `transmission` now include `STATE_UNKNOWN` as a valid option. Previously, when the controller sent an unrecognized mode value (or data was stale after a transient 503/500 error), the value processor returned `"unknown"` which was not in the declared options list, causing HA to reject every coordinator update with `ValueError`.
- **`select.py` NoneType crash on `regParamsData`**: `extra_state_attributes` and `_handle_coordinator_update` now use `or {}` pattern to handle `None` regParamsData gracefully.

### Added

- **New ecoMAX360i heat pump sensors**: `afterCompressorTemp`, `beforeCompressorTemp`, `exhaustGasTemp`, `outdoorTemp`, `HPStatusWorkMode`, `HPStatusPresetTemp`, `HPStatusControl`, `HeatSourceCalcPresetTemp`, `AxenUpperPump`, `AxenWorkState`
- **SSA (weather compensation) sensors**: `ssaState`, `ssaCorr`, `ssaPrevTemp`
- **Diagnostics: raw probes** for endpoints the integration does not consume but whose response shape helps identify protocol/controller variants — `rmDeviceList`, `rmCurrentDataObject`, legacy `/sys`, `rmParamsData` without `uid`. Captured under `extended_endpoints.raw_probes`.
- **Diagnostics: "Generate diagnostics report" options-flow action** ([#231](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/231)): a new menu entry under Settings → Devices & Services → ecoNET300 → Configure that runs the full collection, writes a redacted JSON report to `homeassistant.log` with a unique marker (`ECONET300_DIAGNOSTICS_REPORT`), and raises a persistent notification with a triage-friendly summary.
- **Brand icons**: `icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`

### Tests

- 472 tests pass (was 449); 4 pre-existing skips unchanged.

### Translations

- **EN + PL** translations for new heat pump sensors, SSA sensors, and the diagnostics options-flow step.

---

## [v1.2.6] - 2026-04-21

### Fixed

- **Dynamic select entities not saving changes** ([#225](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/225), [#224](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/224)): `EconetDynamicSelect.async_select_option` now calls `api.set_param_by_index` (the `rmNewParamIndex` endpoint) instead of `api.set_param`. Previously, dynamic select parameters that were not explicitly mapped in `RMNEWPARAM_PARAMS` / `NUMBER_MAP` / `CONTROL_PARAMS` (e.g. `Output H1` = 159, `Output H2 and H3` = 160, `Feeding time` = 28 on ecoMAX810P-L and equivalents on ecoMAX860P3-O / ecoMAX920P1-O) fell through to the default `newParamName=<numeric_id>` route, which the controller silently ignored — so UI changes never persisted. Static `heaterMode` (param `55`) was unaffected because it is explicitly listed in `RMNEWPARAM_PARAMS`.

### Added

- **Test fixture for `ecoMAX920P1-O`** under `tests/fixtures/ecoMAX920P1-O/` (18 JSON files + README) generated from real diagnostics via `scripts/create_fixture_from_diagnostics.py`; includes 20 dynamic-select candidates used to pin the fix above
- **Regression tests** (`TestDynamicSelectEntities` in `tests/test_dynamic_number_entities.py`): parametrized across `ecoMAX810P-L`, `ecoMAX860P3-O`, and `ecoMAX920P1-O` — asserts `set_param_by_index` is called (and `set_param` is not), verifies error handling for failed writes and invalid options

---

## [v1.2.5] - 2026-04-09

### Fixed

- **ecoSOL 301 / ecoSOL 500 sensors** ([#219](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/219)): Sensor platform now uses `ECOSOL_SENSORS` (`T1`, `P1`, `TzCWU`, etc.) when `controllerID` is an ecoSOL model, instead of boiler-only `DEFAULT_SENSORS` (which left critical sensors unavailable after v1.1.16)

### Added

- **Diagnostics**: `api_endpoint_data.extended_endpoints` — per-endpoint snapshots for RM API data (`rmParamsNames`, `rmParamsData`, `rmStructure`, `rmCurrentDataParams`, languages, locks, alarms, etc.) and optional **`editParams`**; failures are isolated so one timeout does not empty the rest
- **`fetch_edit_params`** / `API_EDIT_PARAMS_URI` for `GET /econet/editParams` (module-dependent; missing endpoints appear as `_ha_diagnostics_unavailable` in diagnostics)
- **`scripts/create_fixture_from_diagnostics.py`**: can emit `editParams.json`, `rmParamsNames.json`, and other RM fixture files from `extended_endpoints` when present
- **Tests**: `ecoSOL301` fixture folder and sensor mapping regression tests ([#219](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/219))

### Documentation

- **[MIGRATION.md](docs/MIGRATION.md)**: Troubleshooting for ecoSOL 301/500 sensors after upgrading from v1.1.16

---

## [v1.2.4] - 2026-03-24

### 🔧 Improvements

- **Alarm Event Translations**: Unified alarm event entity name to "Alarm" across all languages and added translated `state_attributes` for `alarm_triggered` / `alarm_cleared` event types (EN, PL, CZ, FR, UK)
- **Missing Alarm Translations**: Added `last_alarm`, `alarm_count`, `alarm_active`, and `boiler_alarm` translations for Czech, French, and Ukrainian — previously only English and Polish were covered

---

## [v1.2.3] - 2026-03-26

### ✨ New Features

- **Alarm Sensors** ([#71](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/71)): Real-time alarm monitoring from `sysParams.alarms` + `rmAlarmsNames`
  - **Last Alarm** sensor: shows the most recent alarm description with full details in attributes
  - **Alarm Count** sensor: total number of alarms with the 5 most recent in attributes
  - **Alarm Active** binary sensor: ON when any alarm is currently active (device class: `problem`)
  - **Boiler Alarm** event entity: fires `alarm_triggered` / `alarm_cleared` events for instant notification automations
- **Schedule Sensors** — **[Schedules Guide](docs/SCHEDULES.md)**: Auto-created sensor entities for every schedule configured on the device (boiler, water heater, mixers, thermostats, circulation pump, etc.)
  - **Native value**: Today's active-hours summary (e.g. `06:00-12:00, 20:00-00:00`)
  - **Attributes**: Per-day summaries (sunday–saturday) + schedule metadata — perfect for Markdown cards
  - **Dynamic**: Only schedules present on your device are created (no extra clutter)
  - **Translated**: EN, PL, FR, UK, CZ — 20 schedule types covered
  - **Icon**: `mdi:calendar-clock` for all schedule sensors
- **ecoMAX360i Sensors**: Added flap valve states, heat demanded, water pump running, Axen heat pump temperatures, circuit comfort/eco setpoints
- **Schedule Service**: New `econet300.get_schedule` service to read ecoMAX heating schedules (boiler, mixers, thermostats, water heater)

### 🔧 Improvements

- **API Throttling**: Added semaphore-based concurrency limit (max 3 parallel requests) to prevent overwhelming the ecoNET module ([#210](https://github.com/jontofront/ecoNET-300-Home-Assistant-Integration/issues/210))
- **Update Timeouts**: First update gets 120s timeout (cold cache), subsequent updates 30s
- **Legacy Number Entities**: Simplified fallback — mixer entities only (basic entities already created by `_create_basic_entities`)
- **PLATFORMS list**: Sorted alphabetically, added `Platform.EVENT`

### 📖 Documentation

- **[Alarms & Events Guide](docs/ALARMS_AND_EVENTS.md)** — entity details, automation examples (push notifications, persistent alerts, logbook logging)
- **[Schedules Guide](docs/SCHEDULES.md)** — how to display heating schedules on your dashboard

---

## [v1.2.2] - 2026-02-15

### ✨ New Features

- **Custom Entity Selector**: Create your own sensors and binary sensors from any parameter available on your ecoNET device — directly from the Home Assistant UI, no code changes needed
  - Choose from **regParams** (named parameters) or **regParamsData** (numeric IDs with names)
  - Configure each entity: friendly name, device group, entity type, category
  - For sensors: set unit, device class, and display precision
  - All custom entities appear immediately after saving

### 🐛 Bug Fixes

- **Fuel consumption sensor not working**: Fixed a race condition and unique ID mismatch that prevented `FuelConsumptionTotalSensor` from being created
- **Duplicate number entity IDs**: Dynamic entities from `mergedData` no longer collide with static number entities
- **"Unknown" state for custom entities**: Entities configured from `regParamsData` now correctly resolve their values
- **NoneType crash on startup**: Safely handle missing `regParams` data during initialization

### 🔧 Improvements

- Merged `regParamsData` and `rmCurrentDataParams` into a single endpoint for easier entity selection
- Enriched parameter labels showing names, units, and current values
- Static sensors and binary sensors automatically filtered from selection list to prevent duplicates
- Replaced all hardcoded `fuelStream` strings with `SENSOR_FUEL_STREAM` constant
- Updated README with new Custom Entity Selector screenshots

---

## [v1.2.1] - 2026-02-24

### 🚀 New Features

- **Fuel Consumption Tracking**: New `fuel_consumption_total` sensor that tracks total fuel usage in kg
  - Integrates the `fuelStream` rate sensor (kg/h) over time using trapezoidal method
  - Persists across Home Assistant restarts
  - New services: **Reset meter** and **Calibrate meter** to manage the counter
- **Legacy Device Support**: Automatic detection of devices that don't support RM endpoints
  - Devices without RM API support (older firmware) are now handled gracefully
  - No more errors or timeouts for legacy modules

### 🐛 Bug Fixes

- **Boiler ON/OFF Switch Not Updating**: Fixed bug where the switch stopped updating after initial load
  - Switch now correctly reflects boiler state on every poll cycle
  - Manually turning off the boiler is now properly detected
- **Boiler Switch State Logic**: Improved ON/OFF detection using operation mode mapping
  - Unknown or unexpected mode values now safely default to OFF

### 📦 New Device Support

- Added test fixtures for **ecoMAX860D3-HB**
- Added test fixtures for **ecoMAX860P3-O**
- Added test fixtures for **ecoMAX360-cf8**
- Added test fixtures for **SControl EM892**

---

## [v1.2.0] - 2025-01-28

### 🚀 New Features

- **Dynamic Entity System**: Complete rewrite of entity creation from `mergedData` API
  - 165+ dynamic parameters from boiler's remote menu
  - Automatic entity type detection (Number, Switch, Select, Sensor)
  - Category-based entity grouping with smart defaults (CONFIG entities disabled by default)

- **Mixer Device Support**: Entities correctly assigned to mixer devices (Mixer 1-4)
  - Keyword-based detection for mixer-related entities (`MIXER_RELATED_KEYWORDS`)
  - Hardware validation to prevent phantom mixer devices

- **ecoSTER Panel Detection**: Smart filtering for ecoSTER-related entities
  - Entities only created when ecoSTER panel is connected (`ecoster_exists()`)

- **Parameter Locking**: Device-side parameter locks reflected in Home Assistant
  - Lock icon (`mdi:lock`) displayed for locked parameters
  - Lock reason shown in entity attributes

- **Transmission State Mappings**: Added complete transmission state support
  - 14 boiler operation modes with proper state mappings
  - Multi-language translations (EN, PL, FR) for all modes
  - Icons and state translations in `icons.json`

- **Expanded Boiler Status Codes**: Complete support for all 27 known boiler operation status codes
  - Added all status codes from ecoNET cloud JavaScript to `SENSOR_STATUS_CO_MAPPING`
  - New status codes: `prevention` (16), `work_grate` (17), `supervision_grate` (18), `calibration` (19), `maintain` (20), `afterburning` (21), `chimney_sweep` (22), `heating` (23), `open_door` (24), `cooling` (25), `safe` (26)

- **Repair Issues System** (Gold tier `repair-issues` rule)
  - Connection Failure Detection: Automatically detects persistent connection failures (after 5 consecutive failures)
  - User-Friendly Repairs: Repair issues appear in **Settings → System → Repairs** with clear descriptions
  - One-Click Fix: Users can update connection settings directly from the Repairs UI
  - Auto-Resolution: Repair issues automatically removed when connection is restored

- **Reconfiguration Flow** (Gold tier `reconfiguration-flow` rule)
  - Options Flow: Added ability to reconfigure host, username, and password after initial setup
  - Easy Access: Available via integration options (gear icon) in Settings → Devices & Services
  - Validation: Connection is validated before applying changes

### 🐛 Bug Fixes

- **Number Entity Min/Max**: Fixed initialization to properly handle `0.0` as valid minimum value
- **Heating Curve Values**: Fixed value setting - now correctly sends float values to API via `set_param_by_index()`
- **Boiler On/Off Switch**: Fixed state reading from `regParams.mode` instead of incorrect path
- **Entity Icons**: Fixed `icons.json` translations using `_attr_has_entity_name` attribute
- **Switch Entity Init**: Fixed `async_write_ha_state()` called before entity added to Home Assistant
- **Entity Registry Default**: Reverted property-based `entity_registry_enabled_default` to maintain compatibility
- **moduleEcoSTERSoftVer**: Fixed incorrect treatment as numeric sensor (#189)
- **Dynamic Entity Limits**: Skip API limits lookup for entities with pre-set limits from mergedData (reduces log spam)

### 🔧 Improvements

- **Number Entity Input Mode**: Changed basic NUMBER_MAP entities from slider to input box for easier value entry

### ⚙️ Technical Improvements

- **API Enhancement**: New `set_param_by_index()` method for dynamic parameter editing
- **Entity Registry**: CONFIG category entities disabled by default, DIAGNOSTIC/uncategorized enabled
- **Code Quality**: Refactored mixer keywords to `MIXER_RELATED_KEYWORDS` constant in `const.py`
- **Validation Layer**: Centralized parameter validation in `common_functions.py`
  - `validate_parameter_data()`, `is_parameter_locked()`, `get_lock_reason()`
  - `should_be_number_entity()`, `should_be_switch_entity()`, `should_be_select_entity()`
- **Component Detection**: `get_validated_entity_component()` with hardware validation
- **Entity Setup**: Enhanced setup process to ensure registration for updates even when coordinator data unavailable
- **Failure Tracking**: Coordinator now tracks consecutive connection failures
- **Issue Registry Integration**: Uses Home Assistant's native issue registry for repairs
- **Entry Cleanup**: Repair issues automatically cleaned up when integration is removed
- **PARALLEL_UPDATES**: Added constant for polling integration compliance
- **CI Updates**: Updated `actions/checkout` from v4 to v6 in GitHub workflows

### 🌐 Translation Updates

- **Status Code Translations**: Added translations for all 27 status codes in 5 languages (English, Polish, French, Ukrainian, Czech)
- **Repair Issue Translations**: Added translations for repair issues in all 5 languages

### 🧪 Testing

- New tests for `async_remove_entry` and repair issue cleanup
- Updated tests for switch exception handling and dynamic number entity key generation

### 📚 Documentation

- Added `docs/DYNAMIC_ENTITY_VALIDATION.md` for dynamic entity system
- **Boiler Operation Mode Reference**: Complete mapping table with 14 operation modes
- Updated API documentation with 80+ discovered endpoints
- Enhanced cursor rules for dynamic entity changes
- Improved bug report template with dropdown device selection

---

## [v1.1.16] - 2025-12-29

### 🚀 New Features

- **Reconfigure Flow**: You can now update your ecoNET300 connection settings (IP address, username, password) without removing the integration!
  - **How to use**: Settings → Devices & Services → ecoNET300 → ⋮ → Reconfigure
  - **Use case**: After power outages, if your device gets a new IP address, just reconfigure — no data loss!
  - **Translations**: Available in English, Polish, Czech, French, and Ukrainian
  - **Files Modified**: `config_flow.py`, `strings.json`, all translation files

### 🐛 Bug Fixes

- **#187 - Sensors Not Refreshing**: Fixed critical bug where mixer and other sensors stopped updating automatically
  - **Problem**: If initial data was missing, entities never registered with the coordinator for updates
  - **Solution**: Moved `super().async_added_to_hass()` to run first, ensuring entities always register for updates
  - **Impact**: All sensors (especially mixers) now refresh automatically every 30 seconds
  - **Files Modified**: `entity.py`

- **#189 - Firmware Version ValueError**: Fixed error when ecoSTER/ecoSRV firmware versions caused crashes
  - **Problem**: `moduleEcoSTERSoftVer` and `ecosrvSoftVer` values like `'1.25.90'` were incorrectly treated as numeric
  - **Solution**: Added these keys to `ENTITY_PRECISION` with `None` value to mark them as non-numeric
  - **Impact**: No more `ValueError: could not convert string to float` errors in logs
  - **Files Modified**: `const.py`

### 📋 Issue Form Improvements

- **Bug Report Form**: Simplified device selection (dropdown instead of checkboxes), removed "How to reproduce?", added diagnostics upload instructions with [HA docs link](https://www.home-assistant.io/integrations/diagnostics/)
- **Feature Request Form**: Replaced long "New Sensor" form with a generic, simplified "Feature Request" form that works for any feature type

### 🔧 Technical Changes

- **Home Assistant Version**: Updated minimum requirement to `>=2025.2.2`
- **Config Flow**: Updated docstrings from "Example Integration" to "ecoNET300 Integration"

---

## [v1.1.15] - 2025-01-13

### New Features

- **Universal Select Entity System**: Implemented dynamic select entity creation with camel_to_snake conversion
  - **Dynamic Configuration**: Select entities now created from `const.py` mappings instead of hardcoded definitions
  - **Camel Case Support**: API parameters use camelCase format (`heaterMode`) with automatic snake_case conversion for entity IDs
  - **Scalable Architecture**: Easy to add new select entities by updating `SELECT_KEY_SET`, `SELECT_KEY_STATE`, and `SELECT_KEY_VALUES`
  - **Files Modified**: `custom_components/econet300/select.py`, `custom_components/econet300/const.py`

### Bug Fixes

- **Select Entity Translation Display**: Fixed issue where raw values were shown instead of translated text
  - **Problem**: Option values in dictionary were lowercase (`"summer"`) but translations expected Title Case (`"Summer"`)
  - **Solution**: Updated all option values to use Title Case consistently across all files
  - **Impact**: UI now displays proper translations (e.g., "Summer" instead of "summer")
  - **Files Modified**: `const.py`, `icons.json`, `strings.json`, all translation files

- **Select Entity Option Conversion**: Fixed dictionary lookup errors in option value conversion
  - **Problem**: Legacy functions used wrong dictionary keys (`"heater_mode"` vs `"heaterMode"`)
  - **Solution**: Updated `get_heater_mode_value()` and `get_heater_mode_name()` to use correct camelCase keys
  - **Impact**: Select entity option changes now work correctly (e.g., changing to "Summer" mode)
  - **Files Modified**: `custom_components/econet300/select.py`

- **Translation Case Consistency**: Fixed case mismatch between option values and translation keys
  - **Problem**: Dictionary values and translation keys had different case formats
  - **Solution**: Standardized all option values to Title Case format
  - **Impact**: Proper translation display in all supported languages
  - **Files Modified**: All translation files (`en.json`, `pl.json`, `fr.json`, `uk.json`)

### Technical Improvements

- **Code Cleanup**: Reduced verbose debug logging while preserving essential troubleshooting information
  - **Removed**: 9 verbose debug logs that cluttered output
  - **Kept**: 25 essential debug logs for troubleshooting
  - **Benefits**: Cleaner logs, better performance, easier debugging
  - **Files Modified**: `custom_components/econet300/select.py`

- **Icon System Optimization**: Centralized icon management in `icons.json` file
  - **Removed**: Duplicate icon mappings from `const.py`
  - **Centralized**: All icon definitions now in `icons.json` following Home Assistant best practices
  - **State-Specific Icons**: Select options now have proper state-specific icons
  - **Files Modified**: `custom_components/econet300/const.py`, `custom_components/econet300/icons.json`

- **Translation Structure**: Updated translation format to use proper Home Assistant `options` structure
  - **Before**: Separate translation keys for each option (`heater_mode_winter`, `heater_mode_summer`)
  - **After**: Proper `options` structure with option keys (`Winter`, `Summer`, `Auto`)
  - **Benefits**: Better Home Assistant integration, cleaner translation files
  - **Files Modified**: All translation files

### Multi-language Support

- **Enhanced Select Entity Translations**: Added comprehensive translations for select entity options
  - **English**: Winter, Summer, Auto
  - **Polish**: Zima, Lato, Auto
  - **French**: Hiver, Été, Auto
  - **Ukrainian**: Зима, Літо, Авто
  - **Files Modified**: All translation files (`en.json`, `pl.json`, `fr.json`, `uk.json`)

## [v1.1.14] - 2025-01-10

### New Features

- **Multi-language Support**: Added comprehensive translation support for 6 languages
  - **Czech (cs)**: Complete translation coverage with 348 parameters
  - **French (fr)**: Complete translation coverage with 876 parameters
  - **Ukrainian (uk)**: Complete translation coverage with 855 parameters
  - **Enhanced Testing**: Updated all translation test scripts to validate all 6 languages
  - **Cloud Integration**: Translations sourced from official ecoNET cloud reference
  - **Files Added**: `custom_components/econet300/translations/cz.json`, `fr.json`, `uk.json`
  - **Files Updated**: `scripts/check_translations.py`, `tests/test_translations_comprehensive.py`

### Bug Fixes

- **Type Compatibility Error**: Fixed MyPy type checking error in sensor platform
  - **Problem**: `gather_entities` function had incompatible type annotations causing MyPy errors
  - **Solution**: Updated return type from `list[EconetSensor]` to `list[SensorEntity]` to accommodate all sensor types
  - **Impact**: Resolves type compatibility issues with MixerSensor, LambdaSensors, and EcoSterSensor entities
  - **Files Modified**: `custom_components/econet300/sensor.py`
  - **Technical Details**: Changed function signature to use base `SensorEntity` type instead of specific `EconetSensor` type

### Technical Improvements

- **Type Safety**: Improved type annotations for better code maintainability
  - **Before**: Function expected only `EconetSensor` entities but was receiving mixed sensor types
  - **After**: Function properly handles all sensor entity types through base class inheritance
  - **Benefits**: Better type safety, cleaner code, and proper MyPy compliance

## [v1.1.13] - 2025-09-03

### Added

- **Integration Diagnostics Support**: Added comprehensive diagnostics functionality for troubleshooting
  - **Config Entry Diagnostics**: Download detailed configuration and system information
  - **Device Diagnostics**: Download device-specific information including entity states and API data
  - **Sensitive Data Protection**: Automatic redaction of sensitive information (passwords, UIDs, network details)
  - **API Endpoint Data**: Raw data from all API endpoints (sysParams, regParams, regParamsData, paramEditData)
  - **Entity Information**: Current values, units, and attributes for all entities
  - **Integration Version**: Version information included in diagnostics output
  - **Error Handling**: Robust error handling with graceful degradation
  - **File Structure**: Diagnostics functionality properly separated into dedicated `diagnostics.py` file
  - **Comprehensive Documentation**: Complete diagnostics guide with troubleshooting instructions and usage examples

### Implementation Details

- **New File**: `custom_components/econet300/diagnostics.py` - Dedicated diagnostics module
- **New Documentation**: `docs/DIAGNOSTICS.md` - Comprehensive diagnostics documentation and troubleshooting guide
- **Diagnostics Implementation**: Implemented `async_get_config_entry_diagnostics` and `async_get_device_diagnostics` functions
- **Comprehensive Testing**: Added test coverage for diagnostics functionality
- **Code Quality**: Fixed linting issues and improved error handling
- **Security**: Implemented sensitive data redaction for device UIDs, passwords, API keys, and network information
- **Documentation**: Updated README.md with diagnostics section and link to detailed documentation

## [v1.1.12] - 2025-09-03

### v1.1.12 New Features

- **Summer/Winter/Auto Mode Control**: Added comprehensive heater mode selection functionality
  - **New Select Entity**: `select.heater_mode` for controlling boiler operation modes
  - **Three Operation Modes**:
    - **Winter Mode** (0): Full heating operation for cold weather
    - **Summer Mode** (1): Hot water only operation for warm weather
    - **Auto Mode** (2): Automatic mode selection based on conditions
  - **API Integration**: Direct control via ecoNET API parameter 55
  - **State Management**: Real-time mode synchronization with boiler controller
  - **Logging**: Comprehensive logging for mode changes with context for Home Assistant logbook

### v1.1.12 Improvements

- **API Parameter Handling**: Enhanced API parameter handling for better reliability
  - **Endpoint Mapping**: Improved parameter endpoint mapping for different parameter types
  - **Error Handling**: Better error handling and validation for parameter changes
  - **State Synchronization**: Improved state synchronization between Home Assistant and boiler controller

### v1.1.12 Implementation Details

- **Select Platform**: Added new `select.py` platform for mode selection entities
- **Constants**: Added `HEATER_MODE_VALUES` and `HEATER_MODE_PARAM_INDEX` constants
- **Translation System**: Integrated heater mode options with Home Assistant translation system
- **API Methods**: Enhanced `set_param()` method to handle different parameter types
- **Entity Management**: Added proper entity lifecycle management for select entities

## [v1.1.10] - 2025-08-30

### v1.1.10 New Features

- **Modern Icon Translation System**: Implemented comprehensive icon management using Home Assistant's recommended approach
  - **New Icon Management**: All icons now managed through `icons.json` with proper translation keys
  - **State-Based Icons**: Added dynamic icons that change based on entity state (status_co, status_cwu, mode, lambda_status)
  - **Multi-Language Support**: Icons properly integrated with translation system for internationalization
  - **Icon Validation**: All Material Design Icons validated and replaced invalid ones with proper alternatives

### v1.1.10 Architecture Changes

- **Icon System Architecture**: Replaced old icon constants with modern translation-based approach
  - **Before**: Icons defined in `const.py` as hardcoded constants
  - **After**: Icons managed in `icons.json` with translation key mapping
  - **Benefits**: Better maintainability, easier customization, Home Assistant best practices compliance

- **Pre-commit Configuration**: Streamlined development workflow
  - **Removed**: codespell hook that was causing false positives
  - **Kept**: ruff (linting), ruff-format (formatting), mypy (type checking)
  - **Impact**: Cleaner, faster pre-commit checks with focus on essential quality metrics

### v1.1.10 Bug Fixes

- **Invalid Material Design Icons**: Resolved 20+ non-existent icon references
  - **Problem**: Many icons like `mdi:screw-lag`, `mdi:fire-off`, `mdi:gauge-off` didn't exist in MDI database
  - **Solution**: Replaced with valid alternatives like `mdi:gauge`, `mdi:fire`, `mdi:conveyor-belt`
  - **Impact**: All entities now display proper icons in Home Assistant UI

- **Icon Display Issues**: Fixed entities not showing icons in UI
  - **Problem**: Some entities like `feeder_works` and `contact_gzc` had missing or broken icons
  - **Solution**: Implemented proper translation key mapping and icon validation
  - **Impact**: Consistent icon display across all entity types

## [v1.1.9] - 2025-08-27

### v1.1.9 Improvements

- **Logging Level Refactoring**: Major refactoring of logging levels throughout the integration
- **VS Code Settings Optimization**: Streamlined development environment configuration

### v1.1.9 Bug Fixes

- **Git Pre-commit Hook Issues**: Fixed file formatting issues that caused pre-commit hook failures
  - **Problem**: Pre-commit hooks were failing due to trailing whitespace and end-of-file formatting
  - **Solution**: Cleaned up file formatting to meet git hook requirements
  - **Impact**: All pre-commit hooks now pass successfully, ensuring code quality
  - **Files Modified**: `.vscode/settings.json`

### v1.1.9 Technical Changes

- **Logging Refactoring**: Systematic review and adjustment of log levels across the codebase
- **VS Code Configuration**: Streamlined Ruff settings to use native VS Code support
- **Git Hooks**: Ensured all pre-commit hooks pass for consistent code quality
- **Development Environment**: Cleaner, more maintainable VS Code configuration
- **Code Quality**: Improved logging practices for better debugging and monitoring

## [v1.1.8] - 2025-08-11

### Critical Fixes

- **Critical Error Resolution**: Fixed `TypeError: argument of type 'NoneType' is not iterable` error
  - **Problem**: System crashed when controllers didn't support `rmCurrentDataParamsEdits` endpoint
  - **Solution**: Added controller-specific endpoint support detection and comprehensive safety checks
  - **Impact**: No more crashes for ecoSOL500, ecoSOL, SControl MK1, and ecoMAX360i controllers
  - **Files Modified**: `custom_components/econet300/api.py`, `common.py`, `entity.py`

- **API Endpoint Error**: Fixed `Data for key: data does not exist in endpoint: rmCurrentDataParamsEdits` error
  - **Problem**: API calls to unsupported endpoints caused system failures
  - **Solution**: Implemented proactive controller detection to skip unsupported endpoints
  - **Impact**: Better performance and stability for all controller types
  - **Files Modified**: `custom_components/econet300/common.py`

### v1.1.8 New Features

- **Controller-Specific Endpoint Support**: Added intelligent detection of endpoint compatibility
  - **Supported Controllers**: ecoMAX series (810P-L, 850R2-X, 860P2-N, 860P3-V)
  - **Unsupported Controllers**: ecoSOL500, ecoSOL, SControl MK1, ecoMAX360i
  - **Smart Detection**: System automatically detects controller type and skips incompatible endpoints
  - **Performance Improvement**: No unnecessary API calls to unsupported endpoints

- **Comprehensive Safety Checks**: Added multiple layers of protection against None values
  - **API Level**: Ensures `fetch_param_edit_data()` always returns dict, never None
  - **Entity Level**: Double-checks params_edits is always a dict before processing
  - **Logging**: Clear warnings when unexpected None values are encountered
  - **Graceful Degradation**: System continues working even when endpoints are unavailable

### v1.1.8 Improvements

- **Error Handling Strategy**: Changed from reactive error handling to proactive endpoint detection
  - **Before**: Made API calls first, then handled errors when they occurred
  - **After**: Check controller compatibility first, then make only supported API calls
  - **Benefits**: Faster startup, better performance, no crashes, cleaner logs

### v1.1.8 Implementation Details

- **skip_params_edits Function**: Enhanced to detect all unsupported controller types
- **Safety Checks**: Added multiple validation layers in entity update methods
- **Documentation**: Updated API documentation with controller-specific endpoint information
- **Code Quality**: Improved error handling and logging throughout the system

## [v1.1.7] - 2025-08-08

### v1.1.7 Bug Fixes

- **Entity Category Mapping**: Fixed binary sensor entity categories for better UI organization
  - **Problem**: Diagnostic entities like 'lan', 'wifi', 'mainSrv' were showing in Sensors section instead of Diagnostics
  - **Solution**: Added explicit entity_category property to EconetBinarySensor class and proper type annotations
  - **Impact**: Diagnostic entities now appear in the correct Diagnostics section in Home Assistant UI
  - **Files Modified**: `custom_components/econet300/binary_sensor.py`
  - **Technical Details**: Added EntityCategory import and explicit entity_category property with proper type annotations

### v1.1.7 Implementation Details

- **Type Annotations**: Fixed mypy type checking errors for \_attr_is_on property
- **Entity Category Property**: Added explicit entity_category property to ensure proper category inheritance
- **Code Quality**: All pre-commit checks pass including mypy static type checking

## [v1.1.6] - 2025-08-08

### v1.1.6 New Features

- **ecoSOL500 Solar Collector Support**: Added comprehensive support for ecoSOL500 solar collector controller
  - **New Device Type**: Full integration with ecoSOL500 solar collector capabilities
  - **Temperature Sensors**: Added support for T1-T6 temperature sensors (collector, tank, return temperatures)
  - **Hot Water Temperature**: Added TzCWU sensor for hot water temperature monitoring
  - **Pump Status Sensors**: Added P1 and P2 pump status sensors
  - **Output Status**: Added H output status sensor
  - **Heat Output**: Added Uzysk_ca_kowity (total heat output) sensor with percentage unit
  - **Test Fixtures**: Added complete test fixtures for ecoSOL500 validation
  - **Translation Support**: Added proper translations for all ecoSOL500 sensors

### v1.1.6 Bug Fixes

- **Entity Category Mapping**: Fixed binary sensor entity categories for better UI organization
  - **Problem**: Diagnostic entities like 'lan', 'wifi', 'mainSrv' were showing in Sensors section instead of Diagnostics
  - **Solution**: Added proper entity_category mapping in binary sensor creation
  - **Impact**: Diagnostic entities now appear in the correct Diagnostics section in Home Assistant UI
  - **Files Modified**: `custom_components/econet300/binary_sensor.py`

### v1.1.6 Development Tools

- **Code Quality Tools**: Enhanced development workflow with professional code quality tools
  - **Pre-commit Hooks**: Added comprehensive pre-commit configuration with debug statement prevention and docstring checks
  - **Type Checking**: Added mypy static type checking with proper dependencies
  - **Security Analysis**: Added CodeQL security analysis workflow for automated vulnerability detection
  - **Files Modified**: `.pre-commit-config.yaml`, `.github/workflows/codeql.yml`

### v1.1.6 Implementation Details

- **Constants Organization**: Added ecoSOL500-specific sensor mappings, device classes, units, and icons
- **Entity Creation Logic**: Improved entity category handling for better UI organization
- **Development Standards**: Enhanced code quality with automated linting, formatting, and security checks
- **Documentation**: Updated development workflow with professional standards

## [v1.1.5] - 2025-08-06

### v1.1.5 New Features

- **ecoMAX850R2-X Support**: Added comprehensive support for the new ecoMAX850R2-X boiler controller
  - **New Device Type**: Full integration with ecoMAX850R2-X controller capabilities
  - **ecoSTER Thermostat Support**: Added support for up to 8 ecoSTER room thermostats
  - **Enhanced Sensor Support**: Added new sensors specific to ecoMAX850R2-X (fuelConsum, fuelStream, tempBack, transmission)
  - **Documentation**: Created comprehensive documentation for ecoMAX850R2-X features and capabilities
  - **Test Fixtures**: Added complete test fixtures for ecoMAX850R2-X validation

### v1.1.5 Bug Fixes

- **statusCO Sensor Translation**: Fixed missing translation for statusCO sensor causing "PLUM ecoNET300" display issue
  - **Problem**: statusCO sensor was missing translation key in sensor section
  - **Solution**: Added status_co translation to all translation files (strings.json, en.json, pl.json)
  - **Impact**: statusCO sensor now displays as "Central heating status" instead of raw translation key
  - **Files Modified**: Translation files in sensor section

### v1.1.5 Architecture Changes

- **ecoSTER as Separate Devices**: Refactored ecoSTER thermostats to be separate Home Assistant devices
  - **Device Structure**: Each ecoSTER thermostat (1-8) now appears as a separate device under the main controller
  - **Entity Organization**: ecoSTER sensors and binary sensors are properly grouped by thermostat
  - **Module Detection**: ecoSTER entities only created when moduleEcoSTERSoftVer is present in sysParams
  - **Files Modified**: `custom_components/econet300/entity.py`, `sensor.py`, `binary_sensor.py`

### v1.1.5 Implementation Details

- **Constants Organization**: Reorganized sensor and binary sensor mappings for better device-specific support
- **Translation Validation**: Added comprehensive validation logic and commit workflow documentation
- **Entity Creation Logic**: Improved module detection and entity filtering for ecoSTER devices
- **Documentation**: Updated cursor rules with validation guidelines and commit workflow

## [v1.1.4] - 2025-01-XX

### Version Update

- **Version Update**: Updated version to 1.1.4

## [v1.1.3] - 2025-07-15

### v1.1.3 New Features

- **Mixer Temperature Setpoints**: Added support for mixer temperature setpoints 1-6
  - **New Number Entities**: mixerSetTemp1 through mixerSetTemp6 (parameters 1287-1292)
  - **Translation Support**: Added proper translations for all mixer setpoints in English and Polish
  - **Smart Entity Creation**: Only creates entities for mixers that exist on your specific boiler model
  - **Files Modified**: `custom_components/econet300/const.py`, translation files

### v1.1.3 Improvements

- **Exception Handling**: Improved debugging by using general exception handling during development
  - **Better Error Visibility**: Catches all possible errors to help identify issues during testing
  - **Development Friendly**: Easier to debug unexpected API responses or network issues
  - **Files Modified**: `custom_components/econet300/api.py`

### v1.1.3 Implementation Details

- **NUMBER_MAP**: Added mixer temperature setpoints 1287-1292
- **Translation Files**: Updated strings.json, en.json, and pl.json with mixer setpoint translations
- **Entity Creation Logic**: Existing logic automatically handles null values (mixers that don't exist)
- **GitHub Actions**: Added CI workflow with translation checks, tests, and linting

## [v1.1.2] - 2025-01-XX

### v1.1.2 Critical Fixes

- **Temperature Control API Endpoint**: Fixed incorrect API endpoint for temperature setpoints
  - **Problem**: Integration was using `/econet/rmNewParam?newParamIndex={param}` which doesn't work
  - **Solution**: Changed to `/econet/rmCurrNewParam?newParamKey={param}` which is the correct endpoint
  - **Impact**: Boiler temperature setpoints, hot water setpoints, and mixer temperature controls now work correctly
  - **Files Modified**: `custom_components/econet300/api.py`
  - **Technical Details**: Updated `set_param()` method to use correct endpoint format for NUMBER_MAP parameters

### v1.1.2 Implementation Details

- **API Endpoint**: Changed from `rmNewParam` to `rmCurrNewParam` for temperature setpoints
- **Parameter Format**: Changed from `newParamIndex` to `newParamKey` for temperature parameters
- **Affected Parameters**: All temperature setpoints (1280=tempCOSet, 1281=tempCWUSet, 1287-1292=mixerSetTemp1-6)
- **Backward Compatibility**: No breaking changes, only fixes non-working functionality

## Version History Summary

### Key Versions

- **v0.3.3** - Stable version by @pblxpt (original developer)
- **v1.0.0** - Development version with enhanced API data retrieval
- **v1.1.1** - Added boiler ON/OFF control switch functionality
- **v1.1.3** - Critical fixes for temperature control and mixer setpoints
- **v1.1.13** - Added comprehensive diagnostics support for troubleshooting
- **v1.2.0** - Dynamic entity system, mixer support, parameter locking
- **v1.2.1** - Fuel consumption tracking, legacy device support
- **v1.2.2** - Custom Entity Selector, fuel sensor fixes
- **v1.2.3** - Alarm monitoring, schedule sensors, ecoMAX360i sensors, API throttling
