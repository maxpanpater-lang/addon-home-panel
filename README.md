# Home Panel 2.0 Community · Beta 1
Eigenständige Weiterentwicklung der Add-on-Konfiguration von [hassio-addons/addon-home-panel](https://github.com/hassio-addons/addon-home-panel/tree/367ed2e3979acbea12ecdd042ae687d40dc5c5bc). Siehe UPSTREAM.md und LICENSE.md. Kein offizielles Release. Der bisherige Download von timmo001/home-panel v2.11.6 wird durch ein neues Frontend und einen Python-Dienst ersetzt. Keine Übernahme alter Layouts. Der alte rootfs-Ordner im Fork wird nicht ins Image kopiert.

## Testen
home-panel/index.html lokal öffnen für eine Demo mit Beispieldaten. Favoriten werden im Browser gespeichert.

## Home Assistant OS (amd64 oder aarch64)
Den Ordner home-panel aus diesem Repository nach /addons/home-panel kopieren, sofern der Zielordner frei ist. App-Store neu laden, unter lokalen Apps Home Panel 2.0 Community installieren. Optionen mit eigenen Entity-IDs befüllen, speichern und starten. Nach Änderungen neu starten.

```yaml
entities:
  - sensor.wohnzimmer_temperatur
  - light.wohnzimmer
controls:
  - light.wohnzimmer
```

Die Liste entities bestimmt die Anzeige. Leere Listen geben nichts frei. controls erlaubt zusätzlich An/Aus für gelistete light-, switch- und fan-Entitäten. Nur vertrauenswürdigen Benutzern Zugriff geben. Alle Panel-Nutzer teilen die Freigaben des Dienstes. Der Dienst liest die Zustände über die Supervisor-API alle fünf Sekunden pro geöffnetem Panel und filtert serverseitig. Nur Ingress, kein offener Host-Port. Kein manuell einzutragender Token. Keine Kameras, kein Layouteditor, keine automatische Migration. Docker-Build und echter HA-Betrieb noch ungetestet.
