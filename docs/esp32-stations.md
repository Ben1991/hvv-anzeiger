# Haltestellen und Routen für ESP32/CYD einstellen

Das eigenständige Profil `hvv-cyd` fragt Geofox direkt ab. Nach der einmaligen
Aktivierung kannst du Haltestellen und Routen am Handy oder Computer im selben
privaten WLAN ändern. Gespeicherte Einstellungen bleiben im Flash des CYD und
überstehen Neustarts. Ein Pi, Home Assistant, Cloud-Dienst oder Firmware-Upload
für normale Änderungen ist nicht erforderlich.

## Im Browser konfigurieren

Voraussetzung: Führe zuerst die [CYD-Ersteinrichtung](esp32-setup.md#schnellstart-für-windows-cyd-einrichten-und-flashen)
aus. Dabei entstehen das private `esphome/secrets.yaml` und das lokale Profil
`esphome/hvv-cyd.local.yaml`. Die Browserseite ist nach der Einrichtung
verfügbar. Wenn du kein eigenes Webpasswort konfigurierst, verwendet die
Firmware das gemeinsame Standardpasswort `hvv-anzeiger`. Ändere es möglichst
vor dem ersten Login: Der Gerätezugriff ist nur für dein privates WLAN gedacht
und Basic-Auth über HTTP verschlüsselt das Passwort nicht.

- **Benutzername** `cyd`
- **Passwort** `hvv-anzeiger`, solange du kein eigenes Passwort konfiguriert
  hast; andernfalls dein Wert von `cyd_web_password` in `esphome/secrets.yaml`.

1. Lege in deiner privaten Datei `esphome/secrets.yaml` einen Eintrag
   `cyd_web_password` mit einem eigenen Passwort aus 12 bis 64 druckbaren
   ASCII-Zeichen an. Mindestens 16 zufällige Zeichen sind empfehlenswert.
   Ersetze im Beispiel den Platzhalter durch dein Passwort. Dieses Webpasswort
   ist getrennt vom WLAN-Passwort und den Geofox-Zugangsdaten.

   ```yaml
   cyd_web_password: "DEIN_EIGENES_PASSWORT"
   ```

2. Ergänze unter dem vorhandenen Abschnitt `substitutions:` in
   `esphome/hvv-cyd.local.yaml` den Verweis auf das Passwort. Ohne diese Zeile
   verwendet die Firmware weiterhin das Standardpasswort.

   ```yaml
   substitutions:
     hvv_cyd_web_password: !secret cyd_web_password
   ```

   Baue und übertrage die Firmware mit dem üblichen
   [CYD-Updateablauf](esp32-setup.md#firmware-aktualisieren). Das ist bei
   jeder Passwortänderung nötig. Die Webseite zeigt einen Hinweis, solange
   das Standardpasswort aktiv ist; nach dem Flashen mit eigenem Passwort
   verschwindet er.
3. Verbinde dein Handy oder deinen Computer mit demselben privaten WLAN wie das
   CYD. Öffne `http://hvv-cyd.local:8080` oder `http://<CYD-IPv4-Adresse>:8080`
   (zum Beispiel `http://192.168.1.50:8080`). Melde dich mit Benutzername
   `cyd` und dem Webpasswort aus `secrets.yaml` an. IPv6-Verbindungen werden
   abgewiesen. Verwende keine Router-Portfreigabe und keinen öffentlichen
   Tunnel.
4. Klicke auf **Haltestelle hinzufügen**, suche den Namen und wähle den Treffer
   mit dem richtigen Ort. Bei gleichnamigen Haltestellen musst du den Ort
   ausdrücklich auswählen. Offizieller Name, Ort und Geofox-Kennung werden aus
   dem Treffer übernommen; eine Kennung musst du nicht selbst suchen.
5. Das **Anzeige-Kürzel** ist optional: lasse es leer oder trage bis zu drei
   Buchstaben/Ziffern ein, die neben den Abfahrten erscheinen sollen, z. B.
   `AL`. Klicke auf **Verfügbare Linien laden** und wähle eine Linie. Wähle
   dann den Filter **Richtung**, um einen Linienast auszuwählen, oder
   **Zielstation**, um Fahrten zu einem bestimmten Halt zu filtern. Jede Route
   enthält genau eine Linie und genau einen Filter. Mit **Route hinzufügen**
   und **Haltestelle hinzufügen** legst du weitere Einträge an. Möglich sind
   bis zu vier Haltestellen mit je acht Routen. Die Hilfetexte erklären jedes
   Eingabefeld.
6. Klicke auf **Speichern**. Während des Schreibens zeigt die Seite den Status
   an. Erst **Gespeichert** bestätigt die Übernahme. Bei einem Fehler bleiben
   deine Eingaben im Formular; prüfe das WLAN und klicke erneut auf
   **Speichern**. Bei einer Geofox-Wartezeit wird **Wiederholen** nach Ablauf
   der angezeigten Pause freigeschaltet. Prüfe danach die Abfahrten am CYD.

### Screenshots: Speichern und Fehlerfall

Die Bilder stammen aus dem automatisierten Browser-Ende-zu-Ende-Test. Sie
zeigen Beispieldaten (Altona, Hamburg, Linien 21 und 22) und simulierte
Geräteantworten, keine aktuelle Live-Konfiguration. Im Fehlerfall bleiben die
eingegebenen Haltestellen und Routen im Formular erhalten.

<details>
<summary>Erfolgreich gespeichert</summary>

![CYD-Konfiguration nach erfolgreichem Speichern](screenshots/cyd-config-happy.png)

</details>

<details>
<summary>Speichern fehlgeschlagen, Eingaben erhalten</summary>

![CYD-Konfiguration nach fehlgeschlagenem Speichern mit erhaltenen Eingaben](screenshots/cyd-config-unhappy.png)

</details>

Die Seite zeigt Geofox-Kennungen und technische Antworten nicht an.
Geofox-Zugangsdaten bleiben in der Firmware. Das CYD spricht Geofox direkt
über HTTPS mit Zertifikatsprüfung an. Suchanfragen werden gebündelt und
nacheinander gesendet. Der Gerätezugriff ist auf private IPv4-Adressen im
selben WLAN-Subnetz beschränkt; native IPv6-Verbindungen werden abgewiesen.
Basic-Auth über HTTP schützt nicht gegen Mitlesen in einem nicht
vertrauenswürdigen WLAN. Verwende daher nur dein privates WLAN ohne
Gastnetz-Weiterleitung, Portfreigabe oder Tunnel.

Ein bisheriges YAML-Profil wird beim ersten Öffnen als Ausgangspunkt angezeigt.
Haltestellen und Kürzel bleiben erhalten; für jede Route wählst du Linie und
Filter einmal aus den aktuellen Geofox-Vorschlägen neu aus. Beim ersten
bestätigten **Speichern** schreibt das Gerät die Auswahl dauerhaft in seinen
Flash. Danach hat diese gespeicherte Auswahl Vorrang vor
`hvv_stations_json`. Das YAML-Profil bleibt als Ersteinrichtungs- und
Ersteinrichtungsquelle verfügbar. Entfernst du die Passwort-Substitution und
überträgst die Firmware erneut, bleibt der Webzugang mit dem Standardpasswort
`hvv-anzeiger` aktiv. Bereits im Browser gespeicherte Haltestellen bleiben im
Flash und haben weiter Vorrang vor `hvv_stations_json`; das erneute Flashen
allein setzt sie nicht zurück.

Um tatsächlich wieder mit den YAML-Startwerten zu beginnen, lösche den
gesamten Flash und spiele die Firmware anschließend per USB neu auf. Dabei
werden auch die Firmware und alle Geräteeinstellungen gelöscht; OTA ist danach
nicht möglich, bis die Firmware per USB wieder installiert wurde. Ersetze
`COM4` durch den CYD-Port im Windows-Geräte-Manager:

```powershell
.\.venv-esphome\Scripts\python.exe -m esptool --chip esp32 --port COM4 erase-flash
.\.venv-esphome\Scripts\python.exe -m esphome run esphome/hvv-cyd.local.yaml --device COM4
```

Der zweite Befehl baut das lokale Profil neu und flasht es über USB. Deine
privaten YAML- und Secrets-Dateien bleiben dabei erhalten. Danach nutzt das CYD
wieder `hvv_stations_json` als Ausgangswert.

## Eine Haltestelle eintragen (YAML)

Für die erste Einrichtung kannst du die mitgelieferten Haltestellen zum Testen
verwenden. Für eine eigene Haltestelle brauchst du ihre Geofox-Kennung. Das ist
eine Nummer mit Präfix wie `Master:82015` für Recknitzstraße in Hamburg.
Übernimm die bestätigte Kennung aus einer vorhandenen HVV-Anzeiger-Konfiguration
oder aus den Geofox-Haltestellendaten.

1. Öffne im Explorer den Projektordner und darin den Ordner **esphome**.
   Kopiere `hvv-cyd.local.yaml` als Sicherung in einen privaten Ordner.
2. Öffne das Original per Rechtsklick mit **Editor**. Drücke **Strg+F**
   und suche nach `hvv_stations_json:`.
3. Ersetze die ganze Zeile durch das folgende Beispiel. Behalte die beiden
   Leerzeichen am Zeilenanfang bei. Die einfachen Anführungszeichen um die
   eckigen Klammern gehören mit in die Datei.

```yaml
  hvv_stations_json: '[{"name":"Recknitzstraße","city":"Hamburg","id":"Master:82015","label":"R","routes":[]}]'
```

4. Ersetze den Namen, den Ort, die bestätigte Kennung und das Kürzel zwischen
   den doppelten Anführungszeichen. Mit `"routes":[]` werden alle Linien der
   Haltestelle berücksichtigt. Speichere mit **Strg+S**.
5. Übertrage die Änderung per USB mit dem
   [Befehl aus der Einrichtung](esp32-setup.md#3-validieren-bauen-und-übertragen).
   Nach dem Neustart sollte das neue Kürzel neben den Abfahrten erscheinen.
   Bei einem YAML-Fehler prüfe die Einrückung und Anführungszeichen. Bei
   Status `ok` ohne Abfahrten prüfe Stations-ID, Linie und Ziel. Wenn die alte
   Auswahl weiter angezeigt wird, prüfe, ob du das lokale Profil für das
   richtige Gerät übertragen hast. Du kannst die Sicherung zurückkopieren.

## Mehrere Haltestellen oder bestimmte Linien

Das Setup erzeugt `esphome/hvv-cyd.local.yaml`. Diese Datei wird von Git
ignoriert und bleibt bei Updates erhalten. Darin liegt `hvv_stations_json` als
JSON-Array. Die Firmware kann höchstens vier Haltestellen und fünf Abfahrten
anzeigen. Eine Haltestelle benötigt einen verifizierten Geofox-Schlüssel wie
`Master:82015`, den du im YAML-Profil direkt einträgst.
Linien- und Zielfilter stehen unter `routes`. Eine leere `routes`-Liste zeigt
alle Geofox-Abfahrten dieser Haltestelle. Das `label` ist das ein- bis
dreibuchstabige Kürzel auf dem Display.

Beispiel für eine temporäre Datei `$env:TEMP\hvv-stations.json`:

```json
[
  {
    "name": "Recknitzstraße",
    "city": "Hamburg",
    "id": "Master:82015",
    "label": "R",
    "routes": [
      {"line": "21", "destination": "U Niendorf Nord"}
    ]
  }
]
```

Haltestellen-ID, Linienbezeichnung und Ziel müssen zu Geofox passen. Bei einer
mehrdeutigen Haltestelle erst die genaue Stadt/Adresse oder eine bestätigte
Geofox-ID ermitteln. IDs nicht aus ähnlich klingenden Haltestellennamen raten.

## Vorschau und Änderung

Im Repository-Ordner die Haltestellen prüfen. Die Vorschau verändert weder das
Profil noch Zugangsdaten und gibt den aktuellen SHA-256-Wert des Profils aus:

```powershell
py -3 .\scripts\update_esphome_stations.py `
  --profile .\esphome\hvv-cyd.local.yaml `
  --stations-file "$env:TEMP\hvv-stations.json"
```

Die Vorschau anhand des gewünschten JSON-Arrays prüfen. Danach dieselbe
Änderung mit dem SHA-256-Wert aus der Vorschau schreiben lassen. Das Skript
lehnt die Änderung ab, falls sich das lokale Profil inzwischen geändert hat;
vor dem Schreiben legt es eine zeitgestempelte Sicherung an:

```powershell
py -3 .\scripts\update_esphome_stations.py `
  --profile .\esphome\hvv-cyd.local.yaml `
  --stations-file "$env:TEMP\hvv-stations.json" `
  --expected-sha256 "SHA256_AUS_DER_VORSCHAU" `
  --write
```

Ersetze `SHA256_AUS_DER_VORSCHAU` durch den ausgegebenen Wert. Bei einer
abweichenden Prüfsumme wiederhole die Vorschau mit dem aktuellen Profil.
Wenn die JSON-Datei nicht gefunden wird, prüfe den Dateinamen mit
`Test-Path "$env:TEMP\hvv-stations.json"`.

## Firmware prüfen und übertragen

Zuerst nur konfigurieren und bauen:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-esphome.ps1 -Profile hvv-cyd
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-esphome.ps1 -Profile hvv-cyd -Build
```

Wenn das CYD im selben LAN erreichbar ist, ESPHome-OTA verwenden:

```powershell
& .\.venv-esphome\Scripts\python.exe -m esphome upload `
  .\esphome\hvv-cyd.local.yaml --device hvv-cyd.local
```

Den Gerätenamen durch den `name`-Wert aus dem lokalen Profil oder dessen
IP-Adresse ersetzen. Meldet ESPHome das Gerät als nicht erreichbar, das CYD
per USB verbinden und stattdessen aus dem Repository-Ordner ausführen:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-esphome.ps1 -Profile hvv-cyd -Flash
```

`-Flash` baut die geprüfte Firmware und startet den USB-Upload. Danach prüfen,
ob die eigenen Haltestellen, Linien, Ziele und Abfahrtszeiten sichtbar sind.

## Home Assistant

Das CYD meldet sich mit ESPHome-API-Verschlüsselung selbst im LAN. Home
Assistant erkennt es über seine integrierte ESPHome-Integration; ein Pi und die
benutzerdefinierte Pi-Backend-Integration sind dafür nicht erforderlich. Beim
Hinzufügen von **HVV-Anzeiger** wird der Wert `api_encryption_key` aus der
beim Flashen verwendeten `esphome/secrets.yaml` benötigt. ESPHome stellt Status
und Abfahrten als Entitäten bereit. Die Einrichtung ist in der
[Home-Assistant-Anleitung](home-assistant.md#esp32cyd-erkennen) beschrieben.

Die Geofox-Zugangsdaten sind Bestandteil der lokal gebauten Firmware. Sie
werden nicht über ESPHome an Home Assistant übertragen; wer Zugriff auf das
Firmwareabbild oder physischen Flash-Speicher hat, kann eingebettete Werte
grundsätzlich auslesen. Schlüssel nicht in Commits, Issues oder Screenshots
teilen. Die Datei `esphome/secrets.yaml` und das lokale Profil nicht teilen.
