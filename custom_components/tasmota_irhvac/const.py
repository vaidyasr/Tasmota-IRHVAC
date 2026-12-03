DOMAIN = "tasmota_irhvac"

# Step 1: MQTT, Protocol & Sensors
CONF_COMMAND_TOPIC = "command_topic"
CONF_STATE_TOPIC = "state_topic"
CONF_STATE_TOPIC_2 = "state_topic_2"
CONF_AVAILABILITY_TOPIC = "availability_topic"
CONF_TEMP_SENSOR = "temperature_sensor"
CONF_HUMIDITY_SENSOR = "humidity_sensor"
CONF_POWER_SENSOR = "power_sensor"
CONF_VENDOR = "vendor"
CONF_PROTOCOL = "protocol"
CONF_HVAC_MODEL = "hvac_model"
CONF_CELSIUS_MODE = "celsius_mode"
CONF_MQTT_DELAY = "mqtt_delay"

# Step 2: Temperatures, Modes & Fan/Swing Lists
CONF_MIN_TEMP = "min_temp"
CONF_MAX_TEMP = "max_temp"
CONF_TARGET_TEMP = "target_temp"
CONF_INITIAL_OPERATION_MODE = "initial_operation_mode"
CONF_AWAY_TEMP = "away_temp"
CONF_PRECISION = "precision"
CONF_MODES = "supported_modes"
CONF_FAN_MODES = "supported_fan_speeds"
CONF_SWING_MODES = "supported_swing_list"
CONF_DEFAULT_SWINGV = "default_swingv"
CONF_DEFAULT_SWINGH = "default_swingh"

# Step 3: Default Feature Flags, Toggles & Special Behaviors
CONF_DEFAULT_QUIET = "default_quiet_mode"
CONF_DEFAULT_TURBO = "default_turbo_mode"
CONF_DEFAULT_ECONO = "default_econo_mode"
CONF_DEFAULT_LIGHT = "default_light_mode"
CONF_DEFAULT_FILTER = "default_filter_mode"
CONF_DEFAULT_CLEAN = "default_clean_mode"
CONF_DEFAULT_BEEP = "default_beep_mode"
CONF_DEFAULT_SLEEP = "default_sleep_mode"
CONF_KEEP_MODE = "keep_mode_when_off"
CONF_TOGGLE_LIST = "toggle_list"
CONF_IGNORE_OFF_TEMP = "ignore_off_temp"
CONF_SPECIAL_MODE = "special_mode"

# Defaults
DEFAULT_MIN_TEMP = 16
DEFAULT_MAX_TEMP = 32
DEFAULT_TARGET_TEMP = 26
DEFAULT_AWAY_TEMP = 24
DEFAULT_PRECISION = 1.0
DEFAULT_MQTT_DELAY = 0.0

AVAILABLE_MODES = [
    "off",
    "auto",
    "cool",
    "heat",
    "dry",
    "fan_only",
    "auto_fan_only",
    "fan_only_auto",
]

AVAILABLE_FAN_MODES = [
    "auto",
    "min",
    "low",
    "medium",
    "high",
    "max",
    "auto_max",
    "max_high",
    "middle",
    "focus",
    "diffuse",
    "top",
    "on",
    "off",
]

AVAILABLE_SWING_MODES = [
    "off",
    "vertical",
    "horizontal",
    "both",
]

SPECIAL_MODE_OPTIONS = [
    "",
    "auto",
    "cool",
    "dry",
    "fan_only",
    "heat",
    "off",
]

ON_OFF_OPTIONS = ["Off", "On"]

AVAILABLE_TOGGLES = [
    "Beep",
    "Clean",
    "Econo",
    "Filter",
    "Light",
    "Quiet",
    "Sleep",
    "SwingH",
    "SwingV",
    "Turbo",
]
