"""Supermarket prices from prijzen.nu."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.start import async_at_started

from .coordinator import PrijzenConfigEntry, PrijzenCoordinator, alert_store

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: PrijzenConfigEntry) -> bool:
    """Set up the followed products."""
    coordinator = PrijzenCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    @callback
    def check_targets() -> None:
        if coordinator.last_update_success:
            entry.async_create_task(hass, coordinator.async_check_targets(), "prijzen_nu targets")

    async def started(_: HomeAssistant) -> None:
        # Not earlier: the phones' notify entities may load after this integration.
        entry.async_on_unload(coordinator.async_add_listener(check_targets))
        check_targets()

    entry.async_on_unload(async_at_started(hass, started))
    return True


async def _async_reload(hass: HomeAssistant, entry: PrijzenConfigEntry) -> None:
    """Reload when a product is added, changed or removed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: PrijzenConfigEntry) -> bool:
    """Unload the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PrijzenConfigEntry) -> None:
    """Leave nothing behind."""
    await alert_store(hass).async_remove()
