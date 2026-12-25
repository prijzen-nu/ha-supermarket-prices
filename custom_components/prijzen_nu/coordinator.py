"""Reads the prices a few times a day and sends the target-price messages."""

import logging
from random import uniform
from typing import Any, override

from homeassistant.components import persistent_notification
from homeassistant.components.notify import (
    ATTR_MESSAGE,
    ATTR_TITLE,
    SERVICE_SEND_MESSAGE,
)
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Prices, PrijzenError, Product, async_get_prices
from .const import (
    CONF_NOTIFY,
    CONF_PRODUCT,
    CONF_TARGET_PRICE,
    DOMAIN,
    SUBENTRY_TYPE_PRODUCT,
    UNIT_WORDS,
    UPDATE_INTERVAL,
    UPDATE_JITTER,
)

_LOGGER = logging.getLogger(__name__)

type PrijzenConfigEntry = ConfigEntry[PrijzenCoordinator]


def format_price(price: float, language: str) -> str:
    """Return "€ 3,78" or "€3.78"; three decimals for the price of a tea bag or a rusk."""
    text = f"{price:.3f}" if price < 0.1 else f"{price:.2f}"
    return f"€ {text.replace('.', ',')}" if language == "nl" else f"€{text}"


def alert_text(product: Product, target: float, language: str) -> tuple[str, str]:
    """Return the title and message for a product at or below its target price."""
    language = "nl" if language.split("-")[0] == "nl" else "en"
    per = UNIT_WORDS[language][product.unit]
    lowest = format_price(product.unit_price, language)
    pack = f"{product.title} ({product.size})" if product.size else product.title
    price = format_price(product.price, language)
    wanted = format_price(target, language)
    if language == "nl":
        return (
            f"{product.name}: {lowest} {per} bij {product.shop}",
            f"{pack} kost nu {price}. Je streefprijs is {wanted} {per}.\n{product.url}",
        )
    return (
        f"{product.name}: {lowest} {per} at {product.shop}",
        f"{pack} now costs {price}. Your target price is {wanted} {per}.\n{product.url}",
    )


def alert_store(hass: HomeAssistant) -> Store[dict[str, list[float]]]:
    """Return the file that remembers which prices were told."""
    return Store(hass, 1, f"{DOMAIN}.alerts")


class PrijzenCoordinator(DataUpdateCoordinator[Prices]):
    """Today's prices for every followed product."""

    config_entry: PrijzenConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PrijzenConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL + UPDATE_JITTER * uniform(-1, 1),
        )
        # Per followed product the target and price last told, so a restart doesn't repeat a message.
        self._store = alert_store(hass)
        self._told: dict[str, list[float]] = {}

    @override
    async def _async_setup(self) -> None:
        self._told = await self._store.async_load() or {}

    @override
    async def _async_update_data(self) -> Prices:
        try:
            return await async_get_prices(self.hass)
        except PrijzenError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def async_check_targets(self) -> None:
        """Send a message for each product that reached its target price, or got cheaper since the last message."""
        subentries = {
            s.subentry_id: s for s in self.config_entry.get_subentries_of_type(SUBENTRY_TYPE_PRODUCT)
        }
        told = {key: value for key, value in self._told.items() if key in subentries}
        messages: list[tuple[str, Product, float, list[str]]] = []
        for key, subentry in subentries.items():
            target = subentry.data.get(CONF_TARGET_PRICE)
            product = self.data.products.get(subentry.data[CONF_PRODUCT])
            if target is None:
                told.pop(key, None)
                continue
            if product is None:
                continue  # not found today: neither cheaper nor dearer
            if product.unit_price > target:
                told.pop(key, None)
                continue
            before = told.get(key)
            if before and before[0] == target and product.unit_price >= before[1]:
                continue
            told[key] = [target, product.unit_price]
            messages.append((key, product, target, subentry.data.get(CONF_NOTIFY, [])))
        if told != self._told:
            self._told = told
            await self._store.async_save(told)
        for key, product, target, entities in messages:
            await self._async_send(key, product, target, entities)

    async def _async_send(self, key: str, product: Product, target: float, entities: list[str]) -> None:
        title, message = alert_text(product, target, self.hass.config.language)
        failed = not entities
        for entity_id in entities:
            data: dict[str, Any] = {ATTR_ENTITY_ID: entity_id, ATTR_TITLE: title, ATTR_MESSAGE: message}
            state = self.hass.states.get(entity_id)
            if state is None or state.state == "unavailable":
                _LOGGER.warning("Can't send the price message to %s: not available", entity_id)
                failed = True
                continue
            try:
                await self.hass.services.async_call(NOTIFY_DOMAIN, SERVICE_SEND_MESSAGE, data, blocking=True)
            except HomeAssistantError as err:
                _LOGGER.warning("Can't send the price message to %s: %s", entity_id, err)
                failed = True
        # Without a phone, or when one can't be reached, the message waits in Home Assistant itself.
        if failed:
            persistent_notification.async_create(self.hass, message, title, f"{DOMAIN}_{key}")
