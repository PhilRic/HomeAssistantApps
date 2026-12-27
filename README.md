# Home Assistant Apps

**English** | [Deutsch](./README.de.md)

A collection of apps for Home Assistant. Add this repository once, then install the apps you
want from the app store.

## Apps in this repository

| App | Description |
| --- | --- |
| [Octopus Energy API Reader](#octopus-energy-api-reader) | Publishes your current Octopus Energy electricity price and the prices of today and tomorrow as `sensor.octopus_energy_price_forecast`. |

Each app has its own folder with its documentation and changelog.

## Installation

1. Add this repository to your Home Assistant:

   [![Add this repository to your Home Assistant.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FPhilRic%2FHomeAssistantApps)

   If the button does not work, open **Settings → Apps → App store**, choose **Repositories** in
   the three-dot menu and add this URL: `https://github.com/PhilRic/HomeAssistantApps`
2. Reload the store, open the app you want and click **Install**.
3. Fill in the app's **Configuration** tab, then start the app. The required options are described
   in the app's documentation.

The exact menu names can differ between Home Assistant versions.

## Octopus Energy API Reader

Reads your electricity prices from the Octopus Energy Germany API and publishes them as a sensor.
Supports dynamicOctopus (15-minute prices), time-window tariffs such as Octopus Go and Heat, and
fixed prices.

> **Only the dynamic tariff (dynamicOctopus) has been tested with a real account.** Fixed-price
> and time-window tariffs such as Octopus Go and Heat are untested. Compare the prices with your
> contract before you rely on them.

[Documentation](./octopus_energy_app/DOCS.md) · [Changelog](./octopus_energy_app/CHANGELOG.md)

> **Unofficial project.** This app is not affiliated with, endorsed by or supported by
> Octopus Energy. Octopus Energy is a trademark of its respective owner.

**Requirements**

- An Octopus Energy Germany account with an active electricity tariff. **dynamicOctopus** also
  needs an installed smart meter, otherwise the API returns no prices.
- Your Octopus Energy login (email and password) and your account number (it starts with `A-`).

**Important notes**

- The API is intended for **personal use only**. Never share your password and never enter
  someone else's credentials.
- Your credentials are stored in your own Home Assistant configuration. They are only sent to the
  Octopus Energy API.
- Octopus may change the structure of the price data. If the sensor stops updating, check the
  app log.

## License

See the [LICENSE](./LICENSE) file in this repository.
