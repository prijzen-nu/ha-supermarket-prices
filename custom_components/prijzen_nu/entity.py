"""Base entity: a followed product."""

from typing import override

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Product
from .const import BASE_URL, CONF_PRODUCT, DOMAIN
from .coordinator import PrijzenCoordinator


class PrijzenEntity(CoordinatorEntity[PrijzenCoordinator]):
    """An entity of a followed product."""

    _attr_has_entity_name = True
    _attr_attribution = "Prijzen.nu"

    def __init__(self, coordinator: PrijzenCoordinator, subentry: ConfigSubentry, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._slug: str = subentry.data[CONF_PRODUCT]
        self._attr_translation_key = key
        self._attr_unique_id = f"{self._slug}_{key}"
        product = self.product
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._slug)},
            name=subentry.title,
            manufacturer="Prijzen.nu",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=product.url if product else BASE_URL,
        )

    @property
    def product(self) -> Product | None:
        """Return today's product; None when too few supermarkets have it today."""
        return self.coordinator.data.products.get(self._slug)

    @property
    @override
    def available(self) -> bool:
        """Return whether the product has a price today."""
        return super().available and self.product is not None
