"""Constants for the Prijzen.nu integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "prijzen_nu"

BASE_URL: Final = "https://www.prijzen.nu"
FEED_PATH: Final = "/api/boodschappen"
FEED_VERSION: Final = 1

# The prices change once a day; the random part keeps installations from asking at the same moment.
UPDATE_INTERVAL: Final = timedelta(hours=6)
UPDATE_JITTER: Final = timedelta(hours=1)

SUBENTRY_TYPE_PRODUCT: Final = "product"
CONF_PRODUCT: Final = "product"
CONF_TARGET_PRICE: Final = "target_price"
CONF_NOTIFY: Final = "notify"

# How a product is priced: the unit shown at the sensor, and in words per language.
UNIT_LABELS: Final = {
    "kg": "€/kg",
    "l": "€/L",
    "piece": "€/st",
    "roll": "€/rol",
    "wash": "€/wasbeurt",
}
UNIT_WORDS: Final = {
    "en": {
        "kg": "per kilo",
        "l": "per litre",
        "piece": "per piece",
        "roll": "per roll",
        "wash": "per wash",
    },
    "nl": {
        "kg": "per kilo",
        "l": "per liter",
        "piece": "per stuk",
        "roll": "per rol",
        "wash": "per wasbeurt",
    },
}
