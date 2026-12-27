# Home-Assistant-Apps

[English](./README.md) | **Deutsch**

Eine Sammlung von Apps für Home Assistant. Füge dieses Repository einmal hinzu und installiere
dann die gewünschten Apps aus dem App-Store.

## Apps in diesem Repository

| App | Beschreibung |
| --- | --- |
| [Octopus Energy API Reader](#octopus-energy-api-reader) | Stellt deinen aktuellen Strompreis von Octopus Energy sowie die Preise für heute und morgen als `sensor.octopus_energy_price_forecast` bereit. |

Jede App hat einen eigenen Ordner mit Dokumentation und Änderungsprotokoll.

## Installation

1. Füge dieses Repository zu deinem Home Assistant hinzu:

   [![Dieses Repository zu Home Assistant hinzufügen.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FPhilRic%2FHomeAssistantApps)

   Falls die Schaltfläche nicht funktioniert, öffne **Einstellungen → Apps → App-Store**, wähle im
   Drei-Punkte-Menü **Repositories** und füge diese URL hinzu:
   `https://github.com/PhilRic/HomeAssistantApps`
2. Lade den Store neu, öffne die gewünschte App und klicke auf **Installieren**.
3. Fülle den Tab **Konfiguration** der App aus und starte sie. Die nötigen Optionen stehen in der
   Dokumentation der App.

Die genauen Menünamen können je nach Home-Assistant-Version abweichen.

## Octopus Energy API Reader

Liest deine Strompreise über die API von Octopus Energy Germany aus und stellt sie als Sensor
bereit. Unterstützt dynamicOctopus (15-Minuten-Preise), Tarife mit Zeitfenstern wie Octopus Go und
Heat sowie Festpreise.

> **Nur der dynamische Tarif (dynamicOctopus) wurde mit einem echten Konto getestet.** Festpreis-
> und Zeitfenstertarife wie Octopus Go und Heat sind ungetestet. Vergleiche die Preise mit deinem
> Vertrag, bevor du dich auf sie verlässt.

[Dokumentation](./octopus_energy_app/DOCS.de.md) · [Änderungsprotokoll](./octopus_energy_app/CHANGELOG.de.md)

> **Inoffizielles Projekt.** Diese App steht in keiner Verbindung zu Octopus Energy und wird von
> Octopus Energy weder empfohlen noch unterstützt. Octopus Energy ist eine Marke des jeweiligen
> Inhabers.

**Voraussetzungen**

- Ein Konto bei Octopus Energy Germany mit einem aktiven Stromtarif. Für **dynamicOctopus** muss
  außerdem ein Smart Meter eingebaut sein, sonst liefert die API keine Preise.
- Deine Octopus-Energy-Zugangsdaten (E-Mail-Adresse und Passwort) und deine Kundennummer (sie
  beginnt mit `A-`).

**Wichtige Hinweise**

- Die API ist nur für den **privaten Gebrauch** gedacht. Gib dein Passwort nie weiter und trage nie
  fremde Zugangsdaten ein.
- Deine Zugangsdaten werden in deiner eigenen Home-Assistant-Konfiguration gespeichert. Sie werden
  nur an die API von Octopus Energy gesendet.
- Octopus kann den Aufbau der Preisdaten ändern. Wenn der Sensor nicht mehr aktualisiert wird, sieh
  im Protokoll der App nach.

## Lizenz

Siehe die Datei [LICENSE](./LICENSE) in diesem Repository.
