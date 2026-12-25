"""Today's supermarket prices from prijzen.nu: one file with every product."""

import time
from dataclasses import dataclass
from typing import Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.hass_dict import HassKey

from .const import BASE_URL, DOMAIN, FEED_PATH, FEED_VERSION, UNIT_LABELS

# Adding a product reads the prices for the list and again when the integration reloads: once is enough.
CACHE_SECONDS = 600


class PrijzenError(Exception):
    """The prices could not be read."""


@dataclass(frozen=True, slots=True)
class Product:
    """A product with today's lowest price per kilo, litre or piece."""

    slug: str
    name: str
    unit: str
    url: str
    # The cheapest pack.
    shop: str
    title: str
    size: str | None
    price: float
    regular_price: float | None
    offer: str | None
    # Lowest price per unit by supermarket, cheapest first.
    shops: dict[str, float]

    @property
    def unit_price(self) -> float:
        """Return the lowest price per unit."""
        return self.shops[self.shop]


@dataclass(frozen=True, slots=True)
class Prices:
    """A day's prices."""

    updated: str
    products: dict[str, Product]


DATA_CACHE: HassKey[tuple[float, Prices]] = HassKey(f"{DOMAIN}_cache")


def _product(item: dict[str, Any]) -> Product:
    best = item["best"]
    path = item["path"]
    if not path.startswith("/"):
        raise ValueError("path")
    return Product(
        slug=item["slug"],
        name=item["name"],
        unit=item["unit"],
        url=f"{BASE_URL}{path}",
        shop=best["shop"],
        title=best["title"],
        size=best.get("size"),
        price=float(best["price"]),
        regular_price=best.get("regular"),
        offer=best.get("promo"),
        shops={shop: float(price) for shop, price in item["shops"]},
    )


def parse_prices(data: Any) -> Prices:
    """Read the file; a product this version can't read is left out."""
    if not isinstance(data, dict) or data.get("version") != FEED_VERSION:
        raise PrijzenError("unknown format, a newer version of the integration may be needed")
    products: dict[str, Product] = {}
    for item in data.get("products") or []:
        try:
            product = _product(item)
        except AttributeError, KeyError, TypeError, ValueError:
            continue
        if product.unit in UNIT_LABELS and product.shop in product.shops:
            products[product.slug] = product
    if not products:
        raise PrijzenError("no products")
    return Prices(updated=str(data.get("at", "")), products=products)


async def async_get_prices(hass: HomeAssistant) -> Prices:
    """Return today's prices."""
    if (cached := hass.data.get(DATA_CACHE)) and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    try:
        async with async_get_clientsession(hass).get(
            f"{BASE_URL}{FEED_PATH}", timeout=ClientTimeout(total=30)
        ) as response:
            response.raise_for_status()
            data = await response.json()
    except (ClientError, TimeoutError, ValueError) as err:
        raise PrijzenError(str(err) or type(err).__name__) from err
    prices = parse_prices(data)
    hass.data[DATA_CACHE] = (time.monotonic(), prices)
    return prices
