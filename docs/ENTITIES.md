# Entity Reference

Complete reference for all entities provided by the ecoNET300 Home Assistant Integration.

## Overview

| Type           | Count | Description                       |
| -------------- | ----- | --------------------------------- |
| Sensors        | 50+   | Temperature, status, system info  |
| Binary Sensors | 25+   | Pumps, fans, connections, alarms  |
| Events         | 1     | Boiler alarm triggered / cleared  |
| Water Heater   | 1     | DHW on ecoMAX360i                 |
| Buttons        | 1     | DHW boost on ecoMAX360i           |
| Switches       | 1     | Boiler ON/OFF control             |
| Select         | 1     | Heater mode (Winter/Summer/Auto)  |
| Number         | 15+   | Temperature setpoints             |

---

## Switches

The integration provides a boiler control switch that allows you to turn the boiler ON and OFF directly from Home Assistant.

| Entity Key       | Description                  | Control                    | State Detection  |
| ---------------- | ---------------------------- | -------------------------- | ---------------- |
| `boiler_control` | Boiler ON/OFF control switch | `BOILER_CONTROL` parameter | `mode` parameter |

**Features:**

- **Direct Control**: Turn boiler ON/OFF with a simple switch
- **State Synchronization**: Switch state reflects actual boiler operation mode
- **API Integration**: Uses the ecoNET-300's native `BOILER_CONTROL` parameter
- **Real-time Updates**: Switch state updates based on current boiler mode

---

## Select Entities

The integration provides a heater mode selector that allows you to control the boiler operation mode directly from Home Assistant.

| Entity Key    | Description                    | Options              | API Parameter |
| ------------- | ------------------------------ | -------------------- | ------------- |
| `heater_mode` | Heater operation mode selector | Winter, Summer, Auto | Parameter 55  |

**Features:**

- **Winter Mode**: Full heating operation for cold weather
- **Summer Mode**: Hot water only operation for warm weather
- **Auto Mode**: Automatic mode selection based on conditions
- **Real-time Sync**: Mode selection reflects actual boiler operation
- **API Integration**: Uses ecoNET-300's native parameter 55

---

## Sensors

These sensors are retrieved from the `../econet/regParams` and `../econet/sysParams` endpoints.

### Boiler and Heating

| Entity Key      | Description                | Endpoint              |
| --------------- | -------------------------- | --------------------- |
| `boilerPower`   | Boiler output              | `../econet/regParams` |
| `boilerPowerKW` | Boiler power               | `../econet/regParams` |
| `tempCO`        | Heating temperature        | `../econet/regParams` |
| `tempCOSet`     | Heating target temperature | `../econet/regParams` |
| `tempBack`      | Return temperature         | `../econet/regParams` |
| `statusCO`      | Central heating status     | `../econet/regParams` |

### Hot Water (CWU)

| Entity Key   | Description                  | Endpoint              |
| ------------ | ---------------------------- | --------------------- |
| `tempCWU`    | Water heater temperature     | `../econet/regParams` |
| `tempCWUSet` | Water heater set temperature | `../econet/regParams` |
| `statusCWU`  | Water heater status          | `../econet/regParams` |

### Water Heater and DHW Boost (ecoMAX360i)

On ecoMAX360i heat-pump controllers the integration creates a native water heater
entity combining the controller's own DHW data, plus a momentary boost button.

| Entity      | Platform       | Description                                              |
| ----------- | -------------- | -------------------------------------------------------- |
| `DHW`       | `water_heater` | Cylinder temperature, target and mode (params 103, 119)  |
| `DHW boost` | `button`       | One-shot DHW loading (`HDWStartOneLoading`, param 115)   |

Both entities are created only when the controller reports an ecoMAX360i with
the `gm3_pomp` protocol and writable DHW setpoint metadata. Other controllers
keep `tempCWU` and `tempCWUSet`. On ecoMAX360i the generic editParams entities
for parameters 103, 115 and 119 are disabled by default, because the water
heater and the boost button control the same parameters. Entities that already
exist stay enabled, so automations that use them keep working.

