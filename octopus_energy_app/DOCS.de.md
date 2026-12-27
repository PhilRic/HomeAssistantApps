# Octopus Energy API Reader

[English](./DOCS.md) | **Deutsch**

Liest deine Strompreise über die API von Octopus Energy Germany aus und stellt sie als einen Sensor
in Home Assistant bereit.

> **Nur der dynamische Tarif (dynamicOctopus) wurde mit einem echten Konto getestet.** Festpreis-
> und Zeitfenstertarife wie Octopus Go und Heat sind ungetestet. Vergleiche die Preise mit deinem
> Vertrag, bevor du dich auf sie verlässt.

[Änderungsprotokoll](./CHANGELOG.de.md)

## Voraussetzungen

- Ein Konto bei Octopus Energy Germany mit einem aktiven Stromtarif.
- Für **dynamicOctopus** ein eingebauter Smart Meter. Ohne ihn liefert die API keine dynamischen
  Preise und der Sensor bleibt auf `unknown`.
- Die E-Mail-Adresse und das Passwort deines Kontos sowie deine Kundennummer (beginnt mit `A-`).

Die API ist nur für den privaten Gebrauch gedacht. Gib dein Passwort nicht weiter.

## Unterstützte Tarife

| Tarif | Abschnitte in `prices` |
| --- | --- |
| dynamicOctopus | 15-Minuten-Abschnitte |
| Zeitfenster, z. B. Octopus Go oder Heat | Ein Abschnitt pro Preiszeitraum, um Mitternacht geteilt |
| Festpreis | Ein Abschnitt pro Tag |

Die Unterstützung für Festpreis- und Zeitfenstertarife ist ungetestet und beruht auf dem API-Schema und auf der Integration
[octopus_germany](https://github.com/thecem/octopus_germany).

- **Intelligent Octopus:** Der Sensor zeigt den Vertragspreis. Boni oder günstigere Preise für das
  intelligente Laden sind nicht enthalten.
- **Variable Netzentgelte** (§ 14a, Modul 3) sind nicht enthalten.
- **Mehrere Zähler:** Der Sensor zeigt nur einen Zähler. Zuerst wird ein dynamischer Tarif
  verwendet, sonst der Vertrag, der zuletzt begonnen hat. Im Protokoll steht, ob mehr als ein Zähler
  gefunden wurde.

## Konfiguration

| Option | Beschreibung |
| --- | --- |
| `email` | E-Mail-Adresse deines Octopus-Energy-Kontos |
| `password` | Passwort deines Octopus-Energy-Kontos |
| `accountNumber` | Deine Kundennummer, z. B. `A-12345678` |

Die App braucht Zugriff auf die API von Home Assistant (`homeassistant_api: true` in `config.yaml`).
Sonst kann sie den Sensor nicht anlegen und beendet sich mit einer Fehlermeldung im Protokoll.

## Der Sensor

Die App legt eine Entität an: `sensor.octopus_energy_price_forecast`

- **Status:** der aktuelle Bruttopreis in ct/kWh. Home Assistant zeichnet ihn im Verlauf auf und
  erstellt daraus Langzeitstatistiken.
- **Attribute:**

| Attribut | Beschreibung |
| --- | --- |
| `prices` | Liste aller Abschnitte von heute Mitternacht (deutsche Zeit) bis zum letzten bekannten Preis, jeweils mit `start` und `price` (brutto, ct/kWh). Ein Abschnitt gilt bis zum Beginn des nächsten, der letzte bis `valid_until` |
| `net_price` | Nettopreis des aktuellen Abschnitts |
| `min_price`, `min_price_start` | Günstigster Abschnitt ab jetzt, einschließlich des aktuellen |
| `max_price`, `max_price_start` | Teuerster Abschnitt ab jetzt, einschließlich des aktuellen |
| `slots_available` | Anzahl der Abschnitte ab jetzt, einschließlich des aktuellen |
| `valid_until` | Ende des letzten bekannten Abschnitts |
| `slot_minutes` | Länge der Abschnitte in Minuten (15 bei dynamicOctopus), leer bei unterschiedlich langen Abschnitten |
| `last_update` | Zeitpunkt, zu dem die Preise zuletzt von Octopus abgerufen wurden |

## Aktualisierung

Die App fragt die API alle 15 Minuten ab, kurz nach jeder Viertelstunde. Das API-Token wird
automatisch erneuert. Die dynamicOctopus-Preise für den nächsten Tag werden am späten Nachmittag
veröffentlicht. Sie erscheinen mit der nächsten Aktualisierung danach im Sensor.

Wenn eine Abfrage fehlschlägt, schreibt die App eine Meldung ins Protokoll, behält die letzten Werte
und versucht es zur nächsten Viertelstunde erneut.

Die dynamicOctopus-Preise werden außerdem im Datenordner der App gespeichert. Die vergangenen
Abschnitte von heute bleiben deshalb nach einem Neustart erhalten, auch wenn Octopus sie nicht mehr
liefert.

Zwischen den Aktualisierungen prüft die App jede Minute, ob der Sensor in Home Assistant noch
vorhanden ist, und legt ihn neu an, falls er fehlt. Dabei werden die bereits abgerufenen Preise
verwendet.

## Beispiele

Günstigster kommender Abschnitt:

```yaml
{{ state_attr('sensor.octopus_energy_price_forecast', 'min_price_start') }}
```

Diagramm der kommenden dynamicOctopus-Preise mit der ApexCharts-Karte (über HACS installiert,
ungetestetes Beispiel). Für den ganzen heutigen Tag verwende `graph_span: 48h` und `start: day`:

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

Diagramm für Tarife mit längeren Abschnitten, als Stufen gezeichnet (ungetestetes Beispiel):

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Strompreis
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

## Hinweise

- Der Sensor wird über die API von Home Assistant angelegt und hat keine eindeutige ID. Nach einem
  Neustart von Home Assistant fehlt er, bis die App ihn wieder anlegt, meist innerhalb einer Minute.
- Das Attribut `prices` wird bei jeder Statusänderung gespeichert und vergrößert die Datenbank. Wenn
  das ein Problem ist, übernimm nur den Status in einen Template-Sensor und schließe diese Entität
  vom Recorder aus.
- Octopus kann den Aufbau der Preisdaten ändern. Wenn der Sensor nicht mehr aktualisiert wird, sieh
  im Protokoll der App nach.

## Haftungsausschluss

Diese App ist inoffiziell und steht in keiner Verbindung zu Octopus Energy. Sie wird ohne Gewähr
bereitgestellt.
