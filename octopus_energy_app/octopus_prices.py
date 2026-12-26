#!/usr/bin/env python3
"""Octopus Energy Germany: dynamic electricity prices for Home Assistant.

Flow (following the Octopus guide "Dynamisch sparen per API"):
1. Obtain a token via the obtainKrakenToken mutation (email + password), valid for 1 hour
2. Send the token in the Authorization header
3. Query the prices via a GraphQL query (unitRateForecast) using the account number
4. Publish the result as a sensor in Home Assistant
5. Until the next update, check every minute that the sensor still exists and publish it
   again if it is missing (Home Assistant forgets it on every restart)
"""

import os
import sys
import time
from datetime import datetime, timezone

import requests

GRAPHQL_URL = os.environ.get("OCTOPUS_GRAPHQL_URL", "https://api.oeg-kraken.energy/v1/graphql/")
HA_API = "http://supervisor/core/api"
SENSOR_ID = "sensor.octopus_energy_price_forecast"

EMAIL = os.environ.get("OCTOPUS_EMAIL", "")
PASSWORD = os.environ.get("OCTOPUS_PASSWORD", "")
ACCOUNT_NUMBER = os.environ.get("OCTOPUS_ACCOUNT_NUMBER", "")
SUPERVISOR_TOKEN = os.environ.get("SUPERVISOR_TOKEN", "")

TOKEN_MAX_AGE = 50 * 60  # Token is valid for 60 minutes; renew it a bit earlier to be safe
REQUEST_TIMEOUT = 30
SENSOR_CHECK_INTERVAL = 60  # Seconds between checks that the sensor still exists

LOGIN_MUTATION = """
mutation krakenLogin($email: String, $password: String) {
  obtainKrakenToken(input: {email: $email, password: $password}) {
    token
  }
}
"""

