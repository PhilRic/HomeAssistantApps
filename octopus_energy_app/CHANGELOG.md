# Changelog

## 0.1.2

- Home Assistant now downloads a prebuilt image instead of building the app on your device. The
  app itself works as before.

## 0.1.1

- Checks every minute whether `sensor.octopus_energy_price_forecast` still exists and publishes
  it again if it is missing, for example after a restart of Home Assistant. This reuses the
  prices already fetched and makes no extra Octopus API calls.
- `last_update` is now the time the prices were fetched from Octopus.

## 0.1.0

- Initial release.
- Logs in to the Octopus Energy Germany API and reads the 15-minute gross prices (`unitRateForecast`).
- Publishes one sensor, `sensor.octopus_energy_price_forecast`:
  - state: current gross price in ct/kWh
  - attribute `prices`: all upcoming slots
  - further attributes: net price, cheapest and most expensive slot, validity, last update
- Updates every 15 minutes and renews the API token automatically.
