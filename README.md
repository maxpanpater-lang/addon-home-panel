# Home Panel 2.0.0 Community

Ein lokales Dashboard für Home Assistant mit Raumansicht, Geräteauswahl, Verlaufskurven und Kiosk-Modus. Die App läuft über Ingress auf amd64 und aarch64. Sie ändert keine bestehenden Home-Assistant-Dashboards.

## Installation

1. Im App-Store von Home Assistant unter **Repositorys** die Adresse `https://github.com/maxpanpater-lang/addon-home-panel` hinzufügen.
2. **Home Panel 2.0 Community** installieren. Der Supervisor baut das Image lokal. Für den Build braucht er Zugang zu Docker Hub und PyPI.
3. In der Konfiguration feste Entitäten eintragen oder die Geräteerkennung für vertrauenswürdige Nutzer aktivieren. Speichern und die App starten. Nach Optionsänderungen die App neu starten.
4. Über **Benutzeroberfläche öffnen** das Panel aufrufen. Optional die Verknüpfung in der Seitenleiste einschalten.

## Zugriff

Alle Personen mit Panel-Zugang teilen dieselben Freigaben, die Geräteauswahl und eine gemeinsame Layoutvorlage. Es gibt keine getrennten Benutzerrollen im Panel. Zugriff nur vertrauenswürdigen Personen gewähren. Für die HA-API verwendet der Dienst das Supervisor-Token serverseitig. Manuelle Zugangsdaten sind nicht erforderlich.

```yaml
discovery: false
entities: []
controls: []
pictures: []
```

- **entities** bestimmt die festen Entitäten. Die Liste bleibt bei Änderungen im Gerätedialog erhalten.
- **discovery** erlaubt allen Panel-Nutzern, Namen, IDs, Räume und Verfügbarkeit unterstützter Entitäten zu sehen. Über **Geräte** lassen sich bis zu 250 zusätzliche Entitäten für alle auswählen. Bei deaktivierter Erkennung blendet die App diese Auswahl aus.
- **controls** erlaubt nur explizit aufgeführte feste Entitäten. Licht, Schalter und Ventilatoren unterstützen Ein und Aus. Saugroboter unterstützen je nach Integration Start, Pause und Rückkehr. Für Wake-on-LAN muss die feste Button-ID auf `_wake_on_lan` enden. Bei einem Upgrade bestehende Freigaben vorab prüfen.
- **pictures** erlaubt Standbilder fester Kamera-Entitäten auf Abruf. Es gibt keinen Videostream. Ohne Freigabe zeigt die Kachel nur den Zustand.

## Bedienung

**Layout** öffnet die Bearbeitung. Per Ziehen oder Pfeiltasten die Reihenfolge ändern, Anzeigenamen und Kachelbreite anpassen. Bei PC-Kacheln den Leistungssensor überprüfen. Eine automatische Zuordnung nach Namen kann ungenau sein. CPU- und GPU-Daten benötigen passende Sensoren in Home Assistant.

**Einstellungen** speichert eine gemeinsame Vorlage im Add-on. Auf weiteren Geräten die Vorlage bewusst laden. Die lokale Auswahl von Akzentfarbe, Nachtmodus und Kiosk bleibt gerätespezifisch. Der JSON-Export enthält private Entitäts-IDs und Namen. Exportdateien privat aufbewahren. Vor einem Update ein App-Backup erstellen. Bei Problemen die letzte funktionierende Version aus dem Backup wiederherstellen und die Oberfläche neu laden.

**Kiosk** reduziert die Bedienelemente im Panel. Die Home-Assistant-Navigation, die Bildschirmsperre und der Ruhezustand des Geräts bleiben unter Kontrolle des Browsers und des Betriebssystems. Eine bewegte Uhr lässt sich nach 1, 5 oder 15 Minuten einblenden. Antippen führt zurück. Der Nachtmodus dimmt das Panel von 22 bis 6 Uhr nach Gerätezeit.

**Live** bedeutet, dass der Python-Dienst Zustandsänderungen über die WebSocket-API von Home Assistant empfängt. Die Oberfläche wartet über Ingress auf Änderungen. Bei Verbindungsproblemen wechselt der Dienst zur HTTP-Abfrage und versucht, die Live-Verbindung wiederherzustellen. Die Verlaufskurven nutzen aufgezeichnete Sensorzustände für 1, 6 oder 24 Stunden. Ohne Recorder-Daten fehlen Messwerte. Die App aktualisiert den Verlaufscache nach zwei Minuten. Leistungswerte verschiedener Zähler können sich überschneiden.

## Entwicklung und Herkunft

Zum Testen im Ordner `home-panel` den Befehl `python -m unittest -v test_panel` ausführen. Die Tests simulieren Home Assistant. Die lokal geöffnete `index.html` zeigt Beispieldaten.

Dieser Community-Fork führt die [ursprüngliche Add-on-Konfiguration](https://github.com/hassio-addons/addon-home-panel/tree/367ed2e3979acbea12ecdd042ae687d40dc5c5bc) mit eigener Oberfläche und eigenem Python-Dienst weiter. Das alte rootfs wird nicht ins Image kopiert. Layouts der früheren timmo001-Anwendung werden nicht importiert. Siehe [UPSTREAM.md](UPSTREAM.md) und [LICENSE.md](LICENSE.md).
