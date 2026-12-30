"""Constants for the GO DAIKIN integration."""

DOMAIN = "godaikin"

# Storage
STORAGE_KEY = "godaikin_mold_proof"
STORAGE_VERSION = 1

# Configuration keys
CONF_MOLD_PROOF_DURATION = "mold_proof_duration"
CONF_MOLD_PROOF_ENABLED = "mold_proof_enabled"
CONF_REGION = "region"
CONF_CLIENT_SECRET = "client_secret"

# GO DAIKIN regional API gateways. All regions share one Cognito user pool, so
# the region only selects which API Gateway the integration talks to. The host
# IDs come from the official app's BuildConfig (API_URL / SG_API_URL /
# INT_API_URL). Keys are stored in the config entry; keep them stable.
REGION_GATEWAYS = {
    "international": "jm41kogy2b",  # DIN server (Indonesia and other countries)
    "malaysia": "bq53w7rpb6",  # DM server
    "singapore": "f32f0yj3k4",  # DSP server
}
DEFAULT_REGION = "international"


def region_base_url(region: str) -> str:
    """Return the API base URL for a region key (falls back to the default)."""
    gateway = REGION_GATEWAYS.get(region, REGION_GATEWAYS[DEFAULT_REGION])
    return f"https://{gateway}.execute-api.ap-southeast-1.amazonaws.com/prod/"

# Defaults
DEFAULT_MOLD_PROOF_DURATION = 60  # minutes
DEFAULT_MOLD_PROOF_ENABLED = False

# How long a sent command is shown before the cloud state wins again (seconds)
OPTIMISTIC_TTL = 30

# Platforms
PLATFORMS = ["climate", "sensor", "binary_sensor", "light", "switch"]

# HVAC modes
HVAC_MODES = ["off", "cool", "dry", "fan_only"]
FAN_MODES = ["auto", "low", "medium", "high"]

# Temperature settings
MIN_TEMP = 16
MAX_TEMP = 31
TEMP_STEP = 1.0
PRECISION = 1.0
