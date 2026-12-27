# Änderungsprotokoll

[English](./CHANGELOG.md) | **Deutsch**

## 0.2.0

- Unterstützt neben dynamicOctopus auch Festpreistarife und Tarife mit täglichen Zeitfenstern (zum
  Beispiel Octopus Go und Heat). Das ist nicht mit einem echten Konto dieser Tarife getestet.
- **Geändert:** Das Attribut `prices` beginnt jetzt heute um Mitternacht (deutsche Zeit) und enthält
  auch die vergangenen Abschnitte von heute. `min_price`, `max_price` und `slots_available`
  berücksichtigen weiterhin nur den aktuellen und die kommenden Abschnitte.
- Festpreis- und Zeitfenstertarife haben einen Abschnitt pro Preiszeitraum statt
  15-Minuten-Abschnitten. `slot_minutes` ist leer, wenn die Abschnitte unterschiedlich lang sind.
- Dynamische Preise werden im Datenordner der App gespeichert. So bleiben die vergangenen Abschnitte
  von heute nach einem Neustart erhalten.
- Es werden nur Verträge verwendet, die heute oder morgen gültig sind. Bei mehreren Stromzählern
  zeigt der Sensor einen davon (zuerst einen dynamischen Tarif, sonst den neuesten Vertrag).
- Die Dokumentation gibt es jetzt auch auf Deutsch.

## 0.1.2

- Home Assistant lädt jetzt ein fertiges Image herunter, statt die App auf deinem Gerät zu bauen.
  Die App selbst funktioniert wie zuvor.

## 0.1.1

- Prüft jede Minute, ob `sensor.octopus_energy_price_forecast` noch vorhanden ist, und legt ihn neu
  an, falls er fehlt, zum Beispiel nach einem Neustart von Home Assistant. Dabei werden die bereits
  abgerufenen Preise verwendet, es gibt keine zusätzlichen Anfragen an die Octopus-API.
- `last_update` ist jetzt der Zeitpunkt, zu dem die Preise von Octopus abgerufen wurden.

## 0.1.0

- Erste Version.
- Meldet sich an der API von Octopus Energy Germany an und liest die 15-Minuten-Bruttopreise
  (`unitRateForecast`).
- Stellt einen Sensor bereit, `sensor.octopus_energy_price_forecast`:
  - Status: aktueller Bruttopreis in ct/kWh
  - Attribut `prices`: alle kommenden Abschnitte
  - weitere Attribute: Nettopreis, günstigster und teuerster Abschnitt, Gültigkeit, letzte
    Aktualisierung
- Aktualisiert alle 15 Minuten und erneuert das API-Token automatisch.
