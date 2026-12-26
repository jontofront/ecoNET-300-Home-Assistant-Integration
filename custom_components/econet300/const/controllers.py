"""Device-specific sensor and binary-sensor key sets and their controller -> key-set mappings."""

from .core import COMPONENT_LAMBDA, SENSOR_FUEL_STREAM

# =============================================================================
# DEVICE-SPECIFIC SENSOR MAPPINGS
# =============================================================================
# ecoMAX360i specific sensors (regParams ``curr`` + common sysParams diagnostics)
ECOMAX360I_SENSORS = {
    "PS",
    "Circuit2thermostatTemp",
    "TempClutch",
    "Circuit3thermostatTemp",
    "Circuit4thermostatTemp",
    "Circuit5thermostatTemp",
    "Circuit6thermostatTemp",
    "Circuit7thermostatTemp",
    "TempWthr",
    "TempCircuit2",
    "TempCircuit3",
    "TempCircuit4",
    "TempCircuit5",
    "TempCircuit6",
    "TempCircuit7",
    "TempBuforUp",
    "TempCWU",
    "TempBuforDown",
    "heatingUpperTemp",
    "Circuit1thermostat",
    "heating_work_state_pump4",
    # 3-way valve and demand sensors
    "flapValveStates",
    "HeatDemanded",
    "WaterPumpRunning",
    # Heat pump (Axen) sensors
    "AxenOutdoorTemp",
    "AxenOutgoingTemp",
    "AxenReturnTemp",
    "AxenCompressorFreq",
    "AxenUpperPump",
    "AxenWorkState",
    "HeatSourceCalcPresetTemp",
    # Heat pump compressor temperatures
    "afterCompressorTemp",
    "beforeCompressorTemp",
    "exhaustGasTemp",
    "outdoorTemp",
    # Heat pump status sensors
    "HPStatusWorkMode",
    "HPStatusPresetTemp",
    "HPStatusControl",
    # SSA (weather compensation) sensors
    "ssaState",
    "ssaCorr",
    "ssaPrevTemp",
    # Circuit comfort/eco temperature setpoints (read-only from regParams)
    "Circuit1ComfortTemp",
    "Circuit1EcoTemp",
    "BufferTargetTemp",
    "Circuit2ComfortTemp",
    "Circuit2EcoTemp",
    "Circuit3ComfortTemp",
    "Circuit3EcoTemp",
    "Circuit4ComfortTemp",
    "Circuit4EcoTemp",
    "Circuit5ComfortTemp",
    "Circuit5EcoTemp",
    "Circuit6ComfortTemp",
    "Circuit6EcoTemp",
    "Circuit7ComfortTemp",
    "Circuit7EcoTemp",
    # Phoenix / extended heat-pump sensors (decomposed from sensor.py EXTRA_SENSORS)
    "BuforCalcSetTemp",
    "Circuit1CalcTemp",
    "Circuit2CalcTemp",
    "Circuit4CalcTemp",
    "Circuit5CalcTemp",
    "Circuit6CalcTemp",
    "Circuit7CalcTemp",
    "HDWsetpointcalculate",
    "CoolingPower",
    "HeatingPower",
    "ElectricPower",
    "currentFlow",
    "HPStatusBuffHeatStat",
    "HPStatusCircPStat0",
    "HPStatusCircPStat1",
    "HPStatusCircPStat2",
    "HPStatusCircPStat3",
    "HPStatusCircPStat4",
    "HPStatusCircPStat5",
    "HPStatusCircPStat6",
    "HPStatusFlowHeatStat",
    "HPStatusHdwHeatStat",
    "HPStatusUhsStat",
    "HP_work_state_set_pump2",
    "HP_work_state_set_pump3",
    "HP_work_state_set_pump4",
    "HP_work_state_set_pump5",
    "PHNXcoil_temp",
    "PHNXdischarge_temp",
    "PHNXinletTemp",
    "PHNXinletTemp_pump",
    "PHNXinletTemp_pump2",
    "PHNXinletTemp_pump3",
    "PHNXinletTemp_pump5",
    "PHNXoutletTemp",
    "PHNXoutletTemp_pump2",
    "PHNXoutletTemp_pump3",
    "PHNXoutletTemp_pump4",
    "PHNXoutletTemp_pump5",
    "PHNXreg2045",
    "PHNXreg2046",
    "PHNXreg2071",
    "PHNXreg2074",
    "PHNXsuctionTemp",
    # informationParams sensors (from editParams endpoint)
    "TargetFlowTemp",
    "ActualFlowTemp",
    "ActualReturnTemp",
    "FanSpeed",
    "HeatPumpAmbient",
    "ActualDHWTemp",
    "Circuit1DesiredLWT",
    "ElectricalPower",
    "ThermalPower",
    "COP",
    "SCOP",
    "FlowRate",
    "PeriodicEnergyConsumption",
    "ElectricalEnergyDHW",
    "ElectricalEnergyHeating",
    "HeatEnergyDHW",
    "HeatEnergyHeating",
    # editParams.data sensors
    "AXENREGISTER64",
    "AXENREGISTER65",
    # sysParams diagnostics (same as DEFAULT_SENSORS subset)
    "controllerID",
    "moduleASoftVer",
    "moduleBSoftVer",
    "moduleCSoftVer",
    "moduleLambdaSoftVer",
    "modulePanelSoftVer",
    "moduleEcoSTERSoftVer",
    "protocolType",
    "quality",
    "routerType",
    "signal",
    "softVer",
}