Writes are checked against the controller's own `min`/`max` before they are
sent. The new target or mode stays on the entity until the controller confirms
it.

### Temperature Sensors

| Entity Key           | Description              | Endpoint              |
| -------------------- | ------------------------ | --------------------- |
| `tempFeeder`         | Feeder temperature       | `../econet/regParams` |
| `tempFlueGas`        | Flue gas temperature     | `../econet/regParams` |
| `tempExternalSensor` | Outside temperature      | `../econet/regParams` |
| `tempLowerBuffer`    | Lower buffer temperature | `../econet/regParams` |
| `tempUpperBuffer`    | Upper buffer temperature | `../econet/regParams` |

### Mixer Temperatures

| Entity Key   | Description         | Endpoint              |
| ------------ | ------------------- | --------------------- |
| `mixerTemp1` | Mixer 1 temperature | `../econet/regParams` |
| `mixerTemp2` | Mixer 2 temperature | `../econet/regParams` |
| `mixerTemp3` | Mixer 3 temperature | `../econet/regParams` |
| `mixerTemp4` | Mixer 4 temperature | `../econet/regParams` |
| `mixerTemp5` | Mixer 5 temperature | `../econet/regParams` |
| `mixerTemp6` | Mixer 6 temperature | `../econet/regParams` |

### System Status

| Entity Key   | Description | Endpoint              |
| ------------ | ----------- | --------------------- |
| `mode`       | Boiler mode | `../econet/regParams` |
| `fanPower`   | Fan power   | `../econet/regParams` |
| `thermostat` | Thermostat  | `../econet/regParams` |

`mode` uses the official ecoNET `Mode{}` table (`SENSOR_STATUS_CO_MAPPING`), shared with `statusCO` and `transmission`.

### Fuel and Consumption

| Entity Key   | Description      | Endpoint              |
| ------------ | ---------------- | --------------------- |
| `fuelLevel`  | Fuel level       | `../econet/regParams` |
| `fuelConsum` | Fuel consumption | `../econet/regParams` |
| `fuelStream` | Fuel stream      | `../econet/regParams` |

### ecoMAX360i heat pump

Read-only values from `editParams.informationParams` (not `regParams`).

| Entity Key                    | Description                                         | Endpoint                       | Unit | State class        |
| ----------------------------- | --------------------------------------------------- | ------------------------------ | ---- | ------------------ |
| `PeriodicEnergyConsumption`   | Periodic electrical energy (resettable on the unit) | `informationParams` 204        | Wh   | `total_increasing` |
| `ElectricalEnergyDHW`         | Electrical energy used for hot water (H2 units)     | `informationParams` 191        | kWh  | `total_increasing` |
| `ElectricalEnergyHeating`     | Electrical energy used for heating (H2 units)       | `informationParams` 192        | kWh  | `total_increasing` |
| `HeatEnergyDHW`               | Heat delivered to hot water (H2 units)              | `informationParams` 194        | kWh  | `total_increasing` |
| `HeatEnergyHeating`           | Heat delivered to heating (H2 units)                | `informationParams` 195        | kWh  | `total_increasing` |

The slot numbers depend on the heat pump unit behind the controller (`informationParams` 186). With
an H4.0.0 unit, electrical power is 211, thermal power 212, COP/SCOP 221/222 and flow 231. With an
H2.0.0 unit they are 201, 202, 204/205 and 211, and there is no `PeriodicEnergyConsumption`. The fan
speed is 22 on both, but 35 on an H3.0.0 unit (reported in `informationParams` 156). The integration
picks the slot whose unit index matches (kW = 7, fan speed = 12, L/min = 30, energy counter = 11).

An H3.0.0 unit has no electrical power in `informationParams`. There, `ElectricalPower` comes from
`tilesParams` in `regParams`: the kW tile right after the energy counter tile. Tiles have no
parameter IDs, so the sensor is only created when there is exactly one energy counter tile.

### Electric and Induction Boilers

Energy counters that electric boilers (for example PEREKO Pi) send in `regParams`. Both work in the
**Energy Dashboard** (Settings → Dashboards → Energy → add the sensor as a consumer).

