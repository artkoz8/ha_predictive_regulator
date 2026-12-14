"""Constants of the Predictive Regulator integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "predictive_regulator"

# Oldest Home Assistant version the integration starts on. hacs.json repeats it,
# because a manual install skips the threshold of the Marketplace.
MIN_HA_VERSION: Final = "2026.12.0"

# Interval of the control cycle. The parameter registry will replace this constant.
CYCLE_INTERVAL: Final = timedelta(minutes=5)

ISSUE_UNSUPPORTED_HA_VERSION: Final = "unsupported_ha_version"