# informationParams: sensor key -> parameter ID in editParams.informationParams
# These are read-only heat pump / status sensors for ecoMAX360i.
INFORMATION_PARAMS_SENSOR_MAP: dict[str, str] = {
    "TargetFlowTemp": "12",
    "ActualFlowTemp": "14",
    "ActualReturnTemp": "15",
    "FanSpeed": "22",
    "HeatPumpAmbient": "23",
    "HeatDemanded": "26",
    "ActualDHWTemp": "61",
    "Circuit1DesiredLWT": "93",
    "ElectricalPower": "211",
    "ThermalPower": "212",
    "COP": "221",
    "SCOP": "222",
    "FlowRate": "231",
    # Cumulative electrical energy, reported in Wh (unit index 11).
    # Resettable on the controller via the EreaseEnergy parameter, hence
    # TOTAL_INCREASING rather than TOTAL.
    "PeriodicEnergyConsumption": "204",
}

# The informationParams numbering is not the same on every ecoMAX360i: it depends on the
# heat pump unit behind the controller (informationParams 186). Seen so far:
#   H4.0.0: 211 electrical kW, 212 thermal kW, 221/222 COP/SCOP, 231 flow L/min,
#           203/204 energy counters (unit index 11)
#   H2.0.0: 201 electrical kW, 202 thermal kW, 204/205 COP/SCOP, 211 flow L/min,
#           191/192 electrical energy for DHW/heating (unit index 11),
#           194/195 heat delivered to DHW/heating (unit index 7);
#           221/222 are on/off states there and 204 is the COP.
#   H3.0.0 (reported in informationParams 156): 22 is a temperature and the fan speed
#           is 35 (unit index 12, as 22 on H2.0.0 and H4.0.0).
# A slot is therefore only used when its unit index is the expected one and it is not an
# enumerated value (third field 1), trying the IDs in INFORMATION_PARAMS_SENSOR_MAP first
# and then these alternatives.
INFORMATION_PARAMS_ALTERNATE_IDS: dict[str, tuple[str, ...]] = {
    "FanSpeed": ("35",),
    "ElectricalPower": ("201",),
    "ThermalPower": ("202",),
    "COP": ("204",),
    "SCOP": ("205",),
    "FlowRate": ("211",),
    # H2.0.0 energy counters (no equivalent found on H4.0.0 yet)
    "ElectricalEnergyDHW": ("191",),
    "ElectricalEnergyHeating": ("192",),
    "HeatEnergyDHW": ("194",),
    "HeatEnergyHeating": ("195",),
}

# Unit index (value[1][0][1]) each informationParams sensor must carry. Keys not listed
# here are used from their INFORMATION_PARAMS_SENSOR_MAP slot without a check.
INFORMATION_PARAMS_EXPECTED_UNIT: dict[str, int] = {
    "FanSpeed": 12,
    "ElectricalPower": 7,
    "ThermalPower": 7,
    "COP": 0,
    "SCOP": 0,
    "FlowRate": 30,
    "PeriodicEnergyConsumption": 11,
    "ElectricalEnergyDHW": 11,
    "ElectricalEnergyHeating": 11,
    "HeatEnergyDHW": 7,
    "HeatEnergyHeating": 7,
}

