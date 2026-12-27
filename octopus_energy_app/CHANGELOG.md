# Changelog

## 0.2.0

- Supports fixed-price tariffs and tariffs with daily time windows (for example Octopus Go and
  Heat) in addition to dynamicOctopus. This is not tested with a real account of these tariffs.
- **Changed:** the `prices` attribute now starts at midnight today (German time) and includes the
  past slots of today. `min_price`, `max_price` and `slots_available` still cover only the
  current and upcoming slots.
- Fixed-price and time-window tariffs use one slot per price period instead of 15-minute slots.
  `slot_minutes` is empty when the slots have different lengths.
- Dynamic prices are stored in the app's data folder, so today's past slots survive a restart.
- Only agreements valid today or tomorrow are used. With several electricity meters, the sensor
  shows one of them (a dynamic tariff first, then the most recent agreement).
- The documentation is now also available in German.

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
