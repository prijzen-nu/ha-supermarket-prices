"""Price sensors of the followed products."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Prices, Product
from .const import SUBENTRY_TYPE_PRODUCT, UNIT_LABELS
from .coordinator import PrijzenConfigEntry, PrijzenCoordinator
from .entity import PrijzenEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PrijzenSensorDescription(SensorEntityDescription):
    """A sensor and how it reads the product."""

    value_fn: Callable[[Product], float | str]
    attributes_fn: Callable[[Product, Prices], dict[str, Any]]


SENSORS = (
    PrijzenSensorDescription(
        key="lowest_price",
        # A price per unit can't have the monetary device class: that wants a plain currency and no average.
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda product: product.unit_price,
        attributes_fn=lambda product, prices: {
            "supermarkets": product.shops,
            "url": product.url,
            "prices_updated": prices.updated,
        },
    ),
    PrijzenSensorDescription(
        key="cheapest_supermarket",
        value_fn=lambda product: product.shop,
        attributes_fn=lambda product, prices: {
            "product": product.title,
            "size": product.size,
            "offer": product.offer,
        },
    ),
    PrijzenSensorDescription(
        key="pack_price",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="EUR",
        suggested_display_precision=2,
        value_fn=lambda product: product.price,
        attributes_fn=lambda product, prices: {
            "product": product.title,
            "size": product.size,
            "regular_price": product.regular_price,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PrijzenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors, per product."""
    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_PRODUCT):
        async_add_entities(
            [PrijzenSensor(entry.runtime_data, subentry, description) for description in SENSORS],
            config_subentry_id=subentry.subentry_id,
        )


class PrijzenSensor(PrijzenEntity, SensorEntity):
    """A sensor of a followed product."""

    entity_description: PrijzenSensorDescription
    _unrecorded_attributes = frozenset({"supermarkets", "url", "prices_updated"})

    def __init__(
        self,
        coordinator: PrijzenCoordinator,
        subentry: ConfigSubentry,
        description: PrijzenSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, subentry, description.key)
        self.entity_description = description
        if description.key == "lowest_price" and (product := self.product):
            self._attr_suggested_display_precision = 3 if product.unit_price < 0.1 else 2

    @property
    @override
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit: per kilo, litre or piece for the lowest price."""
        if self.entity_description.key == "lowest_price":
            return UNIT_LABELS[self.product.unit] if self.product else None
        return self.entity_description.native_unit_of_measurement

    @property
    @override
    def native_value(self) -> float | str | None:
        """Return the value."""
        return self.entity_description.value_fn(self.product) if self.product else None

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details."""
        if not self.product:
            return None
        return self.entity_description.attributes_fn(self.product, self.coordinator.data)
