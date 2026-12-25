"""Whether a followed product is at or below its target price."""

from typing import Any, override

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_TARGET_PRICE, SUBENTRY_TYPE_PRODUCT
from .coordinator import PrijzenConfigEntry, PrijzenCoordinator
from .entity import PrijzenEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PrijzenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one for each product with a target price."""
    for subentry in entry.get_subentries_of_type(SUBENTRY_TYPE_PRODUCT):
        if subentry.data.get(CONF_TARGET_PRICE) is not None:
            async_add_entities(
                [TargetReached(entry.runtime_data, subentry)],
                config_subentry_id=subentry.subentry_id,
            )


class TargetReached(PrijzenEntity, BinarySensorEntity):
    """On while the lowest price is at or below the target price."""

    def __init__(self, coordinator: PrijzenCoordinator, subentry: ConfigSubentry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, subentry, "target_reached")
        self._target: float = subentry.data[CONF_TARGET_PRICE]

    @property
    @override
    def is_on(self) -> bool | None:
        """Return whether the target is reached."""
        return self.product.unit_price <= self._target if self.product else None

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the target price."""
        return {"target_price": self._target}
