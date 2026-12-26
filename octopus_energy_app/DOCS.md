# Octopus Energy API Reader

Reads your dynamic electricity prices from the Octopus Energy Germany API and publishes them
as one sensor in Home Assistant.

## Requirements

- Octopus Energy Germany account with the **dynamicOctopus** tariff and an installed smart meter.
  Without it, the API returns an empty list and the sensor stays `unknown`.
- Your login email and password, and your account number (starts with `A-`).

The API is intended for personal use only. Do not share your password.

## Configuration

| Option | Description |
| --- | --- |
| `email` | Email address of your Octopus Energy account |
| `password` | Password of your Octopus Energy account |
| `accountNumber` | Your account number, e.g. `A-12345678` |

The app needs access to the Home Assistant API (`homeassistant_api: true` in `config.yaml`),
otherwise it cannot publish the sensor and stops with an error message in the log.

## The sensor

The app creates one entity: `sensor.octopus_energy_price_forecast`

- **State:** the current gross price in ct/kWh. Home Assistant records it in the history and
  creates long-term statistics.
- **Attributes:**

| Attribute | Description |
| --- | --- |
| `prices` | List of all upcoming 15-minute slots, each with `start` and `price` (gross, ct/kWh) |
| `net_price` | Net price of the current slot |
| `min_price`, `min_price_start` | Cheapest upcoming slot |
| `max_price`, `max_price_start` | Most expensive upcoming slot |
| `slots_available` | Number of upcoming slots |
| `valid_until` | End of the last known slot |
| `slot_minutes` | Slot length in minutes (15) |
| `last_update` | Time the prices were last fetched from Octopus |

## Update interval

The app queries the API every 15 minutes, shortly after each quarter hour. The API token is
renewed automatically. Prices for the next day are published by Octopus in the late afternoon.
They show up in the sensor with the next update after that.

If a request fails, the app writes a message to the log, keeps the last values and tries again
at the next quarter hour.

Between updates, the app checks every minute whether the sensor still exists in Home Assistant
and publishes it again if it is missing. This uses the prices already fetched.

## Examples

Cheapest upcoming slot:

```yaml
{{ state_attr('sensor.octopus_energy_price_forecast', 'min_price_start') }}
```

Chart of the upcoming prices with the ApexCharts card (installed via HACS, untested example):

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Strompreis
  show_states: true
graph_span: 36h
span:
  start: minute
now:
  show: true
  label: Jetzt
series:
  - entity: sensor.octopus_energy_price_forecast
    name: ct/kWh
    type: column
    show:
      in_header: before_now
    data_generator: |
      return entity.attributes.prices.map((p) => {
        return [new Date(p.start).getTime(), p.price];
      });

```

## Notes

- The sensor is created through the Home Assistant API and has no unique ID. After a restart of
  Home Assistant it is missing until the app publishes it again, usually within a minute.
- The `prices` attribute is stored with every state change and increases the size of the
  database. If this is a problem, mirror only the state into a template sensor and exclude
  this entity from the recorder.
- Octopus may change the structure of the price data. If the sensor stops updating, check the
  app log.

## Disclaimer

This app is unofficial and not affiliated with Octopus Energy. It is provided as is, without
warranty.
