# Octopus Energy API Reader

**English** | [Deutsch](https://github.com/PhilRic/HomeAssistantApps/blob/main/octopus_energy_app/DOCS.de.md)

Reads your electricity prices from the Octopus Energy Germany API and publishes them
as one sensor in Home Assistant.

> **Only the dynamic tariff (dynamicOctopus) has been tested with a real account.** Fixed-price
> and time-window tariffs such as Octopus Go and Heat are untested. Compare the prices with your
> contract before you rely on them.

## Requirements

- Octopus Energy Germany account with an active electricity tariff.
- For **dynamicOctopus**, an installed smart meter. Without it, the API returns no dynamic prices
  and the sensor stays `unknown`.
- Your login email and password, and your account number (starts with `A-`).

The API is intended for personal use only. Do not share your password.

## Supported tariffs

| Tariff | Slots in `prices` |
| --- | --- |
| dynamicOctopus | 15-minute slots |
| Time windows, e.g. Octopus Go or Heat | One slot per price period, split at midnight |
| Fixed price | One slot per day |

Support for fixed-price and time-window tariffs is untested and based on the API schema and on the
[octopus_germany](https://github.com/thecem/octopus_germany) integration.

- **Intelligent Octopus:** the sensor shows the contract price. Bonuses or cheaper prices for
  smart charging are not included.
- **Variable grid fees** (Section 14a, Module 3) are not included.
- **Several meters:** the sensor shows one meter only. A dynamic tariff is used first, then the
  agreement that started last. The log says if more than one meter was found.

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
| `prices` | List of all slots from midnight today (German time) to the last known price, each with `start` and `price` (gross, ct/kWh). A slot lasts until the next one starts, the last one until `valid_until` |
| `net_price` | Net price of the current slot |
| `min_price`, `min_price_start` | Cheapest slot from now on, including the current one |
| `max_price`, `max_price_start` | Most expensive slot from now on, including the current one |
| `slots_available` | Number of slots from now on, including the current one |
| `valid_until` | End of the last known slot |
| `slot_minutes` | Slot length in minutes (15 for dynamicOctopus), empty if the slots have different lengths |
| `last_update` | Time the prices were last fetched from Octopus |

## Update interval

The app queries the API every 15 minutes, shortly after each quarter hour. The API token is
renewed automatically. dynamicOctopus prices for the next day are published in the late afternoon.
They show up in the sensor with the next update after that.

If a request fails, the app writes a message to the log, keeps the last values and tries again
at the next quarter hour.

dynamicOctopus prices are also stored in the app's data folder. Today's past slots therefore stay
available after a restart, even if Octopus no longer returns them.

Between updates, the app checks every minute whether the sensor still exists in Home Assistant
and publishes it again if it is missing. This uses the prices already fetched.

## Examples

Cheapest upcoming slot:

```yaml
{{ state_attr('sensor.octopus_energy_price_forecast', 'min_price_start') }}
```

Chart of the upcoming dynamicOctopus prices with the ApexCharts card (installed via HACS, untested
example). To see all of today, use `graph_span: 48h` and `start: day`:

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

Chart for tariffs with longer slots, drawn as steps (untested example):

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Electricity price
graph_span: 48h
span:
  start: day
now:
  show: true
series:
  - entity: sensor.octopus_energy_price_forecast
    name: ct/kWh
    type: line
    curve: stepline
    data_generator: |
      const a = entity.attributes;
      const points = a.prices.map((p) => [new Date(p.start).getTime(), p.price]);
      if (points.length) {
        points.push([new Date(a.valid_until).getTime(), points[points.length - 1][1]]);
      }
      return points;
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
