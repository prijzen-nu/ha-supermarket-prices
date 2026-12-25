"""Test set-up: the integration from this repository, with fixed prices."""

import copy

import pytest

from custom_components.prijzen_nu.api import DATA_CACHE

FEED_URL = "https://www.prijzen.nu/api/boodschappen"
FEED = {
    "version": 1,
    "at": "2026-12-25T07:40:00.000Z",
    "products": [
        {
            "slug": "brinta",
            "name": "Brinta",
            "group": "Brood en ontbijt",
            "unit": "kg",
            "path": "/boodschappen?q=brinta",
            "best": {
                "shop": "Dirk",
                "title": "Brinta Graanontbijt",
                "size": "500 g",
                "price": 1.89,
                "regular": None,
                "promo": None,
            },
            "shops": [["Dirk", 3.78], ["Albert Heijn", 4.18]],
        },
        {
            "slug": "beschuit",
            "name": "Beschuit",
            "group": "Brood en ontbijt",
            "unit": "piece",
            "path": "/boodschappen/beschuit",
            "best": {
                "shop": "Lidl",
                "title": "Beschuit",
                "size": "13 stuks",
                "price": 0.59,
                "regular": 0.79,
                "promo": "Aanbieding",
            },
            "shops": [["Lidl", 0.045], ["Dirk", 0.05]],
        },
        {"slug": "broken", "name": "Broken"},
    ],
}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Let Home Assistant load the integration."""


@pytest.fixture
def feed(hass, aioclient_mock):
    """The day's file; calling it sets Brinta's price for the next read."""
    data = copy.deepcopy(FEED)
    aioclient_mock.get(FEED_URL, json=data)

    def set_price(price):
        product = data["products"][0]
        product["shops"][0][1] = price
        product["best"]["price"] = price / 2
        aioclient_mock.clear_requests()
        aioclient_mock.get(FEED_URL, json=copy.deepcopy(data))
        hass.data.pop(DATA_CACHE, None)

    return set_price