# editParams.data: sensor key -> parameter ID in editParams["data"]
# These are read-only Axen register sensors for ecoMAX360i.
EDIT_PARAMS_DATA_SENSOR_MAP: dict[str, str] = {
    "AXENREGISTER64": "1211",
    "AXENREGISTER65": "1212",
}

# regParamsData: air valve sensor key -> parameter ID in regParamsData.
# These IDs hold other values on other controllers (alarms, thermostat
# states), so they are only read on AIR_VALVE_CONTROLLER_ID.
AIR_VALVE_CONTROLLER_ID = "ecoMAX860D1-H"
AIR_VALVE_SENSOR_MAP: dict[str, str] = {
    "primary_air_valve": "132",
    "secondary_air_valve": "133",
}

# ecoSTER thermostat sensors (if moduleEcoSTERSoftVer is not None)
ECOSTER_SENSORS = {
    # ecoSTER temperature sensors
    "ecoSterTemp1",
    "ecoSterTemp2",
    "ecoSterTemp3",
    "ecoSterTemp4",
    "ecoSterTemp5",
    "ecoSterTemp6",
    "ecoSterTemp7",
    "ecoSterTemp8",
    # ecoSTER setpoint sensors
    "ecoSterSetTemp1",
    "ecoSterSetTemp2",
    "ecoSterSetTemp3",
    "ecoSterSetTemp4",
    "ecoSterSetTemp5",
    "ecoSterSetTemp6",
    "ecoSterSetTemp7",
    "ecoSterSetTemp8",
    # ecoSTER mode sensors
    "ecoSterMode1",
    "ecoSterMode2",
    "ecoSterMode3",
    "ecoSterMode4",
    "ecoSterMode5",
    "ecoSterMode6",
    "ecoSterMode7",
    "ecoSterMode8",
}

# Key prefixes of the ecoSTER sensors; the panel index is appended (ecoSterTemp1).
ECOSTER_SENSOR_KEY_PREFIXES: tuple[str, ...] = (
    "ecoSterMode",
    "ecoSterSetTemp",
    "ecoSterTemp",
)

# Lambda sensor module
LAMBDA_SENSORS = {
    "lambdaStatus",
    "lambdaSet",
    "lambdaLevel",
}

# ecoSOL solar collector sensors (all ecoSOL [n] models with matching regParams)
ECOSOL_SENSORS = {
    # Temperature sensors
    "T1",  # Collector temperature
    "T2",  # Tank temperature
    "T3",  # Tank temperature
    "T4",  # Return temperature
    "T5",  # Collector temperature - power measurement
    "T6",  # Temperature sensor
    "TzCWU",  # Hot water temperature
    # Pump status sensors
    "P1",  # Pump 1 status
    "P2",  # Pump 2 status
    # Output status
    "H",  # Output status
    # Power / energy (regParams; ecoSOL 301 flat JSON uses subset)
    "Moc_chwilowa",  # Instantaneous solar collector power (kW)
    "Uzysk_ca_kowity",  # Cumulative solar heat yield (kWh)
    # Diagnostic sensors
    "ecosrvAddr",
    "quality",
    "signal",
    "softVer",
    "routerType",
    "protocolType",
    "controllerID",
    "ecosrvSoftVer",
}

# Reference-only dict key for SENSOR_MAP_KEY / BINARY_SENSOR_MAP_KEY (not a live controllerID)
ECOSOL_CONTROLLER_MAP_REFERENCE_KEY = "ecoSOL [n]"

# Default sensors for most controllers
DEFAULT_SENSORS = {
    "boilerPower",
    "boilerPowerKW",
    "tempFeeder",
    "fuelLevel",
    "tempCO",
    "tempCOSet",
    "statusCWU",
    "tempCWU",
    "tempCWUSet",
    "tempFlueGas",
    "mode",
    "fanPower",
    "thermostat",
    "tempExternalSensor",
    "tempLowerBuffer",
    "tempUpperBuffer",
    "quality",
    "signal",
    "softVer",
    "controllerID",
    "moduleASoftVer",
    "moduleBSoftVer",
    "moduleCSoftVer",
    "moduleLambdaSoftVer",
    "modulePanelSoftVer",
    "moduleEcoSTERSoftVer",
    # ecoMAX850R2-X specific sensors
    "fuelConsum",
    SENSOR_FUEL_STREAM,
    "tempBack",
    "transmission",
    "statusCO",
    # Diagnostic sensors
    "routerType",
    "protocolType",
}