| Entity Key       | Description                                 | Endpoint              | Unit | State class        |
| ---------------- | ------------------------------------------- | --------------------- | ---- | ------------------ |
| `totalEnergy`    | Energy consumption (total)                  | `../econet/regParams` | kWh  | `total_increasing` |
| `periodicEnergy` | Energy consumption (period, resettable)     | `../econet/regParams` | kWh  | `total_increasing` |

`TempWthr` (weather temperature) shows **unknown** when the controller reports `999`, which means the
outdoor sensor is not connected.

### ecoSTER Room Thermostats

Created on the **ecoSTER N** device only for slots with a connected panel, that is
when `ecosterTempN` has a value. The controller also reports empty slots (null
temperature, mode `255`); they get no entities and no device.

| Entity Key        | Description                       | Endpoint              |
| ----------------- | --------------------------------- | --------------------- |
| `ecosterTemp1`    | Room temperature 1                | `../econet/regParams` |
| `ecosterTemp2`    | Room temperature 2                | `../econet/regParams` |
| `ecosterTemp3`    | Room temperature 3                | `../econet/regParams` |
| `ecosterTemp4`    | Room temperature 4                | `../econet/regParams` |
| `ecosterTemp5`    | Room temperature 5                | `../econet/regParams` |
| `ecosterTemp6`    | Room temperature 6                | `../econet/regParams` |
| `ecosterTemp7`    | Room temperature 7                | `../econet/regParams` |
| `ecosterTemp8`    | Room temperature 8                | `../econet/regParams` |
| `ecosterMode1`    | Room thermostat 1 mode            | `../econet/regParams` |
| `ecosterMode2`    | Room thermostat 2 mode            | `../econet/regParams` |
| `ecosterMode3`    | Room thermostat 3 mode            | `../econet/regParams` |
| `ecosterMode4`    | Room thermostat 4 mode            | `../econet/regParams` |
| `ecosterMode5`    | Room thermostat 5 mode            | `../econet/regParams` |
| `ecosterMode6`    | Room thermostat 6 mode            | `../econet/regParams` |
| `ecosterMode7`    | Room thermostat 7 mode            | `../econet/regParams` |
| `ecosterMode8`    | Room thermostat 8 mode            | `../econet/regParams` |
| `ecosterSetTemp1` | Room thermostat 1 active setpoint | `../econet/regParams` |
| `ecosterSetTemp2` | Room thermostat 2 active setpoint | `../econet/regParams` |
| `ecosterSetTemp3` | Room thermostat 3 active setpoint | `../econet/regParams` |
| `ecosterSetTemp4` | Room thermostat 4 active setpoint | `../econet/regParams` |
| `ecosterSetTemp5` | Room thermostat 5 active setpoint | `../econet/regParams` |
| `ecosterSetTemp6` | Room thermostat 6 active setpoint | `../econet/regParams` |
| `ecosterSetTemp7` | Room thermostat 7 active setpoint | `../econet/regParams` |
| `ecosterSetTemp8` | Room thermostat 8 active setpoint | `../econet/regParams` |