PRICE_QUERY = """
query getDayAheadPrices($accountNumber: String!) {
  account(accountNumber: $accountNumber) {
    properties {
      electricityMalos {
        agreements {
          product {
            isTimeOfUse
          }
          unitRateForecast {
            validFrom
            validTo
            unitRateInformation {
              ...on TimeOfUseProductUnitRateInformation {
                rates {
                  netUnitRateCentsPerKwh
                  latestGrossUnitRateCentsPerKwh
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

_token = None
_token_time = 0.0


def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def graphql(query, variables, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = token
    resp = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("errors"):
        messages = "; ".join(e.get("message", "?") for e in data["errors"])
        raise RuntimeError(f"GraphQL error: {messages}")
    return data["data"]


def get_token(force=False):
    global _token, _token_time
    if force or not _token or time.time() - _token_time > TOKEN_MAX_AGE:
        data = graphql(LOGIN_MUTATION, {"email": EMAIL, "password": PASSWORD})
        _token = data["obtainKrakenToken"]["token"]
        _token_time = time.time()
        log("Obtained new API token.")
    return _token


def parse_time(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def fetch_slots():
    """Return a list of 15-minute slots sorted by time."""
    try:
        data = graphql(PRICE_QUERY, {"accountNumber": ACCOUNT_NUMBER}, get_token())
    except RuntimeError:
        # Token may have expired or be invalid -> log in again once and retry
        data = graphql(PRICE_QUERY, {"accountNumber": ACCOUNT_NUMBER}, get_token(force=True))

    account = data.get("account")
    if not account:
        raise RuntimeError("No account found - check the account number (accountNumber).")

    slots = {}
    for prop in account.get("properties") or []:
        for malo in prop.get("electricityMalos") or []:
            for agreement in malo.get("agreements") or []:
                for fc in agreement.get("unitRateForecast") or []:
                    info = fc.get("unitRateInformation") or {}
                    rates = info.get("rates") or []
                    if not rates:
                        continue
                    rate = rates[0]
                    gross = rate.get("latestGrossUnitRateCentsPerKwh")
                    net = rate.get("netUnitRateCentsPerKwh")
                    if gross is None:
                        continue
                    start = parse_time(fc["validFrom"])
                    slots[start] = {
                        "start": start,
                        "end": parse_time(fc["validTo"]),
                        "gross": float(gross),
                        "net": float(net) if net is not None else None,
                    }
    return [slots[k] for k in sorted(slots)]


def set_state(entity_id, state, attributes):
    resp = requests.post(
        f"{HA_API}/states/{entity_id}",
        json={"state": state, "attributes": attributes},
        headers={"Authorization": f"Bearer {SUPERVISOR_TOKEN}"},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()


def sensor_exists(entity_id):
    resp = requests.get(
        f"{HA_API}/states/{entity_id}",
        headers={"Authorization": f"Bearer {SUPERVISOR_TOKEN}"},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code == 404:
        return False
    resp.raise_for_status()
    return True


def publish(slots, fetched_at):
    """One entity: state = current gross price, attribute 'prices' = all future slots.

    Home Assistant records the state (current price) in its history. The attributes are
    kept compact (below Home Assistant's 16 KB limit for stored attributes).
    """
    now = datetime.now(timezone.utc)
    future = [s for s in slots if s["end"] > now]
    current = next((s for s in future if s["start"] <= now < s["end"]), None)

    attributes = {
        "unit_of_measurement": "ct/kWh",
        "friendly_name": "Octopus Energy electricity price (gross)",
        "icon": "mdi:flash",
        "state_class": "measurement",
        "slot_minutes": 15,
        "last_update": fetched_at.isoformat(timespec="seconds"),
        "slots_available": len(future),
        "valid_until": future[-1]["end"].isoformat(timespec="seconds") if future else None,
    }
    if future:
        cheapest = min(future, key=lambda s: s["gross"])
        priciest = max(future, key=lambda s: s["gross"])
        attributes.update(
            {
                "min_price": cheapest["gross"],
                "min_price_start": cheapest["start"].isoformat(timespec="minutes"),
                "max_price": priciest["gross"],
                "max_price_start": priciest["start"].isoformat(timespec="minutes"),
            }
        )
    if current and current["net"] is not None:
        attributes["net_price"] = current["net"]

    attributes["prices"] = [
        {"start": s["start"].isoformat(timespec="minutes"), "price": s["gross"]}
        for s in future
    ]

    state = current["gross"] if current else "unknown"
    set_state(SENSOR_ID, state, attributes)
    log(f"{SENSOR_ID} = {state} ct/kWh ({len(future)} future slots)")


def seconds_until_next_quarter():
    now = time.time()
    return 900 - (now % 900) + 5  # 5 s buffer after the quarter-hour change


def wait_for_next_quarter(slots, fetched_at):
    """Sleep until the next update and restore the sensor if Home Assistant lost it.

    Reuses the prices already fetched, so no Octopus API calls are made here.
    """
    deadline = time.time() + seconds_until_next_quarter()
    reachable = True
    while (remaining := deadline - time.time()) > 0:
        time.sleep(min(SENSOR_CHECK_INTERVAL, remaining))
        if slots is None or time.time() >= deadline:
            continue  # Nothing fetched yet, or the regular update is due now
        try:
            if not sensor_exists(SENSOR_ID):
                log(f"{SENSOR_ID} is missing (Home Assistant restarted?) - publishing it again.")
                publish(slots, fetched_at)
            reachable = True
        except requests.RequestException as exc:
            # Expected while Home Assistant restarts: log once, then keep checking
            if reachable:
                log(f"Home Assistant is not reachable, checking again every minute: {exc}")
            reachable = False


def main():
    if not (EMAIL and PASSWORD and ACCOUNT_NUMBER):
        log("email, password and accountNumber must be set in the app configuration.")
        sys.exit(1)
    if not SUPERVISOR_TOKEN:
        log("SUPERVISOR_TOKEN is missing - set 'homeassistant_api: true' in config.yaml.")
        sys.exit(1)

    slots = None  # Last prices received, kept if a later request fails
    fetched_at = None
    while True:
        try:
            slots = fetch_slots()
            fetched_at = datetime.now(timezone.utc)
            if not slots:
                log("No prices received - is the dynamic tariff active (smart meter installed)?")
            publish(slots, fetched_at)
        except requests.RequestException as exc:
            log(f"Network error: {exc}")
        except Exception as exc:  # noqa: BLE001
            log(f"Error: {exc}")
        wait_for_next_quarter(slots, fetched_at)


if __name__ == "__main__":
    main()