# Main sensor mapping by controller type
# Sensor platform: is_ecosol_controller() → ECOSOL_SENSORS;
# is_ecomax360i_controller() → ECOMAX360I_SENSORS (see sensor.py); else DEFAULT_SENSORS.
# ecoSter / lambda entries remain reference-only for now.
SENSOR_MAP_KEY = {
    "ecoMAX360i": ECOMAX360I_SENSORS,  # Runtime via is_ecomax360i_controller()
    ECOSOL_CONTROLLER_MAP_REFERENCE_KEY: ECOSOL_SENSORS,  # Reference — runtime uses is_ecosol_controller()
    "ecoSter": ECOSTER_SENSORS,  # Reference only - not used
    COMPONENT_LAMBDA: LAMBDA_SENSORS,  # Reference only - not used
    "_default": DEFAULT_SENSORS,  # Default for non-ecoSOL controllers
}

# =============================================================================
# DEVICE-SPECIFIC BINARY SENSOR MAPPINGS
# =============================================================================
# Default binary sensors for most controllers
DEFAULT_BINARY_SENSORS = {
    "lighterWorks",
    "pumpCOWorks",
    "fanWorks",
    "feederWorks",
    "pumpFireplaceWorks",
    "pumpCWUWorks",
    "mainSrv",
    "wifi",
    "lan",
    "fuelConsumptionCalc",
    "ecosrvHttps",
    # ecoMAX850R2-X specific binary sensors
    "contactGZC",
    "contactGZCActive",
    "pumpCirculationWorks",
    "pumpSolarWorks",
    # Operational (running-now) outputs. The matching base keys (alarmOutput,
    # blowFan1, ...) mean "connected/present" and are filtered out of the plain
    # sensor sweep so they are not duplicated. See docs/ENTITIES.md.
    "alarmOutputWorks",
    "blowFan1Active",
    "blowFan2Active",
    "fan2ExhaustWorks",
    "feeder2AdditionalWorks",
    "feederOuterWorks",
    "outerBoilerWorks",
}

# ecoSTER thermostat binary sensors
ECOSTER_BINARY_SENSORS = {
    # ecoSTER contact sensors
    "ecoSterContacts1",
    "ecoSterContacts2",
    "ecoSterContacts3",
    "ecoSterContacts4",
    "ecoSterContacts5",
    "ecoSterContacts6",
    "ecoSterContacts7",
    "ecoSterContacts8",
    # ecoSTER day schedule sensors
    "ecoSterDaySched1",
    "ecoSterDaySched2",
    "ecoSterDaySched3",
    "ecoSterDaySched4",
    "ecoSterDaySched5",
    "ecoSterDaySched6",
    "ecoSterDaySched7",
    "ecoSterDaySched8",
}

# Key prefixes of the ecoSTER binary sensors; the panel index is appended.
ECOSTER_BINARY_SENSOR_KEY_PREFIXES: tuple[str, ...] = (
    "ecoSterContacts",
    "ecoSterDaySched",
)

# ecoSOL solar collector binary sensors (all ecoSOL [n] models)
ECOSOL_BINARY_SENSORS = {
    "wifi",
    "lan",
    "mainSrv",
    "fuelConsumptionCalc",
    "ecosrvHttps",
}

# Main binary sensor mapping by controller type.
# binary_sensor._controller_binary_sensor_keys() picks the ecoSOL set for
# is_ecosol_controller() and the default set for all other controllers.
BINARY_SENSOR_MAP_KEY = {
    "_default": DEFAULT_BINARY_SENSORS,  # All controllers except ecoSOL
    ECOSOL_CONTROLLER_MAP_REFERENCE_KEY: ECOSOL_BINARY_SENSORS,  # ecoSOL [n] models
    "ecoSter": ECOSTER_BINARY_SENSORS,  # Left out; created on ecoSTER devices
}
