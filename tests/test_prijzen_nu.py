"""The setup flows, sensors and target-price messages."""

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_mock_service,
)

from custom_components.prijzen_nu.api import DATA_CACHE, PrijzenError, parse_prices
from custom_components.prijzen_nu.const import DOMAIN
from custom_components.prijzen_nu.coordinator import alert_text

from .conftest import FEED, FEED_URL


def notifications(hass):
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications

    return list(_async_get_or_create_notifications(hass).values())


async def setup(hass, **data):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Prijzen.nu",
        subentries_data=[
            {
                "data": {"product": "brinta", **data},
                "subentry_type": "product",
                "title": "Brinta",
                "unique_id": "brinta",
            }
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def refresh(hass, entry):
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_first_setup_adds_the_first_product(hass, feed):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    options = result["data_schema"].schema["product"].config["options"]
    assert [o["label"] for o in options] == ["Beschuit", "Brinta"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"product": "Bri"})
    assert result["errors"] == {"product": "no_product"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"product": "Brinta "})
    assert result["step_id"] == "target"
    assert result["description_placeholders"]["price"] == "€3.78"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"target_price": 3.5})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.brinta_lowest_price").state == "3.78"
    assert hass.states.get("binary_sensor.brinta_target_price_reached").state == "off"


async def test_setup_without_connection(hass, aioclient_mock):
    aioclient_mock.get(FEED_URL, status=503)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "cannot_connect")


async def test_sensors(hass, feed):
    await setup(hass)
    lowest = hass.states.get("sensor.brinta_lowest_price")
    assert lowest.attributes["unit_of_measurement"] == "€/kg"
    assert lowest.attributes["supermarkets"] == {"Dirk": 3.78, "Albert Heijn": 4.18}
    assert lowest.attributes["url"] == "https://www.prijzen.nu/boodschappen?q=brinta"
    assert hass.states.get("sensor.brinta_cheapest_supermarket").state == "Dirk"
    assert hass.states.get("sensor.brinta_pack_price").state == "1.89"
    assert hass.states.get("binary_sensor.brinta_target_price_reached") is None


async def test_add_change_and_remove_a_product(hass, feed):
    entry = await setup(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "product"), context={"source": config_entries.SOURCE_USER}
    )
    assert [o["value"] for o in result["data_schema"].schema["product"].config["options"]] == ["beschuit"]
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"product": "beschuit"})
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.beschuit_lowest_price").state == "0.045"

    beschuit = next(s for s in entry.subentries.values() if s.unique_id == "beschuit")
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "product"),
        context={"source": config_entries.SOURCE_RECONFIGURE, "subentry_id": beschuit.subentry_id},
    )
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"target_price": 0.05})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.beschuit_target_price_reached").state == "on"
    assert len(notifications(hass)) == 1

    hass.config_entries.async_remove_subentry(entry, beschuit.subentry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.beschuit_lowest_price") is None
    assert [d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)] == [
        "Brinta"
    ]


async def test_message_once_and_again_when_cheaper(hass, feed):
    hass.states.async_set("notify.phone", "unknown")
    sent = async_mock_service(hass, "notify", "send_message")
    entry = await setup(hass, target_price=3.5, notify=["notify.phone"])
    assert not sent
    for price, count in ((3.5, 1), (3.5, 1), (3.2, 2), (3.4, 2), (3.9, 2), (3.4, 3)):
        feed(price)
        await refresh(hass, entry)
        assert len(sent) == count, price
    assert sent[0].data["entity_id"] == ["notify.phone"] or sent[0].data["entity_id"] == "notify.phone"
    assert sent[0].data["title"] == "Brinta: €3.50 per kilo at Dirk"
    assert not notifications(hass)
    # Not again after a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(sent) == 3


async def test_message_stays_in_home_assistant_when_the_phone_is_gone(hass, feed):
    sent = async_mock_service(hass, "notify", "send_message")
    await setup(hass, target_price=4, notify=["notify.gone"])
    assert not sent
    [message] = notifications(hass)
    assert message["title"] == "Brinta: €3.78 per kilo at Dirk"
    assert "https://www.prijzen.nu/boodschappen?q=brinta" in message["message"]


async def test_a_product_without_a_price_today_and_a_failed_read(hass, feed, aioclient_mock):
    entry = await setup(hass, target_price=4)
    assert len(notifications(hass)) == 1
    aioclient_mock.clear_requests()
    aioclient_mock.get(FEED_URL, json={**FEED, "products": FEED["products"][1:]})
    hass.data.pop(DATA_CACHE)
    events = async_capture_events(hass, "state_changed")
    await refresh(hass, entry)
    assert hass.states.get("sensor.brinta_lowest_price").state == "unavailable"
    assert events
    aioclient_mock.clear_requests()
    aioclient_mock.get(FEED_URL, exc=TimeoutError)
    hass.data.pop(DATA_CACHE)
    await refresh(hass, entry)
    assert not entry.runtime_data.last_update_success


def test_refuses_an_unknown_format():
    with pytest.raises(PrijzenError):
        parse_prices({**FEED, "version": 2})
    with pytest.raises(PrijzenError):
        parse_prices([])


def test_dutch_message():
    title, message = alert_text(parse_prices(FEED).products["beschuit"], 0.05, "nl")
    assert title == "Beschuit: € 0,045 per stuk bij Lidl"
    assert message.startswith("Beschuit (13 stuks) kost nu € 0,59. Je streefprijs is € 0,050 per stuk.")


async def test_removing_the_integration_leaves_nothing(hass, feed, hass_storage):
    entry = await setup(hass, target_price=4)
    assert "prijzen_nu.alerts" in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert "prijzen_nu.alerts" not in hass_storage
    assert not hass.states.async_all("sensor")
