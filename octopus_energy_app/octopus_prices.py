#!/usr/bin/env python3
"""Octopus Energy Germany: electricity prices for Home Assistant.

Flow (following the Octopus guide "Dynamisch sparen per API"):
1. Obtain a token via the obtainKrakenToken mutation (email + password), valid for 1 hour
2. Send the token in the Authorization header
3. Query the prices via a GraphQL query using the account number:
   - dynamic tariffs: unitRateForecast (15-minute slots for today and tomorrow)
   - all other tariffs: unitRateInformation (one price, or one price per daily time window),
     expanded to slots for today and tomorrow
4. Publish the result as a sensor in Home Assistant
5. Until the next update, check every minute that the sensor still exists and publish it
   again if it is missing (Home Assistant forgets it on every restart)
"""

import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from datetime import time as clock_time
from zoneinfo import ZoneInfo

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
LOCAL_TZ = ZoneInfo("Europe/Berlin")  # Days and tariff time windows follow German local time
CACHE_FILE = os.environ.get("OCTOPUS_CACHE_FILE", "/data/prices.json")
TEMPORARY_API_ERROR = "KT-CT-3956"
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
          id
          validFrom
          validTo
          isRevoked
          product {
            code
            fullName
          }
          unitRateInformation {
            __typename
            ...on SimpleProductUnitRateInformation {
              netUnitRateCentsPerKwh
              latestGrossUnitRateCentsPerKwh
              grossRateInformation {
                date
                grossRate
              }
            }
            ...on TimeOfUseProductUnitRateInformation {
              rates {
                netUnitRateCentsPerKwh
                latestGrossUnitRateCentsPerKwh
                grossRateInformation {
                  date
                  grossRate
                }
                timeslotActivationRules {
                  activeFromTime
                  activeToTime
                }
              }
            }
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
    errors = data.get("errors") or []
    if errors:
        messages = "; ".join(e.get("message", "?") for e in errors)
        codes = [(e.get("extensions") or {}).get("errorCode") for e in errors]
        # A single field can fail while the account data is still usable. A temporary error may
        # hide the dynamic prices, so that one always counts as a failed request.
        if not (data.get("data") or {}).get("account") or TEMPORARY_API_ERROR in codes:
            raise RuntimeError(f"GraphQL error: {messages}")
        log(f"The API returned incomplete data: {messages}")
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


def local_midnight(day):
    """Return the start of a German calendar day in UTC."""
    return datetime.combine(day, clock_time.min, tzinfo=LOCAL_TZ).astimezone(timezone.utc)


def price_window():
    """Return the start of today and the end of tomorrow (German days, in UTC)."""
    today = datetime.now(LOCAL_TZ).date()
    return local_midnight(today), local_midnight(today + timedelta(days=2))


def fetch_agreements():
    """Return the electricity agreements as one list per market location (MaLo)."""
    variables = {"accountNumber": ACCOUNT_NUMBER}
    try:
        data = graphql(PRICE_QUERY, variables, get_token())
    except RuntimeError:
        # Token may have expired or be invalid -> log in again once and retry
        data = graphql(PRICE_QUERY, variables, get_token(force=True))

    account = data.get("account")
    if not account:
        raise RuntimeError("No account found - check the account number (accountNumber).")
    return [
        malo.get("agreements") or []
        for prop in account.get("properties") or []
        for malo in prop.get("electricityMalos") or []
    ]


def validity(agreement):
    """Return the validity period of an agreement; missing dates count as unlimited."""
    start, end = agreement.get("validFrom"), agreement.get("validTo")
    return (
        parse_time(start) if start else datetime.min.replace(tzinfo=timezone.utc),
        parse_time(end) if end else datetime.max.replace(tzinfo=timezone.utc),
    )


def is_dynamic(agreement, cache):
    product = agreement.get("product") or {}
    name = f"{product.get('code')} {product.get('fullName')}".lower()
    return bool(
        agreement.get("unitRateForecast")
        or agreement.get("id") in cache  # Had dynamic prices before
        or "dynamic" in name
    )


def select_agreements(malos, cache, now):
    """Return the agreements of the one market location that the sensor shows.

    With several meters, a dynamic tariff wins, then the agreement that started last.
    """
    candidates = []
    for agreements in malos:
        agreements = [a for a in agreements if not a.get("isRevoked")]
        current = [a for a in agreements if validity(a)[0] <= now < validity(a)[1]]
        if current:
            newest = max(current, key=lambda a: validity(a)[0])
            rank = (is_dynamic(newest, cache), validity(newest)[0])
            candidates.append((rank, agreements))
    if len(candidates) > 1:
        log(f"{len(candidates)} electricity meters with an active tariff found, using one of them.")
    return max(candidates, key=lambda c: c[0])[1] if candidates else []


def forecast_slots(agreement):
    """Return the 15-minute slots of a dynamic tariff."""
    slots = []
    for fc in agreement.get("unitRateForecast") or []:
        info = fc.get("unitRateInformation") or {}
        rates = info.get("rates") or []
        if not rates or rates[0].get("latestGrossUnitRateCentsPerKwh") is None:
            continue
        net = rates[0].get("netUnitRateCentsPerKwh")
        slots.append(
            {
                "start": parse_time(fc["validFrom"]),
                "end": parse_time(fc["validTo"]),
                "gross": float(rates[0]["latestGrossUnitRateCentsPerKwh"]),
                "net": float(net) if net is not None else None,
            }
        )
    return slots


def gross_price(rate, day):
    """Return the gross price of a rate on the given day in ct/kWh."""
    entries = [e for e in rate.get("grossRateInformation") or [] if e.get("grossRate") is not None]
    started = [e for e in entries if e.get("date") and date.fromisoformat(e["date"][:10]) <= day]
    if started:
        return float(max(started, key=lambda e: e["date"])["grossRate"])
    gross = rate.get("latestGrossUnitRateCentsPerKwh")
    if gross is None and entries:
        gross = entries[0]["grossRate"]
    return float(gross) if gross is not None else None


def day_windows(rate, day):
    """Return the periods of a German calendar day (in UTC) in which a rate applies."""
    midnight, next_midnight = local_midnight(day), local_midnight(day + timedelta(days=1))
    windows = []
    for rule in rate.get("timeslotActivationRules") or []:
        if not rule.get("activeFromTime") or not rule.get("activeToTime"):
            continue
        start, end = (
            datetime.combine(day, clock_time.fromisoformat(value), tzinfo=LOCAL_TZ)
            .astimezone(timezone.utc)
            for value in (rule["activeFromTime"], rule["activeToTime"])
        )
        if end == midnight:  # 00:00 as the end means the end of the day
            end = next_midnight
        if start < end:
            windows.append((start, end))
        else:  # Window across midnight, e.g. 21:00 to 02:00
            windows += [(midnight, end), (start, next_midnight)]
    return windows


def tariff_slots(agreement, days):
    """Return the slots of a fixed or time-of-use tariff, one per price period and day."""
    info = agreement.get("unitRateInformation") or {}
    rates = info.get("rates")
    slots = []
    for day in days:
        midnight, next_midnight = local_midnight(day), local_midnight(day + timedelta(days=1))
        if rates is None:
            periods = [(info, [(midnight, next_midnight)])]
        else:
            periods = [(rate, day_windows(rate, day)) for rate in rates]
        periods = [(r, gross_price(r, day), w) for r, w in periods]
        edges = {midnight, next_midnight}
        edges.update(edge for _, _, windows in periods for window in windows for edge in window)
        edges = sorted(edges)
        day_slots = []
        for start, end in zip(edges, edges[1:]):
            match = next(
                ((r, g) for r, g, windows in periods if any(a <= start < b for a, b in windows)),
                None,
            )
            if match is None or match[1] is None:
                continue
            rate, gross = match
            net = rate.get("netUnitRateCentsPerKwh")
            net = float(net) if net is not None else None
            last = day_slots[-1] if day_slots else None
            if last and last["end"] == start and (last["gross"], last["net"]) == (gross, net):
                last["end"] = end
            else:
                day_slots.append({"start": start, "end": end, "gross": gross, "net": net})
        slots += day_slots
    for slot in slots:
        slot["start"] = slot["start"].astimezone(LOCAL_TZ)
        slot["end"] = slot["end"].astimezone(LOCAL_TZ)
    return slots


def load_cache():
    """Return the stored dynamic prices as {agreement id: slots}."""
    try:
        with open(CACHE_FILE, encoding="utf-8") as file:
            stored = json.load(file)
        return {
            agreement_id: [
                {**s, "start": parse_time(s["start"]), "end": parse_time(s["end"])} for s in slots
            ]
            for agreement_id, slots in stored.items()
        }
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        log(f"Stored prices could not be read, starting without them: {exc}")
        return {}


def save_cache(cache):
    try:
        with open(f"{CACHE_FILE}.tmp", "w", encoding="utf-8") as file:
            json.dump(cache, file, default=lambda value: value.isoformat())
        os.replace(f"{CACHE_FILE}.tmp", CACHE_FILE)
    except OSError as exc:
        log(f"Prices could not be stored: {exc}")


def fetch_slots():
    """Return the slots of today and tomorrow sorted by time.

    Dynamic prices are also stored on disk, so today's past slots stay available after a
    restart even if the API no longer returns them.
    """
    now = datetime.now(timezone.utc)
    window_start, window_end = price_window()
    today = window_start.astimezone(LOCAL_TZ).date()
    cache = load_cache()
    new_cache = {}
    slots = []
    agreements = select_agreements(fetch_agreements(), cache, now)
    for agreement in sorted(agreements, key=lambda a: validity(a)[0]):
        valid_from, valid_to = validity(agreement)
        valid_from, valid_to = max(valid_from, window_start), min(valid_to, window_end)
        if valid_from >= valid_to:
            continue
        if is_dynamic(agreement, cache):
            # The API prices replace stored ones with the same start
            known = {s["start"]: s for s in cache.get(agreement.get("id"), [])}
            known.update({s["start"]: s for s in forecast_slots(agreement)})
            found = [s for s in known.values() if window_start <= s["start"] < window_end]
            new_cache[agreement.get("id")] = found
        else:
            found = tariff_slots(agreement, [today, today + timedelta(days=1)])
        # A later agreement replaces an earlier one from its first day on
        slots = [{**s, "end": min(s["end"], valid_from)} for s in slots if s["start"] < valid_from]
        slots += [
            {**s, "start": max(s["start"], valid_from), "end": min(s["end"], valid_to)}
            for s in found
            if s["start"] < valid_to and s["end"] > valid_from
        ]
    if new_cache != cache:
        save_cache(new_cache)
    return sorted(slots, key=lambda s: s["start"])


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
    """One entity: state = current gross price, attribute 'prices' = all slots of today
    (from midnight, German time) and the known future slots.

    Home Assistant records the state (current price) in its history. The attributes are
    kept compact (below Home Assistant's 16 KB limit for stored attributes).
    """
    now = datetime.now(timezone.utc)
    visible = [s for s in slots if s["end"] > price_window()[0]]
    future = [s for s in visible if s["end"] > now]
    current = next((s for s in future if s["start"] <= now < s["end"]), None)

    lengths = {round((s["end"] - s["start"]) / timedelta(minutes=1)) for s in visible}

    attributes = {
        "unit_of_measurement": "ct/kWh",
        "friendly_name": "Octopus Energy electricity price (gross)",
        "icon": "mdi:flash",
        "state_class": "measurement",
        "slot_minutes": lengths.pop() if len(lengths) == 1 else None,  # None: lengths differ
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
        for s in visible
    ]

    state = current["gross"] if current else "unknown"
    set_state(SENSOR_ID, state, attributes)
    log(f"{SENSOR_ID} = {state} ct/kWh ({len(visible)} slots, {len(future)} upcoming)")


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
                log(
                    "No prices found - is there an active electricity tariff? "
                    "A dynamic tariff also needs a smart meter."
                )
            publish(slots, fetched_at)
        except requests.RequestException as exc:
            log(f"Network error: {exc}")
        except Exception as exc:  # noqa: BLE001
            log(f"Error: {exc}")
        wait_for_next_quarter(slots, fetched_at)


if __name__ == "__main__":
    main()