The active setpoint is read-only and follows the ecoSTER mode (day, night, party,
holiday, antifreeze). To change it, use the editable setpoints under
[ecoSTER Room Thermostat Setpoints](#ecoster-room-thermostat-setpoints).

### ecoMAX860D1-H Air Valves

| Entity key | Description | Endpoint | Unit |
| --- | --- | --- | --- |
| `primary_air_valve` | Primary air valve (PAV) opening | `/econet/regParamsData`, ID `132` | % |
| `secondary_air_valve` | Secondary air valve (SAV) opening | `/econet/regParamsData`, ID `133` | % |

### Lambda Sensor Module

| Entity Key     | Description   | Endpoint              |
| -------------- | ------------- | --------------------- |
| `lambdaStatus` | Lambda status | `../econet/regParams` |
| `lambdaSet`    | Lambda set    | `../econet/regParams` |
| `lambdaLevel`  | Lambda level  | `../econet/regParams` |

### ecoSOL 500 Solar System

| Entity Key        | Description                               | Endpoint              |
| ----------------- | ----------------------------------------- | --------------------- |
| `T1`              | Collector Temperature                     | `../econet/regParams` |
| `T2`              | Tank Temperature                          | `../econet/regParams` |
| `T3`              | Tank Temperature                          | `../econet/regParams` |
| `T4`              | Return Temperature                        | `../econet/regParams` |
| `T5`              | Collector Temperature - Power Measurement | `../econet/regParams` |
| `T6`              | Temperature Sensor                        | `../econet/regParams` |
| `TzCWU`           | Hot Water Temperature                     | `../econet/regParams` |
| `P1`              | Pump 1 Status                             | `../econet/regParams` |
| `P2`              | Pump 2 Status                             | `../econet/regParams` |
| `H`               | Output Status                             | `../econet/regParams` |
| `Uzysk_ca_kowity` | Total Heat Output                         | `../econet/regParams` |

### System Information

| Entity Key             | Description            | Endpoint              |
| ---------------------- | ---------------------- | --------------------- |
| `quality`              | Signal quality         | `../econet/sysParams` |
| `signal`               | Signal strength        | `../econet/sysParams` |
| `softVer`              | Module ecoNET version  | `../econet/sysParams` |
| `controllerID`         | Controller name        | `../econet/sysParams` |
| `moduleASoftVer`       | Module A version       | `../econet/sysParams` |
| `moduleBSoftVer`       | Module B version       | `../econet/sysParams` |
| `moduleCSoftVer`       | Module C version       | `../econet/sysParams` |
| `moduleLambdaSoftVer`  | Module Lambda version  | `../econet/sysParams` |
| `modulePanelSoftVer`   | Module Panel version   | `../econet/sysParams` |
| `moduleEcoSTERSoftVer` | Module ecoSTER version | `../econet/sysParams` |
| `transmission`         | Transmission           | `../econet/regParams` |

---

## Binary Sensors

> **Connected vs. running convention.** In the ecoNET protocol many components
> expose a pair of boolean keys: a base key (e.g. `pumpCO`, `fan`, `blowFan1`)
> meaning the component is *connected/present*, and a `*Works`/`*Active`
> counterpart (e.g. `pumpCOWorks`, `fanWorks`, `blowFan1Active`) meaning it is
> *running right now*. The integration only exposes the running-state key as a
> `RUNNING` binary sensor; the base "connected" boolean is filtered out of the
> sensor sweep to avoid duplicated entities.

### Pump Status

| Entity Key             | Description                  | Endpoint              |
| ---------------------- | ---------------------------- | --------------------- |
| `pumpCOWorks`          | Central heating pump working | `../econet/regParams` |
| `pumpCWUWorks`         | Hot water pump working       | `../econet/regParams` |
| `pumpSolarWorks`       | Solar pump working           | `../econet/regParams` |
| `pumpCirculationWorks` | Circulation pump working     | `../econet/regParams` |
| `pumpFireplaceWorks`   | Fireplace pump working       | `../econet/regParams` |

### Fan Status

| Entity Key         | Description  | Endpoint              |
| ------------------ | ------------ | --------------------- |
| `fanWorks`         | Fan working  | `../econet/regParams` |
| `fan2ExhaustWorks` | Exhaust fan  | `../econet/regParams` |
| `blowFan1Active`   | Blower fan 1 | `../econet/regParams` |
| `blowFan2Active`   | Blower fan 2 | `../econet/regParams` |

### Feeders and Outputs

| Entity Key               | Description       | Endpoint              |
| ------------------------ | ----------------- | --------------------- |
| `feederOuterWorks`       | Outer feeder      | `../econet/regParams` |
| `feeder2AdditionalWorks` | Additional feeder | `../econet/regParams` |
| `outerBoilerWorks`       | Outer boiler      | `../econet/regParams` |
| `alarmOutputWorks`       | Alarm output      | `../econet/regParams` |

### System Components

| Entity Key     | Description      | Endpoint              |
| -------------- | ---------------- | --------------------- |
| `lighterWorks` | Lighter working  | `../econet/regParams` |
| `feederWorks`  | Feeder working   | `../econet/regParams` |
| `thermostat`   | Thermostat       | `../econet/regParams` |
| `statusCWU`    | Hot water status | `../econet/regParams` |

### Network and Communication

Created on every controller that reports the key. ecoSOL controllers get only
these binary sensors from the controller.

| Entity Key            | Description                 | Endpoint              |
| --------------------- | --------------------------- | --------------------- |
| `mainSrv`             | Econet24.com server         | `../econet/sysParams` |
| `wifi`                | Wi-Fi connection            | `../econet/sysParams` |
| `lan`                 | LAN connection              | `../econet/sysParams` |
| `fuelConsumptionCalc` | Fuel consumption calculator | `../econet/sysParams` |
| `ecosrvHttps`         | ecoNET server HTTPS         | `../econet/sysParams` |

### ecoMAX850R2-X Specific

| Entity Key         | Description        | Endpoint              |
| ------------------ | ------------------ | --------------------- |
| `contactGZC`       | GZC contact        | `../econet/regParams` |
| `contactGZCActive` | GZC contact active | `../econet/regParams` |

### ecoSTER Room Thermostats

Created only for slots with a connected panel, like the
[ecoSTER sensors](#ecoster-room-thermostats).

| Entity Key         | Description                    | Endpoint              |
| ------------------ | ------------------------------ | --------------------- |
| `ecosterContacts1` | Room thermostat 1 contacts     | `../econet/regParams` |
| `ecosterContacts2` | Room thermostat 2 contacts     | `../econet/regParams` |
| `ecosterContacts3` | Room thermostat 3 contacts     | `../econet/regParams` |
| `ecosterContacts4` | Room thermostat 4 contacts     | `../econet/regParams` |
| `ecosterContacts5` | Room thermostat 5 contacts     | `../econet/regParams` |
| `ecosterContacts6` | Room thermostat 6 contacts     | `../econet/regParams` |
| `ecosterContacts7` | Room thermostat 7 contacts     | `../econet/regParams` |
| `ecosterContacts8` | Room thermostat 8 contacts     | `../econet/regParams` |
| `ecosterDaySched1` | Room thermostat 1 day schedule | `../econet/regParams` |
| `ecosterDaySched2` | Room thermostat 2 day schedule | `../econet/regParams` |
| `ecosterDaySched3` | Room thermostat 3 day schedule | `../econet/regParams` |
| `ecosterDaySched4` | Room thermostat 4 day schedule | `../econet/regParams` |
| `ecosterDaySched5` | Room thermostat 5 day schedule | `../econet/regParams` |
| `ecosterDaySched6` | Room thermostat 6 day schedule | `../econet/regParams` |
| `ecosterDaySched7` | Room thermostat 7 day schedule | `../econet/regParams` |
| `ecosterDaySched8` | Room thermostat 8 day schedule | `../econet/regParams` |

---

## Number Entities

### Temperature Setpoints

| Entity Key   | Description                    | Endpoint              |
| ------------ | ------------------------------ | --------------------- |
| `tempCOSet`  | Boiler temperature setpoint    | `../econet/regParams` |
| `tempCWUSet` | Hot water temperature setpoint | `../econet/regParams` |

On legacy `em` ecoMAX controllers without RM/`mergedData` support (for example
**ecoMAXX800R3** and **ecoMAX850P-R**), the writable temperature setpoints are
read from `../econet/editParams` and written through
`../econet/newParam?newParamName=...`. Only temperature setpoints are exposed:

| editParams key   | Entity                         | Write endpoint                                |
| ---------------- | ------------------------------ | --------------------------------------------- |
| `CO_TEMP_SET`    | Boiler temperature setpoint    | `../econet/newParam?newParamName=CO_TEMP_SET` |
| `CWU_SET_TEMP`   | Hot water temperature setpoint | `../econet/newParam?newParamName=CWU_SET_TEMP` |
| `MIX_SET_TEMP_N` | Mixer N temperature setpoint   | `../econet/newParam?newParamName=MIX_SET_TEMP_N` |

The read-only `tempCOSet` / `tempCWUSet` sensors remain available. Mixer
setpoints keep their existing **Mixer N** device but use the same named
`newParam` write when the controller does not support `rmCurrNewParam`.
Controllers with RM keep using `rmCurrNewParam`; they only read `editParams`
when an ecoSTER panel provides `STER_*` setpoints. If the startup RM probe is
inconclusive, the integration retries it, keeps trying the RM path, and reloads
once the probe resolves so the entity set matches the controller.

### Mixer Temperature Setpoints

| Entity Key      | Description                | Endpoint              |
| --------------- | -------------------------- | --------------------- |
| `mixerSetTemp1` | Mixer 1 target temperature | `../econet/regParams` |
| `mixerSetTemp2` | Mixer 2 target temperature | `../econet/regParams` |
| `mixerSetTemp3` | Mixer 3 target temperature | `../econet/regParams` |
| `mixerSetTemp4` | Mixer 4 target temperature | `../econet/regParams` |
| `mixerSetTemp5` | Mixer 5 target temperature | `../econet/regParams` |
| `mixerSetTemp6` | Mixer 6 target temperature | `../econet/regParams` |

### ecoSTER Room Thermostat Setpoints

Created on the **ecoSTER N** device (N = 1-8) for every connected panel when the
controller reports `moduleEcoSTERSoftVer` and `editParams` contains the parameter.
Values and limits (10-35 °C, 0.1 °C step) come from `editParams`; writes use
`../econet/newParam?newParamName=STER_TEMP_DAY_N&newParamValue=22.5`.
After a change from Home Assistant the entity keeps the new value, and `editParams`
is read again 30 seconds later to confirm it: the controller needs up to about
20 seconds to apply a write.

| Entity Key               | Description                           | Default  | Endpoint               |
| ------------------------ | ------------------------------------- | -------- | ---------------------- |
| `STER_TEMP_DAY_N`        | Room thermostat N day setpoint        | Enabled  | `../econet/editParams` |
| `STER_TEMP_NIGHT_N`      | Room thermostat N night setpoint      | Enabled  | `../econet/editParams` |
| `STER_TEMP_SET_PARTY_N`  | Room thermostat N party setpoint      | Disabled | `../econet/editParams` |
| `STER_TEMP_SET_SUMMER_N` | Room thermostat N holiday setpoint    | Disabled | `../econet/editParams` |
| `STER_TEMP_ANTIFREEZ_N`  | Room thermostat N antifreeze setpoint | Disabled | `../econet/editParams` |

Which setpoint is in use depends on the ecoSTER mode (`ecosterModeN`); the value in
use is shown by the read-only `ecosterSetTempN` sensor.

Not every ecoNET module has the `editParams` endpoint. Until it answers for the
first time, the integration sends one short request at startup and retries after
1, 3, 9 and 27 minutes. If all five attempts fail, `editParams` is not requested
again until the integration is reloaded. If a retry succeeds, the setpoints are
added without a restart.

---

## Alarm and Event Entities (v1.2.3+)

| Entity Key     | Platform      | Description                                  | Category   |
| -------------- | ------------- | -------------------------------------------- | ---------- |
| `last_alarm`   | Sensor        | Most recent alarm description                | Diagnostic |
| `alarm_count`  | Sensor        | Total number of alarms (recent 5 in attrs)   | Diagnostic |
| `alarm_active` | Binary Sensor | ON when any alarm is currently active        | Diagnostic |
| `boiler_alarm` | Event         | Fires `alarm_triggered` / `alarm_cleared`    | Diagnostic |

**Full documentation, attributes, and automation examples:**
**[Alarms & Events Guide](ALARMS_AND_EVENTS.md)**

---

## Dynamic Entities (v1.2.0+)

Starting with v1.2.0, the integration also creates dynamic entities from the `mergedData` API endpoint. These include:

- **165+ parameters** from the boiler's remote menu
- **Automatic entity type detection** (Number, Switch, Select, Sensor)
- **Category-based grouping** (CONFIG entities disabled by default)
- **Parameter locking** support with lock icons

For more information about dynamic entities, see [DYNAMIC_ENTITY_VALIDATION.md](DYNAMIC_ENTITY_VALIDATION.md).
