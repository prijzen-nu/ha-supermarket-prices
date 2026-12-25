"""Setup by clicking: pick a product, then a target price and who gets the message."""

from typing import Any, override

import probatio
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import PrijzenError, Product, async_get_prices
from .const import (
    CONF_NOTIFY,
    CONF_PRODUCT,
    CONF_TARGET_PRICE,
    DOMAIN,
    SUBENTRY_TYPE_PRODUCT,
    UNIT_LABELS,
    UNIT_WORDS,
)
from .coordinator import format_price


def _product_schema(products: dict[str, Product]) -> probatio.Schema:
    options = [
        SelectOptionDict(value=p.slug, label=p.name)
        for p in sorted(products.values(), key=lambda p: p.name.casefold())
    ]
    return probatio.Schema(
        {
            # Not required: the form would then start with the first product already chosen.
            probatio.Optional(CONF_PRODUCT): SelectSelector(
                # Only with custom values does the list have a search field; _find() reads what was typed.
                SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN, custom_value=True)
            )
        }
    )


def _find(products: dict[str, Product], choice: str) -> Product | None:
    """Return the chosen product, or the one whose name was typed."""
    typed = choice.strip().casefold()
    return products.get(choice) or next(
        (p for p in products.values() if typed in (p.name.casefold(), p.slug.replace("-", " "))), None
    )


def _target_schema(unit: str) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Optional(CONF_TARGET_PRICE): NumberSelector(
                NumberSelectorConfig(
                    min=0.001,
                    step="any",
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement=UNIT_LABELS[unit],
                )
            ),
            probatio.Optional(CONF_NOTIFY, default=list): EntitySelector(
                EntitySelectorConfig(domain=NOTIFY_DOMAIN, multiple=True)
            ),
        }
    )


def _placeholders(hass: HomeAssistant, product: Product) -> dict[str, str]:
    language = "nl" if hass.config.language.split("-")[0] == "nl" else "en"
    return {
        "product": product.name,
        "price": format_price(product.unit_price, language),
        "per": UNIT_WORDS[language][product.unit],
        "shop": product.shop,
        "url": product.url,
    }


class PrijzenConfigFlow(ConfigFlow, domain=DOMAIN):
    """The first setup, which also adds the first product."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._products: dict[str, Product] = {}
        self._product: Product | None = None

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the kinds of things to add: products."""
        return {SUBENTRY_TYPE_PRODUCT: ProductSubentryFlow}

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the first product."""
        if not self._products:
            try:
                self._products = (await async_get_prices(self.hass)).products
            except PrijzenError:
                return self.async_abort(reason="cannot_connect")
        errors: dict[str, str] = {}
        if user_input is not None:
            if product := _find(self._products, user_input.get(CONF_PRODUCT, "")):
                self._product = product
                return await self.async_step_target()
            errors[CONF_PRODUCT] = "no_product"
        return self.async_show_form(
            step_id="user", data_schema=_product_schema(self._products), errors=errors
        )

    async def async_step_target(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Set the target price, or none."""
        product = self._product
        assert product
        if user_input is None:
            return self.async_show_form(
                step_id="target",
                data_schema=_target_schema(product.unit),
                description_placeholders=_placeholders(self.hass, product),
            )
        return self.async_create_entry(
            title="Prijzen.nu",
            data={},
            subentries=[
                ConfigSubentryData(
                    data={CONF_PRODUCT: product.slug, **user_input},
                    subentry_type=SUBENTRY_TYPE_PRODUCT,
                    title=product.name,
                    unique_id=product.slug,
                )
            ],
        )


class ProductSubentryFlow(ConfigSubentryFlow):
    """Add another product, or change one's target price."""

    def __init__(self) -> None:
        """Initialize the flow."""
        self._products: dict[str, Product] = {}
        self._product: Product | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Pick a product that isn't followed yet."""
        if not self._products:
            try:
                products = (await async_get_prices(self.hass)).products
            except PrijzenError:
                return self.async_abort(reason="cannot_connect")
            followed = {s.unique_id for s in self._get_entry().subentries.values()}
            self._products = {slug: p for slug, p in products.items() if slug not in followed}
        errors: dict[str, str] = {}
        if user_input is not None:
            if product := _find(self._products, user_input.get(CONF_PRODUCT, "")):
                self._product = product
                return await self.async_step_target()
            errors[CONF_PRODUCT] = "no_product"
        return self.async_show_form(
            step_id="user", data_schema=_product_schema(self._products), errors=errors
        )

    async def async_step_target(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Set the target price, or none."""
        product = self._product
        assert product
        if user_input is None:
            return self.async_show_form(
                step_id="target",
                data_schema=_target_schema(product.unit),
                description_placeholders=_placeholders(self.hass, product),
            )
        return self.async_create_entry(
            title=product.name,
            data={CONF_PRODUCT: product.slug, **user_input},
            unique_id=product.slug,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Change the target price or who gets the message."""
        subentry = self._get_reconfigure_subentry()
        slug = subentry.data[CONF_PRODUCT]
        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(), subentry, data={CONF_PRODUCT: slug, **user_input}
            )
        try:
            product = (await async_get_prices(self.hass)).products.get(slug)
        except PrijzenError:
            return self.async_abort(reason="cannot_connect")
        if product is None:
            return self.async_abort(reason="no_price_today")
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(_target_schema(product.unit), subentry.data),
            description_placeholders=_placeholders(self.hass, product),
        )
