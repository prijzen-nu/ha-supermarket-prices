# Prijzen.nu supermarket prices for Home Assistant

Volg in Home Assistant waar een boodschap vandaag het goedkoopst is. Kies een product, bijvoorbeeld Brinta of
koffiebonen, en zie de laagste prijs per kilo, liter of stuk en bij welke supermarkt. Stel een streefprijs in en je
krijgt een bericht zodra de prijs eronder komt. Alles stel je in door te klikken.

*Follow the lowest price of groceries at Dutch supermarkets, and get a message when it reaches your target price. Set up
entirely in the interface; available in Dutch and English.*

The prices come from [prijzen.nu](https://www.prijzen.nu/boodschappen), which compares about 15 Dutch supermarkets
every day (for household and personal care also Kruidvat, Trekpleister, Etos and DA).

<!-- ha-marketplace:exclude-start -->
## Installing

Home Assistant 2026.11 or newer is needed.

[![Open this repository in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prijzen-nu&repository=ha-supermarket-prices&category=integration)

Or open **Settings > Marketplace**, choose to add a repository from a link, and paste
`https://github.com/prijzen-nu/ha-supermarket-prices`. For this Home Assistant asks you to sign in to GitHub.

By hand: copy `custom_components/prijzen_nu` to the `custom_components` folder of your configuration and restart.
<!-- ha-marketplace:exclude-end -->

## Setting up

1. In Home Assistant, open **Settings > Devices & services > Add integration** and search for **Prijzen.nu**.
2. Pick a product from the list. There are more than 500: everyday groceries and well-known brands.
3. Optionally give a target price and choose who gets the message, such as a phone with the Home Assistant app.
   Without a choice the message appears in Home Assistant itself.

Add more products with **Add product** on the integration's page, and change a target price with the cog next to a
product.

## What you get per product

| Entity | Shows |
| --- | --- |
| Lowest price | The lowest price per kilo, litre or piece today. Its attributes list every supermarket. |
| Cheapest supermarket | Where that is, with the product, the pack size and the offer. |
| Pack price | What that pack costs. |
| Target price reached | On while the lowest price is at or below your target price (only with a target price). |

You get one message when the target is reached, and another only when the price drops further or comes back under
your target after having been above it.

## Good to know

- The prices change once a day, in the morning. Home Assistant reads them about every six hours, in one request for all
  products.
- Prices come from the supermarkets' websites; a local store can differ.
- A product that too few supermarkets sell today has no price that day.
- Nothing about you or the products you follow is sent to prijzen.nu.

## Development

`pip install pytest-homeassistant-custom-component` and `pytest`.
