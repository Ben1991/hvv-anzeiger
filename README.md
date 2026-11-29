# HVV-Anzeiger für Raspberry Pi, Home Assistant und ESPHome

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/U3D523YISZ)

[![CI](https://github.com/Ben1991/hvv-anzeiger/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ben1991/hvv-anzeiger/actions/workflows/ci.yml)
[![Lizenz: GPL-3.0-only](https://img.shields.io/badge/Lizenz-GPL--3.0--only-blue.svg)](LICENSE)

## Hier anfangen

Der HVV-Anzeiger zeigt die nächsten Abfahrten auf einem kleinen Bildschirm.
Wähle den Weg, der zu deinem Gerät passt.

- **[Raspberry Pi mit separatem Display](#raspberry-pi-mit-ili-display-einrichten)** – vom Einkauf und Anschluss bis zur ersten eigenen Abfahrt.
- **[ESP32 mit eingebautem CYD-Display](#esp32-schritt-für-schritt)** – vom ersten USB-Anschluss bis zur ersten eigenen Abfahrt.
- **[Home Assistant mit Raspberry Pi](#home-assistant-mit-raspberry-pi)** – bindet einen bereits laufenden Pi über die HVV-Integration ein.
- **[Home Assistant mit ESP32](#home-assistant-mit-esp32)** – bindet ein bereits laufendes CYD über die eingebaute ESPHome-Integration ein.

| System | Einrichtung | Konfiguration im laufenden Betrieb | Update |
|---|---|---|---|
| Raspberry Pi + ILI | [Pi installieren](#raspberry-pi-mit-ili-display-einrichten) | Haltestellen, Linien und Anzeige unter **Einstellungen** im [Pi-Webinterface](#konfigurieren) speichern. | Im ursprünglichen Checkout auf dem Pi [`./update.sh` ausführen](#anwendung-aktualisieren). |
| ESP32 + CYD | [CYD einrichten](#esp32-schritt-für-schritt) | [Haltestellen und Routen im lokalen Browser ändern](docs/esp32-stations.md#im-browser-konfigurieren). | Projektdateien aktualisieren und [Firmware per WLAN (OTA) oder USB übertragen](docs/esp32-setup.md#firmware-aktualisieren). |
| Backend im Linux-/NAS-Container | [Container einrichten](docs/home-assistant.md#container-auf-linuxnas) | [Weboberfläche oder `data/config.json` nutzen](docs/home-assistant.md#laufenden-container-konfigurieren). | Auf dem Host [Repository aktualisieren, Image bauen und Container ersetzen](docs/home-assistant.md#python-hintergrunddienst-im-container). |
| Home Assistant mit Pi-/Container-Backend | [HVV-Integration hinzufügen](docs/home-assistant.md#als-gerät-automatisch-erkennen) | HTTPS-Adresse und Webpasswort in HA einrichten. Haltestellen und Linien im Backend ändern. | [HVV-Integration ersetzen und HA neu starten](docs/home-assistant.md#native-hvv-integration-aktualisieren). |
| Home Assistant mit REST-Paket | [YAML-Paket einrichten](docs/home-assistant.md#alternative-yaml-paket-und-rest-sensor) | Backend-Adresse und Webzugang in HA unter `/config/secrets.yaml` pflegen. Haltestellen und Linien im Backend ändern. | [Paketdatei abgleichen, HA-Konfiguration prüfen und HA neu starten](docs/home-assistant.md#home-assistant-paket-aktualisieren). |
| Home Assistant mit ESP32 | [ESPHome-Gerät hinzufügen](#home-assistant-mit-esp32) | Geräteadresse und API-Schlüssel in HA hinterlegen. Haltestellen und Linien über das CYD konfigurieren. | [ESPHome-Integration mit Home Assistant aktualisieren](docs/home-assistant.md#integrierte-esphome-anbindung-aktualisieren). Die Gerätefirmware separat flashen. |

Für beide Anzeigen brauchst du [Geofox-Zugangsdaten](#geofox-zugang-beantragen).
Beantrage den Zugang zuerst, falls du ihn noch nicht hast. Home Assistant und
Codex sind optional.

## Inhalt

- **Das Projekt kennenlernen.** [Worum es geht](#wieso-gibt-es-dieses-projekt),
  [Plattformen im Vergleich](#plattformen-und-gemeinsame-funktionen),
  [Funktionen](#funktionen), [Praxisbeispiel](#praxisbeispiel) und
  [mitgelieferte Beispielhaltestellen](#vorkonfigurierte-anzeige).
- **Eine Anzeige einrichten.** [Geofox-Zugang](#geofox-zugang-beantragen),
  [Pi mit ILI-Display](#raspberry-pi-mit-ili-display-einrichten),
  [ESP32 mit CYD](#esp32-schritt-für-schritt) und
  [optionaler Anschluss an Home Assistant](#home-assistant-optional-einrichten).
- **Eine laufende Anzeige betreiben.** [Pi konfigurieren](#konfigurieren),
  [Pi aktualisieren](#betrieb-und-updates), [Pi-Fehler beheben](#fehlerverhalten-und-diagnose),
  [CYD-Haltestellen ändern](docs/esp32-stations.md),
  [CYD aktualisieren](docs/esp32-setup.md#firmware-aktualisieren) und
  [CYD-Fehler beheben](docs/esp32-setup.md#4-funktion-am-gerät-prüfen).
- **Projektinformationen.** [Stromverbrauch](#ressourcen--und-stromverbrauch),
  [Datenschutz](#sicherheit-und-datenschutz), [Mitmachen](#projektentwicklung),
  [Grenzen](#grenzen), [Änderungen](#release-notes) und
  [Lizenz und Unterstützung](#lizenz-und-unterstützung).

## Geofox-Zugang beantragen

### Datenquelle

Das [Geofox Thin Interface (GTI)](https://gti.geofox.de/) stellt unter anderem
Haltestellen, Linien, Abfahrten, Fahrtverläufe sowie Plan- und
Echtzeitinformationen bereit. Dieses Projekt ruft die Abfahrtsliste mit
aktivierten Echtzeitdaten ab.

Die HOCHBAHN stellt die GTI-Schnittstelle für hvv-Fahrplandaten bereit.
Verbindliche Informationen, aktuelle Nutzungsbedingungen und den Antragsweg
veröffentlicht der hvv auf der
[offiziellen Seite „Fahrplandaten für Entwickler mit individuellen Projekten“](https://www.hvv.de/de/fahrplaene/abruf-fahrplaninfos/datenabruf).

### Antrag

Der Zugriff ist beschränkt und wird individuell geprüft. Laut hvv besteht kein
grundsätzlicher Anspruch auf einen Zugang. Der Antrag erfolgt so:

1. Die
   [offizielle hvv-Seite zum Datenabruf](https://www.hvv.de/de/fahrplaene/abruf-fahrplaninfos/datenabruf)
   öffnen und die dort eingeblendeten Nutzungsbedingungen vollständig lesen.
2. Prüfen, ob das Vorhaben die aktuellen Bedingungen erfüllt. Die
   Fahrplanauskunft muss insbesondere für Fahrgäste kostenfrei bleiben; auch
   eine mittelbare oder verdeckte Kostenpflichtigkeit ist nicht zulässig.
3. Den Zugang über den E-Mail-Kontakt auf der hvv-Seite beantragen und einen
   Ansprechpartner sowie eine kurze Beschreibung des Vorhabens nennen.
4. Die individuelle Rückmeldung abwarten. Eine Freigabe ist nicht garantiert
   und kann mit projektspezifischen Bedingungen oder Abrufgrenzen verbunden
   sein.
5. Nach einer Freigabe die erhaltene Geofox Application-ID und das Passwort für
   die Installation bereithalten.

Eine mögliche Beschreibung für den Antrag:

```text
Vorhaben: Private, kostenfreie Abfahrtsanzeige auf einem Raspberry Pi Zero 2 W
mit einem 2,2-Zoll-Display.

Angezeigt werden die nächsten Busabfahrten ausgewählter Linien und Haltestellen
einschließlich der verfügbaren Echtzeitprognosen. Die Daten werden gemeinsam
alle 15 Sekunden über die Geofox-GTI-Schnittstelle abgerufen. Die Anzeige ist
nicht kostenpflichtig und die Fahrplandaten werden nicht an Dritte weitergegeben.

Ansprechpartner: <Name und erreichbare Kontaktdaten>
```

Die Beschreibung ist nur eine Vorlage. Maßgeblich bleiben die aktuellen Angaben
und Nutzungsbedingungen auf der verlinkten hvv-Seite.

### Wichtige Nutzungsgrenzen

- Die aktuellen Bedingungen von hvv und HOCHBAHN haben immer Vorrang.
- Die Fahrplanauskunft muss für Endnutzer kostenfrei bleiben.
- Herkunft und Anbieter der Fahrplandaten müssen erkennbar sein.
- Bei einer öffentlichen Bereitstellung müssen die jeweils aktuellen
  Darstellungs- und Hinweispflichten geprüft werden. Die hvv-Bedingungen nennen
  unter anderem einen sichtbaren Link zu `www.hvv.de` und den Hinweis
  `ohne Gewähr`. Das kleine Display dieses privaten Zielsetups zeigt diese
  Hinweise nicht automatisch an.
- Für Vollständigkeit, Richtigkeit, Aktualität und Verfügbarkeit der externen
  Daten gibt es keine Garantie.
- Laut
  [GTI-Anwenderhandbuch](https://gti.geofox.de/html/GTIHandbuch_p.html)
  kann ein Durchschnitt von mehr als einem API-Aufruf pro Sekunde eine
  temporäre Sperre auslösen. Der Projektdefault liegt mit einem gemeinsamen
  Abruf alle 15 Sekunden deutlich darunter.
- Das Anwenderhandbuch weist darauf hin, dass inaktive Konten nach einem Jahr
  gelöscht werden können.

Geofox-Zugangsdaten gehören niemals in `config.json`, einen Commit, ein
GitHub-Issue oder einen Screenshot. Auf dem Pi speichert der Installer sie
unter `/etc/hvv-anzeiger.env`. Beim CYD liegen sie im Projektordner unter
`esphome/secrets.yaml`.

## Raspberry Pi mit ILI-Display einrichten

1. Beantrage den [Geofox-Zugang](#geofox-zugang-beantragen).
2. Prüfe die [Teileliste](#voraussetzungen-für-raspberry-pi--ili9341) und
   [schließe das Display an](#display-anschließen).
3. Folge der [Installation](#installieren). Dort bereitest du die Speicherkarte
   vor und richtest die Anzeige und das Webpasswort ein.
4. Starte den Pi neu und prüfe die [erste Inbetriebnahme](#erster-neustart-und-prüfung).
5. Öffne die [Haltestellenauswahl](#eigene-haltestellen-am-pi-anzeigen) im Browser.
   Speichere eine Verbindung und prüfe, ob sie auf dem Display erscheint.

Wenn das Display läuft, findest du unter [Betrieb und Updates](#betrieb-und-updates)
die Wartungsschritte. Die [Pi-Fehlerhilfe](#fehlerverhalten-und-diagnose) und
[Home Assistant mit Raspberry Pi](#home-assistant-mit-raspberry-pi) sind separate
Einstiege für später.

### Voraussetzungen für Raspberry Pi + ILI9341

#### Hardware-Einkauf

##### Raspberry Pi und Zubehör

Die folgenden Amazon.de-Suchlinks führen zu passenden Produktkategorien für
das Referenzsetup mit Raspberry Pi Zero 2 W. Vor dem Kauf die technischen
Angaben des konkreten Angebots prüfen; insbesondere Controller, Auflösung,
SPI-Anschluss, 3,3-V-Logik und Netzteilleistung müssen zum unten dokumentierten
Aufbau passen. Für ein anderes Raspberry-Pi-Modell ist das jeweils dafür
vorgesehene Netzteil erforderlich.

| Komponente | Amazon.de-Suche | Worauf achten? |
|---|---|---|
| Raspberry Pi Zero 2 W | [Raspberry Pi Zero 2 W suchen (Affiliate-Link)](https://www.amazon.de/s?k=Raspberry+Pi+Zero+2+W&tag=bema19910e-21) | Modell `Zero 2 W`; eine bereits montierte GPIO-Stiftleiste erleichtert den Aufbau |
| 2,2-Zoll-TFT | [ILI9341-SPI-Display suchen (Affiliate-Link)](https://www.amazon.de/s?k=2%2C2+Zoll+ILI9341+SPI+Display+240x320&tag=bema19910e-21) | ILI9341, SPI, 240 × 320 Pixel und 3,3-V-kompatible Logik |
| microSD-Karte | [32-GB-High-Endurance-microSD suchen (Affiliate-Link)](https://www.amazon.de/s?k=microSD+32GB+High+Endurance&tag=bema19910e-21) | mindestens 16 GB; High-Endurance-Modelle sind für dauerhaften Betrieb sinnvoll |
| Netzteil | [5-V-/2-A-Micro-USB-Netzteil suchen (Affiliate-Link)](https://www.amazon.de/s?k=5V+2A+Micro+USB+Netzteil+Raspberry+Pi+Zero+2+W&tag=bema19910e-21) | stabilisierte 5 V, mindestens 2 A und Micro-USB-Stecker |
| Jumper-Kabel | [Buchse-Buchse-Jumper-Kabel suchen (Affiliate-Link)](https://www.amazon.de/s?k=Jumper+Kabel+Buchse+Buchse+2%2C54mm&tag=bema19910e-21) | 2,54-mm-Raster; Steckertyp passend zu den montierten Stiftleisten wählen |
| GPIO-Stiftleiste, falls nötig | [2×20-GPIO-Stiftleiste suchen (Affiliate-Link)](https://www.amazon.de/s?k=Raspberry+Pi+Zero+2+W+GPIO+Stiftleiste+2x20&tag=bema19910e-21) | nur erforderlich, wenn der Raspberry Pi ohne montierte Stiftleiste geliefert wird |
| SD-/microSD-Kartenleser, falls nötig | [SD-/microSD-Kartenleser suchen (Affiliate-Link)](https://www.amazon.de/s?k=SD-Kartenleser+USB+microSD&tag=bema19910e-21) | nur erforderlich, wenn dein Rechner keinen passenden Leser zum Flashen der Speicherkarte hat |
| Löt-Set, falls nötig | [Löt-Set für Elektronik suchen (Affiliate-Link)](https://www.amazon.de/s?k=Loetset+Loetkolben+Elektronik&tag=bema19910e-21) | einfache Grundausrüstung zum sicheren Verbinden der Leitungen |
| „Dritte Hand“ / Platinenhalter, falls nötig | [Dritte Hand mit Platinenhalter und Klemmen suchen (Affiliate-Link)](https://www.amazon.de/s?k=Dritte+Hand+Platinenhalter+Klemmen&tag=bema19910e-21) | hält Kabel und Platine beim Löten sicher fest |

> **Hinweis zu Affiliate-Links:** Als Amazon-Partner verdiene ich an
> qualifizierten Verkäufen. Wenn du über einen entsprechend gekennzeichneten
> Link einkaufst, kann ich eine Provision erhalten. Für dich entstehen dadurch
> keine zusätzlichen Kosten.

#### Unterstütztes Zielsystem

##### Betriebssysteme

Raspberry Pi OS Lite ist das empfohlene Betriebssystem. Es benötigt keine
grafische Oberfläche und passt damit besonders gut zum dauerhaft und
headless betriebenen Anzeiger. Der Installer verwendet nur Werkzeuge, die in
Raspberry Pi OS vorhanden sind: `apt`, `raspi-config` und `systemd`.
Er kommt außerdem ohne ein festes Arbeitsverzeichnis aus und ist deshalb
nicht auf ein Lite-Image beschränkt.

| Betriebssystem | Status | Hinweis |
|---|---|---|
| Raspberry Pi OS Lite, 64 Bit, Trixie | empfohlen | aktuelles schlankes Zielsystem für Raspberry Pi Zero 2 W und die unten aufgeführten 64-Bit-Modelle |
| Raspberry Pi OS Lite, 32 Bit, Trixie | unterstützt | sinnvoll, wenn ein kleinerer Speicherbedarf wichtiger ist; auf den unten aufgeführten Modellen muss `uname -m` den Wert `armv7l` liefern |
| Raspberry Pi OS Legacy Lite, 64 oder 32 Bit, Bookworm | nicht unterstützt | die mitgelieferte Python-Version ist älter als 3.13; der Installer richtet keinen zusätzlichen Interpreter ein |
| Raspberry Pi OS mit Desktop oder Full, Trixie | unterstützt | technisch derselbe Installationsweg; Desktop und Zusatzprogramme werden für die Anzeige nicht benötigt |
| Raspberry Pi OS Bullseye oder älter | nicht unterstützt | die mitgelieferte Python-Version erfüllt die Mindestanforderung Python 3.13 nicht |
| Ubuntu, allgemeines Debian und andere Distributionen | nicht unterstützt | der Installer setzt die Raspberry-Pi-spezifischen Werkzeuge, Gruppen und SPI-Konfiguration voraus |

Raspberry Pi stellt
[Raspberry Pi OS Lite in 64- und 32-Bit-Ausgaben](https://www.raspberrypi.com/software/operating-systems/)
bereit. Die
[offizielle Betriebssystemdokumentation](https://www.raspberrypi.com/documentation/computers/os.html)
erklärt die Unterschiede zwischen Lite, Desktop und Full. Keine
Desktop-Oberfläche zu installieren spart Speicherplatz und Hintergrundlast;
die Displayausgabe selbst funktioniert direkt über SPI.

##### Raspberry-Pi-Modelle

| Modell | Status | Hinweis |
|---|---|---|
| [Raspberry Pi Zero 2 W (Affiliate-Link)](https://www.amazon.de/s?k=Raspberry+Pi+Zero+2+W&tag=bema19910e-21) | empfohlen und hardwaregetestet | Referenzsetup; 64-Bit Raspberry Pi OS Lite empfohlen |
| Raspberry Pi 3A+, 3B und 3B+ | kompatibel by design | 40-Pin-GPIO, SPI0, WLAN und unterstützte ARM-Architektur; nicht im Projekt hardwaregetestet |
| Raspberry Pi 4B und Raspberry Pi 400 | kompatibel by design | 40-Pin-GPIO, SPI0, WLAN und unterstützte ARM-Architektur; eigenes geeignetes Netzteil erforderlich und nicht im Projekt hardwaregetestet |
| Raspberry Pi 2 | nicht als Komplettsetup unterstützt | kein integriertes WLAN und daher zusätzliche Hardware sowie Konfiguration erforderlich |
| Raspberry Pi Zero, Zero W und Raspberry Pi 1 | nicht unterstützt | ARMv6 liegt außerhalb der für die Hardwaretreiber festgelegten Architekturen `armv7l` und `aarch64` |
| Raspberry Pi 5, 500, 500+ und Compute Module 5 | nicht unterstützt | der aktuelle GPIO-Treiberpfad des Projekts ist nicht für die RP1-Hardware freigegeben |
| Compute Modules und Raspberry Pi Pico | nicht unterstützt | Compute Modules benötigen ein trägerspezifisches GPIO-Setup; Pico-Modelle führen kein Raspberry Pi OS aus |

„Kompatibel by design“ bedeutet: Softwarearchitektur, 40-Pin-Belegung und
SPI-Anbindung passen zum Projekt, es existiert aber kein Hardwaretest dieses
Repositories auf dem jeweiligen Modell. Fehlerberichte und bestätigte
Installationen sind als
[GitHub-Issue](https://github.com/Ben1991/hvv-anzeiger/issues) willkommen.

##### Weitere Voraussetzungen

- Python 3.13 oder neuer
- Der Pi-Installer nutzt die GPIO-API aus Raspberry Pi OS (`python3-rpi-lgpio`).
- [microSD-Karte (Affiliate-Link)](https://www.amazon.de/s?k=microSD+32GB+High+Endurance&tag=bema19910e-21)
- [zuverlässiges 5-V-Netzteil mit mindestens 2 A (Affiliate-Link)](https://www.amazon.de/s?k=5V+2A+Micro+USB+Netzteil+Raspberry+Pi+Zero+2+W&tag=bema19910e-21)
- WLAN mit Internetzugang
- [2,2-Zoll-TFT mit ILI9341-Controller und 240 × 320 Pixeln (Affiliate-Link)](https://www.amazon.de/s?k=2%2C2+Zoll+ILI9341+SPI+Display+240x320&tag=bema19910e-21)
- [passende Jumper-Kabel (Affiliate-Link)](https://www.amazon.de/s?k=Jumper+Kabel+Buchse+Buchse+2%2C54mm&tag=bema19910e-21)
- gültige Geofox-GTI-Zugangsdaten
- Terminal- oder SSH-Zugang zum Raspberry Pi

Pinbelegung, Spannungsversorgung, Hintergrundbeleuchtung und Farbreihenfolge
müssen zum konkreten Display-Modul passen.

Die ursprüngliche Installation wurde auf Raspberry Pi OS Bookworm 64 Bit geprüft. Die aktuelle Version benötigt Python 3.13 oder neuer und unterstützt daher nur Trixie.

### Display anschließen

Falls du noch keine Löt-Ausrüstung hast, sind ein [einfaches Löt-Set
(Affiliate-Link)](https://www.amazon.de/s?k=Loetset+Loetkolben+Elektronik&tag=bema19910e-21)
und eine [„Dritte Hand“ beziehungsweise ein Platinenhalter mit Klemmen
(Affiliate-Link)](https://www.amazon.de/s?k=Dritte+Hand+Platinenhalter+Klemmen&tag=bema19910e-21)
hilfreich. Alles davon ist optional und hängt von deiner vorhandenen
Ausrüstung ab.

Die Bezeichnungen unterscheiden sich je nach Modul. `SCK` kann auch `CLK`,
`MOSI` auch `SDI` oder `DIN` und `CS` auch `CE` heißen.
Falls das Displaymodul zusätzlich einen `MISO`-Pin nutzt, gehört dieser auf
den physischen Pin 21 (`GPIO 9, SPI0 MISO`).

<details>
<summary>GPIO-Pinbelegung als Grafiken ansehen</summary>

![Raspberry Pi Zero 2 W Pinbelegung](docs/raspberry-pi-zero2w-pinout.png)

![Raspberry Pi GPIO Pinbelegung](docs/raspberry-pi-pinout-40.png)

Quellen der Pinout-Grafiken: eTechnophiles.com.

</details>

| Display | Raspberry Pi | Physischer Pin |
|---|---|---:|
| VCC | 3,3 V | 1 |
| GND | GND | 6 |
| SCK / CLK | GPIO 11, SPI0 SCLK | 23 |
| MOSI / SDI | GPIO 10, SPI0 MOSI | 19 |
| CS / CE | GPIO 8, SPI0 CE0 | 24 |
| DC / RS | GPIO 24 | 18 |
| RST / RESET | GPIO 25 | 22 |
| LED | 3,3 V | 17 |

Vor dem Verdrahten:

1. Raspberry Pi vollständig ausschalten und vom Netzteil trennen.
2. Datenblatt und Beschriftung des konkreten Display-Moduls prüfen.
3. Display mit 3,3-V-Logik betreiben.
4. Hintergrundbeleuchtung nur direkt mit 3,3 V verbinden, wenn das Modul den
   erforderlichen Vorwiderstand oder Treiber enthält.
5. Hintergrundbeleuchtung nicht ungeprüft direkt aus einem GPIO-Pin versorgen.

### Installieren

#### Schnellinstallation

1. Installiere auf deinem Computer den [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. Wähle im Imager dein Pi-Modell, **Raspberry Pi OS Lite (64 Bit)** für das
   empfohlene Modell und die microSD-Karte aus.
   Beim Schreiben wird die ausgewählte Karte gelöscht. Sichere vorher die darauf
   gespeicherten Dateien. Richte beim Schreiben Benutzername und WLAN ein.
3. Stecke die Karte in den ausgeschalteten Pi. Starte ihn und melde dich an. Bei Raspberry Pi OS Lite kannst du die
   Befehle direkt nach der Anmeldung eingeben. Falls du eine grafische
   Oberfläche installiert hast, öffne **Terminal**. Kopiere die folgenden Befehle zeilenweise hinein und
   drücke nach jeder Zeile die Eingabetaste. Warte jeweils auf das Ende des Befehls.

Zum Flashen beziehungsweise Einrichten der Raspberry-Pi-OS-microSD-Karte
brauchst du einen passenden [SD-/microSD-Kartenleser, falls dein Rechner noch
keinen hat (Affiliate-Link)](https://www.amazon.de/s?k=SD-Kartenleser+USB+microSD&tag=bema19910e-21).

Bei einer frisch aufgesetzten Raspberry-Pi-OS-Installation zuerst die
Paketlisten und installierten Pakete aktualisieren und Git installieren:

```bash
sudo apt-get update
sudo apt-get upgrade -y
sudo apt install git -y
```

Anschließend das Repository klonen und die Installation starten:

```bash
git clone https://github.com/Ben1991/hvv-anzeiger.git
cd hvv-anzeiger
chmod +x install.sh
./install.sh
```

Der Installer fragt bei der ersten Installation die Geofox Application-ID und
das Passwort ab. Das Passwort bleibt während der Eingabe unsichtbar.

Der Installer vergibt den mDNS-Namen `hvv-anzeiger.local`, erzeugt ein lokales
TLS-Zertifikat und gibt dessen SHA-256-Fingerabdruck aus. Die Weboberfläche ist
unter `https://hvv-anzeiger.local:8080/` erreichbar. Öffne die Adresse im
Browser auf einem Gerät im selben Netzwerk. Melde dich als `hvv-anzeiger`
mit dem Erstpasswort `hvv-anzeiger` an und lege beim ersten Login ein
individuelles Webpasswort mit mindestens 12 Zeichen fest. Die beim Setup abgefragten
Geofox-Zugangsdaten und Beispiel-Haltestellen ermöglichen den ersten Abruf
direkt nach dem Start. Passe die Haltestellen danach unter Einstellungen an.

`install.sh` richtet ein:

- erforderliche Betriebssystem- und Python-Pakete
- Avahi/mDNS für den festen Namen `hvv-anzeiger.local`
- OpenSSL sowie ein lokales CA-Zertifikat für HTTPS und den ESP32
- SPI und Netzwerk-Zeitsynchronisierung
- Anwendung unter `/opt/hvv-anzeiger`
- nicht interaktiven Dienstbenutzer `hvv-anzeiger`
- Zugangsdaten unter `/etc/hvv-anzeiger.env`
- Autostart, Watchdog, automatischen Neustart und Log-Bereinigung

Der Installer startet den Backend-Dienst und die Weboberfläche automatisch und
aktiviert beide für den Start nach jedem Neustart des Raspberry Pi.
Er erzeugt zusätzlich einen zufälligen CYD-Schlüssel. Nach dem ersten Weblogin
und Passwortwechsel findest du ihn unter Einstellungen. Diesen Schlüssel braucht nur ein ESP32-Profil, das den Pi-Webdienst abfragt.
Das eigenständige CYD-Profil `hvv-cyd` verwendet seinen Geofox-Zugang.

Falls die Weboberfläche nicht automatisch laufen soll:

```bash
sudo systemctl disable --now hvv-anzeiger-web
```

Später lässt sie sich wieder aktivieren:

```bash
sudo systemctl enable --now hvv-anzeiger-web
```

#### Erster Neustart und Prüfung

Nach der ersten Installation:

```bash
sudo reboot
```

Danach anmelden und die Diagnose ausführen:

```bash
cd /opt/hvv-anzeiger
./diagnose.sh
```

Die Diagnose prüft Linux, SPI, WLAN, Systemzeit, Anwendung, Konfiguration,
Zugangsdaten, systemd-Dienst, Watchdog, Dateirechte, Log-Bereinigung und das
lokale Rendern eines Displaybilds. Zugangsdaten werden nicht ausgegeben.

Zusätzlich kann der Autostart geprüft werden:

```bash
systemctl is-enabled hvv-anzeiger
systemctl status hvv-anzeiger --no-pager
```

`systemctl is-enabled` muss `enabled` ausgeben. Falls nicht:

```bash
sudo systemctl enable --now hvv-anzeiger
```

#### Weboberfläche: Verbindung abgelehnt

Dieser Abschnitt gilt für die Weboberfläche des Raspberry Pi oder Containers.
Die Hilfe zur eigenständigen CYD-Anzeige steht in der
[CYD-Anleitung](docs/esp32-setup.md#4-funktion-am-gerät-prüfen).

Wenn `https://<raspberry-pi-ip>:8080` mit „Verbindung abgelehnt“ antwortet,
prüfe zuerst die aktuelle Adresse des Raspberry Pi:

```bash
ip -4 route get 1.1.1.1
hostname -I
```

Die Weboberfläche verwendet HTTPS und bindet auf allen IPv4-Schnittstellen.
Die folgenden Befehle laden die Unit neu, aktivieren den Autostart und starten
den Dienst mit der aktuellen Konfiguration:

```bash
sudo systemctl status hvv-anzeiger-web --no-pager
sudo ss -ltnp | grep 8080
sudo systemctl enable --now hvv-anzeiger-web
sudo systemctl daemon-reload
sudo systemctl restart hvv-anzeiger-web
sudo systemctl status hvv-anzeiger-web --no-pager
```

Die Ausgabe von `ss` sollte eine Bindung an `0.0.0.0:8080` zeigen. Fehlt sie
oder bleibt der Dienst in `failed`, zeigt das Journal die Ursache:

```bash
sudo journalctl -u hvv-anzeiger-web -n 80 --no-pager
```

Nach einem Update führt `update.sh` das Neuladen und den Neustart automatisch
durch. Die aktuelle URL kann jederzeit erneut ausgegeben werden:

```bash
cd /opt/hvv-anzeiger
./configure-web.sh
sudo systemctl restart hvv-anzeiger-web
```

Die Ausgabe enthält die aktuelle Adresse im Format
`https://<raspberry-pi-ip>:8080/`.

Wenn die Oberfläche erreichbar ist, das Speichern aber mit `Read-only file
system` für eine Datei wie `.config.json.…` fehlschlägt, läuft noch eine alte
Installation. Das aktuelle Update installieren und die Web-Unit neu laden:

```bash
cd ~/hvv-anzeiger
./update.sh
sudo systemctl daemon-reload
sudo systemctl restart hvv-anzeiger-web
```

<details>
<summary>Technische Details: Datenübernahme, Dateischutz und Rollback</summary>

Der aktuelle Installer legt die aktive Datei unter `var/config.json` ab und
erhält `config.json` als symbolischen Verweis darauf. Dadurch können temporäre
Nachbardateien im beschreibbaren Laufzeitverzeichnis angelegt und atomar
ersetzt werden. Ohne diese Schreibmöglichkeit wird abgebrochen; die aktive
Datei wird niemals als Fallback direkt überschrieben.

Die neue Installation wird in einem separaten Verzeichnis vorbereitet und
geprüft, bevor sie die laufende Version ersetzt. Startet der neue Dienst nicht,
stellt der Installer Anwendung, Zugangsdaten und systemd-Konfiguration auf den
vorherigen Stand zurück.

Vorhandene vollständige Zugangsdaten und eine vorhandene `config.json` bleiben
bei erneuter Installation erhalten.

Die Datenübernahme akzeptiert reguläre Dateien und den vorgesehenen
Konfigurationsverweis auf `var/config.json`. Andere symbolische Verweise,
Hardlinks und Spezialdateien im Datenbereich führen zum Abbruch, bevor die
laufende Version ersetzt wird. Die Vorbereitung bleibt bis zum Versionswechsel
root-privat; Installationsvorschauen entstehen außerhalb des Datenbereichs in
privaten temporären Verzeichnissen.

</details>

### Eigene Haltestellen am Pi anzeigen

1. Öffne die Weboberfläche des Pi und wähle **Einstellungen**.
2. Suche die Haltestelle nach Name und Ort. Wähle bei mehreren Treffern den
   Eintrag, der zu deinem Standort passt.
3. Lade die Linien, wähle Linie und Richtung und speichere. Öffne die
   Abfahrtsanzeige und prüfe, ob die gewünschte Verbindung erscheint.

Wenn die Haltestellensuche leer bleibt, prüfe Schreibweise, Ort und den
Geofox-Status in der Weboberfläche. Wenn die Haltestelle gefunden wird, aber
keine Abfahrt erscheint, prüfe die gewählte Richtung und ob zur Testzeit
eine Abfahrt fährt. Bei einem weißen Display folge der
[Displaydiagnose](#weißes-pi-display-nach-einem-wackelkontakt).

## ESP32 Schritt für Schritt

Das ESP32+CYD-System braucht ein CYD, 2,4-GHz-WLAN, ESPHome und einen
[Geofox-Zugang](#geofox-zugang-beantragen). Das Profil `hvv-cyd` fragt Geofox
direkt ab und betreibt die Anzeige eigenständig. Home Assistant kann die
verschlüsselte ESPHome-API optional zur Anzeige der Gerätesensoren nutzen.

| Hardware | Bezugsquelle | Profil |
|---|---|---|
| CYD mit integriertem Display | [ESP32-2432S028 (Affiliate-Link)](https://link.amazon/B05zqAOgp) | `hvv-cyd.yaml` zielt standardmäßig auf die getestete Dual-USB-Revision mit ILI9342, 2,8 Zoll, 320×240 Pixel im nativen Querformat; andere Revisionen brauchen ggf. einen anderen Controller |
| USB-Netzteil zum Betrieb | [USB-Ladeadapter (Affiliate-Link)](https://link.amazon/B06zFO9fd) | Versorgt die Anzeige über USB mit Strom; laut Lieferumfang des verlinkten ESP32-Referenzangebots ist das USB-Kabel enthalten. Bei einem anderen Angebot den Lieferumfang prüfen |

1. Beantrage den [Geofox-Zugang](#geofox-zugang-beantragen).
2. Folge der [CYD-Ersteinrichtung](docs/esp32-setup.md#schnellstart-für-windows-cyd-einrichten-und-flashen).
   Dort lädst du das Projekt, richtest WLAN und Geofox ein und überträgst die
   Gerätesoftware per USB. Für Linux, macOS und den ESPHome Device Builder
   gibt es die [manuelle Einrichtung](docs/esp32-setup.md#manuelle-installation-oder-esphome-device-builder).
3. Prüfe auf dem Display die Uhrzeit und die Beispielabfahrten. Bei Problemen
   hilft der [Funktionscheck](docs/esp32-setup.md#4-funktion-am-gerät-prüfen).
4. Aktiviere [die lokale Konfigurationsseite](docs/esp32-stations.md#im-browser-konfigurieren)
   per Firmware-Update. Ohne eigenes Passwort gilt zunächst das bekannte
   Standardpasswort `hvv-anzeiger` (Benutzername `cyd`); ändere es möglichst
   vor dem ersten Login wie in der [CYD-Anleitung](docs/esp32-stations.md#im-browser-konfigurieren)
   beschrieben. Öffne danach im selben privaten WLAN
   `http://hvv-cyd.local:8080` und melde dich als `cyd` an. Suche eine
   Haltestelle, wähle ihre Linien und je Linie eine Richtung oder Zielstation
   und speichere. Gespeicherte Einstellungen bleiben im CYD erhalten; weitere
   Änderungen gehen direkt im Browser. Die
   [Schritt-für-Schritt-Anleitung](docs/esp32-stations.md#im-browser-konfigurieren)
   erklärt auch Fehlerbehebung und wie du per USB auf YAML-Startwerte
   zurücksetzt.

#### CYD später selbst per WLAN (OTA) aktualisieren

Das geht ohne Codex von einem Windows-PC im selben WLAN. Wechsle in PowerShell
in den geklonten Projektordner und aktualisiere die Projektdateien:

```powershell
git switch main
git pull --ff-only origin main
```

Übertrage danach die Firmware auf das CYD:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-esphome.ps1 -Profile hvv-cyd -Flash -Device hvv-cyd.local
```

Das Skript baut die Firmware und lädt sie drahtlos hoch. Es verwendet dein
lokales `esphome/hvv-cyd.local.yaml` und `esphome/secrets.yaml`; diese Dateien
bleiben privat und werden beim Aktualisieren nicht ersetzt. Falls
`hvv-cyd.local` nicht gefunden wird, nimm stattdessen die IP-Adresse des CYD
aus dem Router, z. B. `-Device 192.168.1.50`. PC und CYD müssen im selben
privaten WLAN sein. Weitere Optionen und die USB-Alternative stehen in der
[Update-Anleitung](docs/esp32-setup.md#firmware-aktualisieren).

[Design-Prototyp für die Haltestellenverwaltung](https://id-preview--fad7dbae-eefe-486c-8f53-d21cc349bfcf.lovable.app)

Für ein vorhandenes Gerät gibt es die [Migration älterer CYD-Profile](docs/esp32-setup.md#vorhandenes-cyd-vom-pi-backend-umstellen).
Wenn die Anzeige läuft, kannst du [später drahtlos aktualisieren](docs/esp32-setup.md#firmware-aktualisieren)
oder [das CYD in Home Assistant einbinden](#home-assistant-mit-esp32).

## Home Assistant optional einrichten

Home Assistant kann Abfahrten und Gerätestatus einer bereits eingerichteten
Anzeige übernehmen. Wähle den Abschnitt für deine Anzeige.

<a id="home-assistant-schritt-für-schritt"></a>

### Home Assistant mit Raspberry Pi

1. Prüfe, ob die [Pi-Anzeige](#raspberry-pi-mit-ili-display-einrichten)
   Abfahrten zeigt und du dich an ihrer Weboberfläche anmelden kannst.
2. Installiere einmal die [HVV-Integration für Home Assistant](docs/home-assistant.md#als-gerät-automatisch-erkennen)
   und starte Home Assistant neu.
3. Öffne **Einstellungen → Geräte & Dienste**. Wähle den erkannten HVV-Anzeiger
   oder füge **HVV-Anzeiger** manuell hinzu. Gib die HTTPS-Adresse des Pi
   und das Webpasswort ein. Home Assistant muss dem Zertifikat des Pi vertrauen.
4. Öffne die Entität **Abfahrtsanzeige**. Der Zustand sollte bei erfolgreichem
   Abruf `ok` sein. Die Abfahrten stehen in den Attributen der Entität.

Die [Pi-Anleitung für Home Assistant](docs/home-assistant.md) beschreibt
Zertifikate und die alternative Einrichtung per YAML.

### Home Assistant mit ESP32

1. Prüfe, ob die [CYD-Anzeige](#esp32-schritt-für-schritt) Abfahrten zeigt.
   Das CYD und Home Assistant müssen einander im Netzwerk erreichen.
2. Öffne **Einstellungen → Geräte & Dienste** und wähle das erkannte
   ESPHome-Gerät **HVV-Anzeiger**. Wenn es fehlt, füge **ESPHome** manuell
   hinzu und gib die lokale IP-Adresse des CYD ein.
3. Kopiere den Wert rechts von `api_encryption_key:` aus der lokalen
   `esphome/secrets.yaml`, die du beim Flashen verwendet hast. Füge ihn ohne
   Anführungszeichen als **Verschlüsselungsschlüssel** in Home Assistant ein.
4. Öffne **HVV-Anzeiger** in Home Assistant. Bei aktuellen Daten zeigt
   **Abfahrtsdaten veraltet** den Wert `false` und **Abfahrt 1** eine Abfahrt.

Weitere Hilfe steht unter [CYD in Home Assistant erkennen](docs/esp32-setup.md#cyd-in-home-assistant-erkennen).

## Wieso gibt es dieses Projekt?

Ich möchte morgens möglichst schnell sehen, wann ich los muss, um meinen Bus oder meine Bahn zu bekommen - ohne auf mein Handy gucken zu müssen.

## Und wie funktioniert es?

Der HVV-Anzeiger lädt im Normalbetrieb alle 15 Sekunden aktuelle
Geofox-Prognosen. Er filtert die gewünschten Verbindungen und sortiert sie
über mehrere Haltestellen hinweg nach der erwarteten Abfahrtszeit.

Das ursprüngliche Setup besteht aus einem Raspberry Pi Zero 2 W oder einem
kompatiblen Raspberry-Pi-Modell mit 40-Pin-GPIO und einem
2,2-Zoll-ILI9341-SPI-Display. Es läuft auf Raspberry Pi OS Lite ohne grafische
Oberfläche. Zusätzlich sind Home Assistant und ESP32-Displays mit ESPHome möglich.

## Plattformen und gemeinsame Funktionen

Pi+ILI und ESP32+CYD sind zwei eigenständige Systeme. Beide beziehen Geofox-
Daten, filtern und sortieren Abfahrten und zeigen sie lokal an. Das Pi-System
nutzt den Python-Dienst und seine Weboberfläche. Das CYD ruft Geofox direkt
ab. Seine Haltestellen werden einmalig aus dem ESPHome-Profil als Startwerte
geladen und nach dem Speichern im Flash des CYD gehalten. Das lokale
ESPHome-Profil bleibt als Einrichtungs- und Wiederherstellungsweg verfügbar.

| Funktion | Pi+ILI | ESP32+CYD | Pi-Weboberfläche |
|---|---:|---:|---:|
| Haltestellen, Linien und Ziele | `config.json` | Browser-Konfigurationsseite (Flash); YAML als Fallback | Pi-Konfiguration editieren |
| Geofox-Abruf und Sortierung | Python-Backend | ESP32-Firmware | ✓ |
| Display und Nachtmodus | ILI direkt am Pi | CYD-Firmware | Browseranzeige |
| Helligkeit und Neustart | Pi-Hardware/systemd | ESPHome-Steuerung/OTA | Dienststeuerung |
| Weboberfläche und Backups | ✓ | — | ✓ |
| Optionale Home-Assistant-Anbindung | mDNS + HVV-Integration | ESPHome-API/mDNS | Abfahrten/Status |

Die Ausgaben beider Systeme folgen demselben versionierten Display-Datenmodell;
Konfiguration und Laufzeit bleiben getrennt. Pi-Änderungen erfolgen über die
Weboberfläche oder `config.json`. CYD-Änderungen erfolgen nach der einmaligen
Aktivierung im Browser und werden im Gerätespeicher gehalten.
`esphome/hvv-cyd.local.yaml` liefert die Startwerte; nach Browser-Speicherung
ist zum Wiederherstellen ein vollständiges Löschen des Flashs per USB nötig.
Siehe
[Haltestellen im ESP32-Profil ändern](docs/esp32-stations.md).

Die Playwright-Ende-zu-Ende-Prüfung belegt den Browserablauf mit simulierten
Geräte- und Geofox-Antworten. Die Screenshots zeigen den gespeicherten
Happy Path und den Fehlerpfad, bei dem die Eingaben nach einem fehlgeschlagenen
Speichervorgang im Formular erhalten bleiben:

| Gespeichert | Speicherfehler, Eingaben bleiben erhalten |
|---|---|
| ![CYD-Konfiguration nach erfolgreichem Speichern](docs/screenshots/cyd-config-happy.png) | ![CYD-Konfiguration nach fehlgeschlagenem Speichern mit erhaltenen Eingaben](docs/screenshots/cyd-config-unhappy.png) |

![Beispielhafte Abfahrten ab Jungfernstieg Richtung Hauptbahnhof mit Bus, U-Bahn und S-Bahn](docs/hvv-anzeiger-preview.png)

Das Preview zeigt beispielhafte Abfahrten ab Jungfernstieg in Richtung
Hauptbahnhof. Bus, U-Bahn und S-Bahn werden dabei mit ihren unterschiedlichen
Linienfarben und -formen dargestellt; die angezeigten Zeiten sind illustrativ.

## Funktionen

### Anzeige

- bis zu fünf Abfahrten auf 320 × 240 Pixeln im Querformat
- Linie, Fahrtziel, absolute Uhrzeit und verbleibende Minuten
- gemeinsame chronologische Sortierung über mehrere Haltestellen
- frei konfigurierbare Haltestellen, Linien, Ziele und sichtbare Kürzel
- Bus-, U-Bahn-, S-Bahn-, AKN-, Regional- und Fährverbindungen mit passender
  Linienkennzeichnung
- wahlweise Countdown oder absolute Abfahrtszeit sowie optional ausgeblendete
  Haltestellenkürzel
- Geofox-Echtzeitprognosen einschließlich Verspätungen und Ausfällen

### Daten und Fehlerverhalten

- Aktualisierung im Normalbetrieb alle 15 Sekunden
- sichtbare Hinweise bei fehlendem WLAN, veralteten Daten oder noch nicht
  synchronisierter Systemzeit
- letzter erfolgreicher Datenstand bleibt bei vorübergehenden Fehlern sichtbar
- begrenzte Wiederholungsversuche mit wachsendem Abstand bei API-Fehlern
- gemeinsamer, dateibasierter Geofox-Anfragetakt für Display- und Webdienst;
  Antworten mit `Retry-After` werden prozessübergreifend berücksichtigt
- optionaler Nachtmodus mit schwarzem Bild und pausierten Geofox-Abfragen

### Weboberfläche, Konfiguration und Diagnose am Pi

- geschütztes HTTPS-Dashboard mit Hardwarestatus und kontrollierter
  Neustartaktion sowie ein reiner, geschützter Displaymodus für Kiosk- und
  Zweitbildschirme
- Haltestellen- und Linienauswahl mit Geofox-Vorschlägen, Richtungs- und
  Zielstationsfiltern sowie editierbarer Konfiguration
- Konfigurationen sicher exportieren, importieren und aus privaten Backups
  wiederherstellen; Importe werden vor dem Übernehmen geprüft und bestätigt
- Gesundheits- und Diagnoseansicht, JSON-Health-API sowie lokale CLI- und
  systemd-Monitoring-Beispiele

### Raspberry-Pi-Betrieb

- automatischer Start nach Neustart oder Stromausfall
- Prozessüberwachung und automatischer Neustart durch systemd
- vorsorglicher ILI9341-Controller-Reset alle 60 Sekunden mit vollständigem Neuzeichnen nach möglichen Kontaktfehlern
- wöchentliche Begrenzung der Systemprotokolle
- Diagnosewerkzeug und PNG-Vorschau für Betrieb ohne angeschlossenes Display

### Welche Abfahrtszeit wird angezeigt?

Die Anzeige verwendet nicht einfach die geplante Abfahrtszeit, sondern die
aktuelle Geofox-Prognose:

```text
erwartete Abfahrtszeit = Planabfahrt + gemeldete Verspätung
```

Die große Restzeit und die kleine absolute Uhrzeit basieren auf derselben
erwarteten Abfahrtszeit. Liefert Geofox keine Verspätung, wird die Planzeit
verwendet. Gemeldete Ausfälle erscheinen als `AUS`.

Eine noch bevorstehende Abfahrt bleibt eine Prognose und kann sich bis zur
Abfahrt ändern. Sie ist nicht mit einer nachträglich gemessenen tatsächlichen
Abfahrt gleichzusetzen.

## Praxisbeispiel

### Raspberry Pi

Die fertige Anzeige im Einsatz auf einem Raspberry Pi mit 2,2-Zoll-Display:

![Praxisbeispiel der fertigen HVV-Abfahrtsanzeige](docs/practice-example.png)

Die Hülle für den Raspberry Pi und das Display ist 3D-gedruckt und kann bei
[3DprintsByBen auf Etsy](https://3dprintsbybenstudio.etsy.com) bestellt werden.
Alternativ ist eine Bestellung per Nachricht an den Repository-Owner möglich.

### ESP32 im 3D-gedruckten Gehäuse

Die HVV-Abfahrtsanzeige läuft hier auf einem ESP32-Display im 3D-gedruckten Gehäuse.
Die Einrichtung ist in der [ESP32-Anleitung](docs/esp32-setup.md) beschrieben.

![HVV-Abfahrtsanzeige auf einem ESP32-Display im schwarzen 3D-gedruckten Gehäuse](docs/esp32-practice-example.jpg)

Eine passende 3D-gedruckte Hülle für den ESP32 kann in deiner Wunschfarbe bei
[3DprintsByBen auf Etsy](https://3dprintsbybenstudio.etsy.com) oder per Nachricht
an den Repository-Owner bestellt werden.
Wenn du die Hülle selbst drucken möchtest, findest du die Datei auch
[bei MakerOnline zum Download](https://www.makeronline.com/en/model/ESP32%202.8%20inch%20casing%20for%20double%20USB%20boards/359133.html?trackModuleType=10).

> Dieses Repository ist ein unabhängiges Open-Source-Projekt. Es ist kein
> offizielles Produkt von hvv, HOCHBAHN oder Geofox.

## Vorkonfigurierte Anzeige

Die Beispielkonfiguration enthält:

| Kürzel | Haltestelle | Linie | Ziel |
|---|---|---:|---|
| W | Weistritzstraße | 186 | S Othmarschen |
| W | Weistritzstraße | 184 | S Halstenbek |
| W | Weistritzstraße | 384 | Elbgaustraße |
| R | Recknitzstraße | 21 | U Niendorf Nord |

Das Kürzel macht in der gemeinsam sortierten Liste sichtbar, von welcher
Haltestelle eine Abfahrt stammt. Auf dem Pi lassen sich die Verbindungen in `config.json` ersetzen. Für das
CYD gilt die [Stationsanleitung](docs/esp32-stations.md).

**Andere Haltestellen gewünscht?** Öffne auf dem Pi die Weboberfläche und
wähle **Einstellungen → Haltestellen**. Beim CYD folgst du der
[Anleitung für eigene Haltestellen](docs/esp32-stations.md).

## Konfigurieren

### Lokale Weboberfläche

Die lokale Weboberfläche zeigt
die Abfahrten in einer großen, displayähnlichen Ansicht, den Hardwarezustand
des Raspberry Pi (CPU, RAM und freien SD-Speicher) sowie einen kontrollierten
Button zum Neustart des Systems.

Für den direkten Zugriff im selben LAN die vom Installer ausgegebene Adresse
öffnen:

```text
https://<raspberry-pi-ip>:8080/
```

Falls der Router dem Raspberry Pi später eine andere Adresse gibt, aktualisiert
`configure-web.sh` das Zertifikat bei Bedarf:

```bash
cd /opt/hvv-anzeiger
./configure-web.sh
sudo systemctl restart hvv-anzeiger-web
```

Alternativ kann weiterhin ein lokaler SSH-Tunnel verwendet werden:

```bash
ssh -L 8080:127.0.0.1:8080 <benutzer>@<raspberry-pi-ip>
```

Danach auf dem eigenen Rechner `https://127.0.0.1:8080` öffnen und die
Zertifikatswarnung bestätigen.

Für einen Kiosk- oder Zweitbildschirm ohne Einstellungen, Hardwarestatus und
Neustartaktion gibt es den geschützten reinen Displaymodus:

```text
https://<raspberry-pi-ip>:8080/display
```

Die Seite aktualisiert Abfahrten ohne vollständiges Neuladen. Über „Standardansicht“
kommt man jederzeit zurück zum normalen Dashboard; auch dieser Wechsel bleibt
durch die Web-Anmeldung geschützt. Der reine Displaymodus zeigt die absolute
Abfahrtszeit wie das Hardware-Display; die Countdown-Einstellung betrifft das
Dashboard und die konfigurierbare Darstellung des Hardware-Displays.

Linien, Ziele, Uhrzeiten, Verspätungen und Ausfälle sind als lesbare Liste
strukturiert. Datenalter und letzter erfolgreicher Abruf bleiben auch bei
Netzproblemen sichtbar. Wiederholungen warten mit zunehmendem Backoff;
zu alte Abfahrten werden nach derselben Altersgrenze wie auf der Hardware
ausgeblendet. „Aktualisierung pausieren“ ermöglicht ungestörtes Lesen.
Vollbild ist per Button oder F11 möglich und bleibt durch die Web-Anmeldung
geschützt. Tastaturfokus, reduzierte Bewegung, Textvergrößerung und mobile
Darstellung werden automatisch geprüft.

Die [Kiosk- und Accessibility-Anleitung](docs/kiosk-accessibility.md) erklärt
Chromium-Start, Rückkehr, Fehlerverhalten und die Grenzen der Prüfungen.
CI-Berichte enthalten axe-Ergebnisse sowie Desktop-/Mobil-Screenshots.

<details>
<summary>Displaymodus auf Desktop und Mobilgerät ansehen</summary>

![Displaymodus auf Desktop](docs/kiosk-desktop.png)

![Displaymodus auf Mobilgerät](docs/kiosk-mobile.png)

</details>

Der Webdienst läuft als lokaler Dienst auf dem Raspberry Pi und ist durch eine
Anmeldung geschützt. Der Benutzername lautet:

```text
Benutzername: hvv-anzeiger
```

Bei einer Neuinstallation wird die Weboberfläche zunächst mit
`hvv-anzeiger` / `hvv-anzeiger` eingerichtet und verlangt beim ersten Login ein
neues Passwort mit mindestens 12 Zeichen. Bis dahin bleibt die Weboberfläche
auf der Passwortänderung; die ESP32-API ist mit ihrem separaten zufälligen
Schlüssel geschützt. Individuelle Passwörter bleiben bei Updates erhalten.
Weitere Passwortänderungen sind auf der Einstellungsseite unter „Weboberfläche“
möglich.
Gespeichert wird nur ein gesalzener Passwort-Hash mit restriktiven Dateirechten.

Der Webserver verarbeitet den TLS-Verbindungsaufbau in separaten, auf höchstens
32 gleichzeitige Verbindungen begrenzten Threads mit fünf Sekunden Zeitgrenze.
Unvollständige Verbindungen blockieren dadurch nicht die Verbindungsannahme.

<details>
<summary>Manuellen Webstart und TLS-Konfiguration anzeigen</summary>

Alternativ kann die Oberfläche testweise direkt im Terminal gestartet werden:

```bash
.venv/bin/hvv-web --config config.json --cache var/stations.json \
  --departure-cache var/departures.json
```

Ohne weitere Optionen ist sie nur lokal auf dem Raspberry Pi erreichbar. Für
den direkten Zugriff im LAN müssen Passwortschutz und TLS gemeinsam gesetzt
werden:

```bash
.venv/bin/hvv-web --host 0.0.0.0 --port 8080 \
  --tls-certfile /etc/hvv-anzeiger/web.crt \
  --tls-keyfile /etc/hvv-anzeiger/web.key
```

Zusätzlich müssen `HVV_WEB_PASSWORD_HASH`, `HVV_WEB_PASSWORD_MUST_CHANGE` und
`HVV_ESPHOME_API_TOKEN` in `/opt/hvv-anzeiger/var/web.env` gesetzt werden. Der
Installer erzeugt sie automatisch:

```text
HVV_WEB_PASSWORD_HASH=...
HVV_WEB_PASSWORD_MUST_CHANGE=1
HVV_ESPHOME_API_TOKEN=...
```

Die Oberfläche akzeptiert das Passwort als Browser-Anmeldung. Ohne
Passwort-Hash oder TLS-Zertifikat startet sie bei einer nicht-lokalen
Bind-Adresse nicht. Unverschlüsseltes Basic Auth über HTTP ist damit für den
Remote-Betrieb ausgeschlossen. Auch lokal sind alle schreibenden Formulare
gegen Cross-Site-Requests geschützt.

Das Standardpasswort `hvv-anzeiger` ist nur für den ersten Login gedacht; die
Oberfläche blockiert alle anderen Seiten, bis ein individuelles Passwort
gesetzt ist. Der separate zufällige CYD-Schlüssel erlaubt ausschließlich den
schreibgeschützten ESPHome-Abfahrtsfeed. Unverschlüsseltes Basic Auth über HTTP
wird für den LAN-Zugriff nicht unterstützt.

</details>

### Persistenter Abfahrtscache

Der letzte erfolgreiche Abruf wird als begrenzter Abfahrtsstand in
`var/departures.json` gespeichert. Der Cache enthält nur die bereits gefilterten
Abfahrten und den ursprünglichen Abrufzeitpunkt, keine Geofox-Zugangsdaten und
keine rohe API-Antwort. Display- und Webdienst verwenden dieselbe Datei. Der
Standardpfad lässt sich mit `--departure-cache` oder `HVV_DEPARTURE_CACHE`
ändern. Der Container legt den Cache unter `/data/departures.json` im persistent
gemounteten Datenverzeichnis ab.

`api.max_stale_age_minutes` steuert, wie lange diese Abfahrten bei einem
Geofox-Fehler nach einem Neustart noch sichtbar bleiben (Standard: fünf
Minuten). Danach werden die Zeilen ausgeblendet; Datenalter, Fehlerstatus und
nächster Versuch bleiben sichtbar. Der Abrufzeitpunkt bleibt der ursprüngliche
Zeitpunkt und wird bei einem Neustart nicht erneuert. Lesen des Caches löst
keine zusätzliche Geofox-Anfrage aus.

Die Datei `var/departures.key` schützt den Cache mit einer HMAC-Prüfsumme. Eine
private Sperrdatei serialisiert Schlüsselanlage und Snapshot-Schreiben zwischen
Display- und Webdienst. Snapshot und erneuerter Schlüssel werden atomar ersetzt;
alle drei Dateien haben Modus `0600`. Beschädigte, zu große, verlinkte, fremde
oder veränderte Dateien werden ignoriert und erst nach einem erfolgreichen
Geofox-Abruf ersetzt. Ein beschädigter oder unsicherer HMAC-Schlüssel wird bei
diesem Abruf atomar erneuert. Es gibt höchstens einen Snapshot, einen Schlüssel
und eine Sperrdatei; eine Bereinigung alter Snapshots ist nicht nötig. Ältere
Installationen starten ohne Migration und legen die drei Dateien nach dem
nächsten erfolgreichen Abruf an. Der Installer übernimmt sie bei Updates
zusammen mit den übrigen regulären Dateien aus `var/`.

Davon getrennt speichert `var/geofox-rate-limit.json` den gemeinsamen
Anfragetakt und eine aktive Geofox-Wartefrist. Display- und Webdienst verwenden
dieselbe Datei, damit sie Anfragen nicht parallel oder vor Ablauf von
`Retry-After` starten. Sie enthält weder Abfahrten noch Zugangsdaten. Im
Container liegt sie unter `/data/geofox-rate-limit.json`.

Wenn der Cache manuell entfernt werden soll, beide Dienste stoppen und die drei
Dateien löschen: `var/departures.json`, `var/departures.key` und
`var/departures.lock`.

Der Installer gibt `var/config.json` dem Dienstbenutzer `hvv-anzeiger` mit den
Rechten `0640`. `config.json` verweist darauf. Nach einer Konfigurationsänderung
hat die neue Datei die restriktiveren Rechte `0600`. Die Weboberfläche benötigt
nur Schreibrechte im Laufzeitverzeichnis, nicht auf den Anwendungscode.

<details>
<summary>Weboberfläche und Einstellungen in Bildern</summary>

Beispielansicht der lokalen Oberfläche:

![V2.2: lokale Abfahrtsanzeige mit Hardwarestatus](docs/web-dashboard.png)

Die Einstellungsseite zeigt die editierbare Konfiguration und erklärt die
Bedeutung der einzelnen Konfigurationsbereiche:

![V2.2: lokale Einstellungen mit Konfigurationseditor](docs/web-settings.png)

Haltestellen und Linien werden als eigene Karten gepflegt. Dadurch müssen
Nutzer kein verschachteltes JSON bearbeiten:

![V2.2: lokale Stations- und Routenkonfiguration](docs/web-stations.png)

</details>

Die Eingabe unter „Name“ fragt passende Geofox-Vorschläge ab und zeigt sie
direkt darunter. Nach der Auswahl werden Name, Stadt und Geofox-ID übernommen;
ein freies Anzeige-Kürzel mit 1 bis 3 Anfangsbuchstaben wird vorgeschlagen. Die
Vorschläge sind nicht vollständig oder garantiert korrekt. Im Zweifel gilt die
[offizielle Geofox-GTI-Dokumentation](https://gti.geofox.de/).

Die Einstellungsseite enthält alle Werte aus `config.json` und macht sie als
verständliche Eingabefelder editierbar; jeder Wert hat einen eigenen
„Auf Standard zurücksetzen“-Button. Sie erklärt die Bereiche `api` (Geofox-Verbindung und
Abfrageverhalten), `display` (SPI, GPIO, Drehung, Farben, Zeitdarstellung und
Haltestellenkürzel),
`night_shutdown` (Nachtzeitraum) und `stations` (Haltestellen, Kürzel, Linien
und Ziele). Vor dem Speichern wird die gesamte Konfiguration mit denselben
Regeln wie beim Displaystart geprüft. Zugangsdaten werden nicht in
`config.json` geschrieben und niemals in der Abfahrtsansicht ausgegeben.

#### Sicherung und Wiederherstellung

Auf der Einstellungsseite öffnet **Sicherung & Wiederherstellung** den Bereich
`/config-backup`. Dort kann die aktive Konfiguration redigiert heruntergeladen,
eine lokale Sicherung angelegt, eine Exportdatei importiert oder ein früherer
Stand wiederhergestellt werden.

Beispielansichten aus der lokalen Entwicklung:

![Konfigurationssicherung im Webinterface](docs/config-backup.png)
![Änderungsvorschau vor der Wiederherstellung](docs/config-preview.png)

Der Import läuft in zwei Schritten:

1. **Import prüfen** kontrolliert die gesamte Konfiguration mit denselben
   Regeln wie beim Start und zeigt die alten und neuen Werte.
2. Die Bestätigungs-Checkbox setzen und **Änderungen anwenden** wählen.
   Erst dann wird gespeichert. **Abbrechen** verändert nichts.

Die Vorschau gilt zehn Minuten; höchstens 20 offene Vorschauen bleiben erhalten.
Ändert sich die aktive Konfiguration vor der Bestätigung, muss die Vorschau
erneut geprüft werden. Die Prüfung arbeitet offline. Sie bestätigt die
Konfigurationsregeln, aber weder die Erreichbarkeit einer Haltestelle noch
die angeschlossene Hardware.

Exports enthalten ausschließlich API-Einstellungen, Anzeige, Nachtruhe und
Haltestellen. Geofox-Anwendungs-ID, API-Passwort, Webpasswort-Hash, Environment-
Dateien und unbekannte Zusatzfelder werden nicht exportiert. Haltestellen
können persönliche Orte erkennen lassen; vor dem Weitergeben prüfen.

<details>
<summary>Backup-Formate, Kompatibilität, Aufbewahrung und Dateischutz</summary>

JSON-Exporte tragen `format: "hvv-anzeiger-config"` und aktuell
`schema_version: 1`, höchstens 256 KiB. Neue HVV-Anzeiger-Versionen müssen alle
bisher veröffentlichten Backup-Schemata weiterhin lesen und vor der Vorschau
migrieren. Die Schema-Version ist unabhängig von der App-Version. Historische
Standardwerte werden explizit übernommen, damit eine Sicherung ihr Verhalten
auch bei geänderten Defaults behält. Auch interne Sicherungen speichern ihre
Schema- und Erzeuger-Version; frühere vollständige `config.json`-/`.bak`-Dateien
ohne Versionshülle können direkt importiert werden und werden als Legacy-V1
gelesen. Unbekannte neuere Schemata, fremde Formate, unbekannte Felder,
falsche Datentypen, doppelte JSON-Schlüssel und ungültige Einstellungen werden
abgelehnt. Zugangsdaten müssen auf einem neuen Pi separat eingerichtet werden.

Vor Änderungen über Webeinstellungen, Import/Restore, die Konfigurations-CLI
und das Haltestellenskript wird das Original unter `var/config-backups`
gesichert. Es bleiben höchstens zehn Dateien erhalten (maximal 512 KiB je
Datei einschließlich Versionshülle), mit Verzeichnisrechten `0700` und
Dateirechten `0600`. Interne Backups
bewahren auch einen beschädigten Ausgangsstand und möglicherweise früher
versehentlich eingetragene Zusatzfelder auf. **Diese internen Dateien nicht
direkt teilen:** Für Support ausschließlich **Redigiert exportieren** oder den
CLI-Export verwenden. Ein beschädigtes Backup kann nicht exportiert oder
automatisch wiederhergestellt werden; ein gültiger älterer Stand kann eine
beschädigte aktive Konfiguration reparieren.

Abweichende Konfigurationsdateinamen verwenden ein eigenes
`var/config-backups-…`-Verzeichnis, damit ihre Historie nicht mit der aktiven
Standardkonfiguration vermischt wird.

Dateisperren schützen parallele Web-/CLI-Schreibvorgänge. Kandidat und Backup
werden vor dem atomaren Ersetzen auf Datenträger synchronisiert. Scheitert
Validierung, Sicherung oder Ersetzen, bleibt die aktive Datei erhalten.
Eigene temporäre Dateien eines abgebrochenen Vorgangs werden beim nächsten
Schreibvorgang bereinigt. Auf Unix bleiben Eigentümer und Gruppe der aktiven
Konfiguration auch bei einem CLI-Aufruf mit `sudo` erhalten.

</details>

<details>
<summary>Sicherung und Wiederherstellung per Kommandozeile</summary>

CLI-Beispiel auf dem installierten Pi:

```bash
cd /opt/hvv-anzeiger
sudo -u hvv-anzeiger .venv/bin/python -m hvv_display.config_backup \
  --config config.json export --output /tmp/hvv-sicherung.json
sudo -u hvv-anzeiger .venv/bin/python -m hvv_display.config_backup \
  --config config.json preview --file /tmp/hvv-sicherung.json
```

Der Export legt eine neue Datei mit `0600` an und überschreibt keine bestehende
Datei. Die Vorschau gibt `base_revision`, `candidate_revision` und `changes`
aus. Nach Prüfung der Änderungen beide Revisionswerte unverändert übernehmen:

```bash
sudo -u hvv-anzeiger .venv/bin/python -m hvv_display.config_backup \
  --config config.json apply --file /tmp/hvv-sicherung.json \
  --base-revision WERT_AUS_DER_VORSCHAU \
  --candidate-revision WERT_AUS_DER_VORSCHAU --confirm
```

Für eine vorhandene Sicherung statt `--file` die von `backups` ausgegebene ID
mit `--backup ID` bei `preview` und `apply` verwenden. `export --backup ID`
erzeugt einen redigierten Export dieser Sicherung. Der Befehl `backup` sichert
ohne Änderung und empfiehlt sich **vor manuellen Dateiedits**. CLI-Exit-Code
0 bedeutet Erfolg, 2 ungültige Eingabe/Dateizugriff und 3 einen Konflikt.
Web und CLI verändern bei Import/Restore keine Zugangsdaten und übertragen
keine Konfiguration an Dritte. Der Displaydienst übernimmt erfolgreiche
Änderungen bei der nächsten Aktualisierung.

</details>

Bestehende Installationen einmal mit `./update.sh` aktualisieren, damit die
Konfiguration in das beschreibbare Laufzeitverzeichnis migriert wird. Der
bisherige Pfad `/opt/hvv-anzeiger/config.json` bleibt nutzbar; der Installer
bewahrt bestehende Konfiguration und Sicherungen und verwendet weiterhin
seinen Rollback bei fehlgeschlagenem Update.

#### Werte in der Weboberfläche

Die Einstellungsseite bildet die vollständige Konfiguration ab:

- `api`: Geofox-Adresse und API-Version, Aktualisierungsabstand, Timeout,
  Anzahl der sichtbaren Abfahrten sowie Zeitfenster für neue und veraltete
  Daten.
- `display`: SPI-Port und Gerät, GPIO-Pins, Drehung, SPI-Takt und
  Rot-/Blau-Farbkanäle.
- `night_shutdown`: Aktivierung sowie Beginn und Ende des Nachtfensters.
- `stations`: Haltestellenkarten mit Name, Stadt, optionaler Geofox-ID,
  Anzeige-Kürzel und beliebig vielen Linien-Ziel-Kombinationen. Die
  Linienauswahl kann zusätzlich Verkehrsmittelkennung und einen Richtungs- oder
  Zielstationsfilter speichern.

Jeder Wert hat eine kurze Erklärung und einen Button „Auf Standard
zurücksetzen“. Änderungen werden erst gespeichert, nachdem die vollständige
Konfiguration mit denselben Regeln wie beim Programmstart validiert wurde.

Für Haltestellen empfiehlt sich dieser Ablauf:

1. „Haltestelle hinzufügen“ wählen oder eine vorhandene Karte öffnen.
2. Einen Namen eingeben und einen Geofox-Vorschlag direkt darunter auswählen.
   Stadt und Geofox-ID werden übernommen; ein freies Anzeige-Kürzel wird
   vorgeschlagen.
3. „Verfügbare Linien laden“ wählen. Die Linien sind nach Verkehrsmittel
   gruppiert; mit dem Suchfeld lässt sich eine konkrete Linie schnell finden.
4. Gewünschte Linien anklicken. Die markierten Karten zeigen die Auswahl an;
   die Zahl „x von y ausgewählt“ hilft bei der Kontrolle.
5. Für jede aktivierte Linie optional „Richtung“ oder „Zu Zielstation …“
   festlegen. „Richtung“ lässt auch Kurzläufer zu, das Ziel ist strenger.
6. Das vorgeschlagene Kürzel prüfen oder anpassen und unten „Speichern und
   prüfen“ wählen.

Die Oberfläche zeigt den nächsten Schritt direkt an: „1 · Haltestelle
auswählen“, „2 · Linien laden“, „3 · Linien auswählen“ oder „4 · Richtung/Ziel
prüfen“. Eine Richtung oder Zielstation ist optional; ohne Filter werden alle
Fahrten der ausgewählten Linie berücksichtigt.

Die Geofox-Auswahl ist der reguläre Einrichtungsweg. Die manuelle
Routenbearbeitung bleibt nur als Legacy-/Fallback-Option für bestehende oder
von Geofox nicht abgedeckte Konfigurationen verfügbar.

Für einen dauerhaften Start kann die mitgelieferte Unit verwendet werden:

```bash
sudo install -m 0644 systemd/hvv-anzeiger-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hvv-anzeiger-web
```

Die Weboberfläche speichert geänderte Geofox-Zugangsdaten in
`/opt/hvv-anzeiger/var/credentials.env` mit den Dateirechten `0600`. Der
Displaydienst prüft Konfiguration und Zugangsdaten vor jeder Aktualisierung
auf Änderungen und übernimmt gültige gespeicherte Werte direkt. Nach dem
Speichern erscheint eine kurze Bestätigung in der Oberfläche; ein Neustart ist
für diese Werte normalerweise nicht erforderlich. Geänderte Displayparameter
werden automatisch durch eine erneute Displayinitialisierung übernommen.

Falls künftig eine Änderung einen Neustart voraussetzt, zeigt die Oberfläche
nach dem Speichern ausdrücklich eine Abfrage mit einer Schaltfläche zum
Neustart. Ein manueller Neustart bleibt möglich:

```bash
sudo systemctl restart hvv-anzeiger
```

Der Neustart-Button benötigt eine gezielte sudoers-Regel, weil der Dienst als
unprivilegierter Benutzer läuft. Optional kann ein Administrator
`/etc/sudoers.d/hvv-anzeiger-web` mit folgendem Inhalt anlegen und danach
`visudo -c` ausführen:

```text
hvv-anzeiger ALL=(root) NOPASSWD: /usr/bin/systemctl reboot
```

Die mitgelieferte Web-Unit verwendet bereits `sudo -n systemctl reboot`. Ohne
diese Regel bleibt der Button sicher wirkungslos und zeigt einen
Berechtigungsfehler.

Die aktive Konfiguration liegt unter:

```text
/opt/hvv-anzeiger/config.json
```

Eine manuelle Änderung außerhalb der Weboberfläche wird ebenfalls bei der
nächsten Aktualisierung erkannt. Ein Neustart kann weiterhin ausdrücklich
erforderlich sein, wenn die Datei während eines laufenden Vorgangs geändert
wird oder die systemd-Unit selbst angepasst wurde:

```bash
sudo nano /opt/hvv-anzeiger/config.json
sudo systemctl restart hvv-anzeiger
```

[`config.example.json`](config.example.json) enthält eine vollständige
Beispielkonfiguration. Pflichtfelder müssen gesetzt sein. Wird ein optionales
Feld weggelassen, gilt der hier dokumentierte Code-Default.

### API-Defaults

<details>
<summary>Felder, Standardwerte und Beispiele anzeigen</summary>

| Feld | Default | Bedeutung und Grenze |
|---|---:|---|
| `api.base_url` | Pflichtfeld | muss `https://gti.geofox.de/gti/public` verwenden |
| `api.version` | `63` | Geofox-GTI-API-Version |
| `api.refresh_seconds` | `15` | Aktualisierungsabstand; mindestens 15 Sekunden |
| `api.request_timeout_seconds` | `8` | HTTP-Zeitlimit in Sekunden; größer als 0 |
| `api.max_departures` | `5` | sichtbare Abfahrten; 1 bis 5 |
| `api.max_time_offset_minutes` | `90` | betrachteter Zeitraum ab jetzt; größer als 0 |
| `api.max_stale_age_minutes` | `5` | maximale Anzeigezeit alter Abfahrtszeilen bei einem Fehler |

`api.base_url` muss eine HTTPS-URL auf dem offiziellen Host `gti.geofox.de`
ohne eingebettete Zugangsdaten, Query-Parameter oder Fragment sein.

</details>

### Display-Defaults

<details>
<summary>Felder, Standardwerte und Beispiele anzeigen</summary>

| Feld | Default | Bedeutung und Grenze |
|---|---:|---|
| `display.spi_port` | `0` | SPI-Port |
| `display.spi_device` | `0` | SPI-Gerät beziehungsweise Chip-Select |
| `display.gpio_dc` | `24` | GPIO-Nummer für Data/Command |
| `display.gpio_reset` | `25` | GPIO-Nummer für Reset |
| `display.rotate` | `0` | Drehung; erlaubt sind 0, 1, 2 oder 3 |
| `display.bus_speed_hz` | `16000000` | SPI-Takt; größer als 0 |
| `display.bgr` | `false` | bei vertauschtem Rot und Blau auf `true` setzen |
| `display.show_station_label` | `true` | blaues Haltestellen-Kürzel in Display und Web anzeigen; bei mehreren Haltestellen ohne Kürzel nicht mehr direkt erkennbar |
| `display.time_mode` | `countdown` | `countdown` für Minuten bis Abfahrt oder `departure_time` für die Uhrzeit in Hardware-Display und Dashboard; `/display` zeigt immer die absolute Abfahrtszeit |
| `display.minute_unit` | `min` | Countdown-Einheit `min`, `m` oder `none`; bei `departure_time` nicht relevant |

Für ein um 180 Grad gedrehtes Display üblicherweise `display.rotate` auf `2`
setzen.

</details>

### Nachtmodus-Defaults

<details>
<summary>Felder, Standardwerte und Beispiele anzeigen</summary>

| Feld | Default | Bedeutung und Grenze |
|---|---:|---|
| `night_shutdown.enabled` | `false` | aktiviert den Nachtmodus |
| `night_shutdown.start` | `"21:00"` | Beginn in lokaler Hamburger Zeit als `HH:MM` |
| `night_shutdown.end` | `"06:30"` | Ende als `HH:MM`; muss vom Beginn abweichen |

Der Nachtmodus ist standardmäßig ausgeschaltet. Bei Aktivierung ist der Beginn
eingeschlossen und das Ende ausgeschlossen. Zeiträume über Mitternacht und
innerhalb desselben Tages werden unterstützt.

```json
"night_shutdown": {
  "enabled": true,
  "start": "21:00",
  "end": "06:30"
}
```

Im Nachtfenster schreibt die Anwendung einmal ein schwarzes Bild und pausiert
Geofox-Abfragen. Die Hintergrundbeleuchtung wird dabei nicht elektrisch
abgeschaltet.

</details>

### Haltestellen und Verbindungen

Die Bedienung im Browser steht unter [Eigene Haltestellen am Pi anzeigen](#eigene-haltestellen-am-pi-anzeigen).

<details>
<summary>Felder, Standardwerte und Beispiele anzeigen</summary>

| Feld | Default | Bedeutung und Grenze |
|---|---|---|
| `stations` | Pflichtfeld | mindestens eine Haltestelle |
| `stations[].name` | Pflichtfeld | Geofox-Haltestellenname |
| `stations[].city` | `"Hamburg"` | Stadt für die Haltestellensuche |
| `stations[].id` | kein Default | optionale eindeutige Geofox-ID |
| `stations[].label` | erste freie 1–3 Buchstaben des Namens | eindeutiges Anzeige-Kürzel |
| `stations[].routes` | Pflichtfeld | mindestens eine erlaubte Linie-Ziel-Kombination |
| `stations[].routes[].line` | Pflichtfeld | Linienbezeichnung, zum Beispiel `"21"` |
| `stations[].routes[].destination` | Pflichtfeld, außer bei `line_id` | erwartetes Fahrtziel oder gespeicherter Filtername |
| `stations[].routes[].line_id` | optional | Geofox-Linienkennung für multimodale Linien, zum Beispiel `"line:U2"` |
| `stations[].routes[].product` | optional | von Geofox gelieferte Verkehrsart, zum Beispiel `"UBAHN"` |
| `stations[].routes[].filter_mode` | optional | `direction` für eine Richtung oder `destination` für eine Zielstation |
| `stations[].routes[].filter_station_ids` | optional | Geofox-IDs der erlaubten Richtungs- oder Zielstationen |

Beispiel:

```json
{
  "name": "Recknitzstraße",
  "city": "Hamburg",
  "id": "Master:82015",
  "label": "R",
  "routes": [
    {
      "line": "21",
      "destination": "U Niendorf Nord"
    }
  ]
}
```

Fehlt `stations[].id`, sucht die Anwendung die Haltestelle bei Geofox und
speichert die gefundene ID unter
`/opt/hvv-anzeiger/var/stations.json`. Bei mehreren gleichnamigen Treffern muss
die gewünschte ID ausdrücklich in `config.json` eingetragen werden.

Linien und Ziele werden tolerant gegenüber Groß- und Kleinschreibung, Umlauten
und Schreibweisen wie `Straße` und `Strasse` verglichen. Ein zusätzliches
Verkehrsmittel-Präfix im Geofox-Ziel, beispielsweise `S Elbgaustraße`, wird
ebenfalls berücksichtigt.

</details>

### Haltestellen mit Codex anpassen

<details>
<summary>Optionale Anleitung für Codex anzeigen</summary>

Das Repository enthält den Skill `$adjust-hvv-stations`. Beispiel:

```text
Nutze $adjust-hvv-stations und ersetze die vorkonfigurierten Verbindungen durch
Linie 5 Richtung Hauptbahnhof ab Rathausmarkt.
```

Der Skill ändert ausschließlich den Haltestellenbereich, validiert anschließend
die vollständige Konfiguration und legt bei Änderungen an einer Installation
eine Sicherung an. Unbekannte Geofox-IDs werden nicht geraten, sondern beim
nächsten Programmstart aufgelöst. Zugangsdaten werden weder gelesen noch in die
Konfiguration übernommen.

</details>

### Andere WLAN-Schnittstelle

Der Dienst überwacht standardmäßig `wlan0`. Falls die Schnittstelle anders
heißt:

```bash
sudo systemctl edit hvv-anzeiger
```

Eintragen:

```ini
[Service]
Environment=HVV_WIFI_INTERFACE=DEINE_WLAN_SCHNITTSTELLE
```

Übernehmen:

```bash
sudo systemctl daemon-reload
sudo systemctl restart hvv-anzeiger
```

## Betrieb und Updates

### Verhalten beim Systemstart

`install.sh` aktiviert die Anwendung dauerhaft als systemd-Dienst. Nach einem
Neustart oder einer wiederhergestellten Stromversorgung:

1. systemd startet den Anzeigedienst ohne Benutzeranmeldung.
2. Bis zur Synchronisierung der Systemzeit erscheint
   `ZEIT NICHT SYNCHRON`; Geofox wird noch nicht abgefragt.
3. Bei fehlendem WLAN erscheint `KEIN WLAN`.
4. Sobald Zeit und Netzwerk verfügbar sind, lädt die Anwendung aktuelle Daten
   und startet den normalen 15-Sekunden-Zyklus.
5. Bei einem Absturz oder blockierten Prozess startet systemd die Anwendung
   erneut.

Der Installer selbst wird nicht bei jedem Boot ausgeführt. Er dient nur der
Installation und Aktualisierung.

Ein harter Stromausfall kann unabhängig von dieser Anwendung eine beschriebene
microSD-Karte beschädigen. Für häufige Unterbrechungen sind ein zuverlässiges
Netzteil und gegebenenfalls eine kleine USV sinnvoll.

### Display nach einem Wackelkontakt

Wenn die SPI-Verbindung zum ILI9341 kurz unterbrochen war, fängt die Anwendung
den Übertragungsfehler ab und beendet den Dienst nicht. Sie verwirft den
unterbrochenen Displaytreiber, initialisiert ihn beim nächsten Aktualisierungs-
zyklus neu und schreibt anschließend den vollständigen aktuellen Frame erneut.
Der Renderzustand wird dabei bewusst zurückgesetzt, damit auch ein unveränderter
Abfahrtsstand erneut auf das Display übertragen wird.

Das funktioniert, sofern der physische Kontakt wieder stabil ist. Bleibt der
Wackelkontakt bestehen, versucht der Dienst die Wiederherstellung bei jedem
weiteren Zyklus und protokolliert die Fehler im Journal:

```bash
journalctl -u hvv-anzeiger -f
```

### Dienst steuern

```bash
systemctl status hvv-anzeiger
sudo systemctl restart hvv-anzeiger
sudo systemctl stop hvv-anzeiger
sudo systemctl start hvv-anzeiger
```

### Protokolle

```bash
journalctl -u hvv-anzeiger -n 100 --no-pager
journalctl -u hvv-anzeiger -f
```

Das Systemjournal wird wöchentlich rotiert. Archivierte Einträge über sieben
Tage werden entfernt und archivierte Journale auf insgesamt 100 MiB begrenzt.
Die Bereinigung betrifft das gesamte systemd-Journal des Raspberry Pi.

```bash
systemctl status hvv-anzeiger-log-cleanup.timer
journalctl --disk-usage
```

### Zugangsdaten ändern

```bash
cd /opt/hvv-anzeiger
./configure-credentials.sh --force
sudo systemctl restart hvv-anzeiger
```

Die Zugangsdaten liegen unter `/etc/hvv-anzeiger.env`, gehören `root:root` und
haben die Dateirechte `0600`.

### Anwendung aktualisieren

Für ESP32-Firmware gilt die [ESP32-Updateanleitung](docs/esp32-setup.md#firmware-aktualisieren).
Home-Assistant-Paket und Backend werden gemäß
[Home-Assistant-Anleitung](docs/home-assistant.md#updates-für-hintergrunddienst-und-home-assistant) aktualisiert.
Die folgenden Schritte aktualisieren die Raspberry-Pi-Installation.

Eine neue Version wird auf dem Raspberry Pi aus dem ursprünglichen Checkout
installiert. Die laufenden Dienste müssen vorher nicht manuell gestoppt werden;
der Installer bereitet die neue Version getrennt vor und aktiviert sie erst nach
erfolgreicher Prüfung.

Im ursprünglich geklonten Repository auf die aktuelle `main`-Version wechseln.
Dafür kann das mitgelieferte Update-Skript verwendet werden:

```bash
cd ~/hvv-anzeiger
./update.sh
```

Das Skript prüft, dass es als normaler Benutzer in einem sauberen `main`-
Checkout ausgeführt wird, lädt die aktuelle Version per Fast-Forward und
startet anschließend `install.sh`. Dabei wird auch `configure-web.sh` ausgeführt,
damit die aktuelle lokale IPv4-Adresse und das passende TLS-Zertifikat verwendet
werden. Dadurch werden lokale Änderungen nicht überschrieben. Das Skript führt
bewusst kein `sudo` selbst aus; die beiden Einrichtungsskripte fragen die
benötigten Rechte bei Bedarf über `sudo` ab.

Die einzelnen Schritte sind weiterhin auch manuell möglich:

```bash
cd ~/hvv-anzeiger
git status --short
git fetch origin --tags
git pull --ff-only origin main
./install.sh
```

Für eine bestimmte veröffentlichte Version stattdessen den gewünschten Tag
auschecken und anschließend den Installer starten:

```bash
git fetch origin --tags
git checkout <versions-tag>
./install.sh
```

Beispiel für eine veröffentlichte Version: `git checkout V2.3.0`. Ein
Versions-Tag sollte nur verwendet werden, wenn er im Repository tatsächlich
vorhanden ist.

Anschließend:

```bash
systemctl status hvv-anzeiger --no-pager
systemctl status hvv-anzeiger-web --no-pager
cd /opt/hvv-anzeiger
./diagnose.sh
```

Ein normales Anwendungsupdate benötigt keinen Neustart des Raspberry Pi. Die
laufenden Dienste werden vom Installer aktualisiert und neu gestartet.
Vorhandene `config.json`, Zugangsdaten und die Webkonfiguration bleiben
erhalten; neue Defaults überschreiben eine bestehende Konfiguration nicht.
Öffne danach die Weboberfläche unter der vom Installer ausgegebenen Adresse
`https://<raspberry-pi-ip>:8080/`. Falls sich die IP geändert hat, zuerst
`cd /opt/hvv-anzeiger && ./configure-web.sh` und danach
`sudo systemctl restart hvv-anzeiger-web` ausführen.

Schlägt `git pull` wegen eigener lokaler Änderungen fehl, diese Änderungen nicht
ungeprüft überschreiben. Zuerst sichern oder in Git committen. Der Installer
legt während des Updates außerdem eine vorherige Installation an und stellt sie
automatisch wieder her, wenn Prüfung oder Dienststart der neuen Version
fehlschlagen.

Falls das ursprüngliche Repository nicht mehr existiert:

```bash
cd ~
git clone https://github.com/Ben1991/hvv-anzeiger.git
cd hvv-anzeiger
./install.sh
```

Die bestehende Installation und Konfiguration werden übernommen. Schlägt die
Prüfung oder der Start fehl, stellt der Installer automatisch die vorherige
funktionsfähige Installation wieder her.

### Vorschau ohne Display

Nur das Layout als PNG:

```bash
cd /opt/hvv-anzeiger
.venv/bin/python -m hvv_display.preview preview.png
```

Mit aktuellen Geofox-Daten als PNG:

```bash
cd /opt/hvv-anzeiger
set -a
. /etc/hvv-anzeiger.env
set +a
.venv/bin/python -m hvv_display \
  --config config.json --once --output preview.png
```

## Fehlerverhalten und Diagnose

| Situation | Anzeige | Automatische Reaktion |
|---|---|---|
| WLAN getrennt | `KEIN WLAN`; letzter Datenstand bleibt sichtbar | neue Abfrage nach Wiederverbindung |
| Geofox vorübergehend nicht erreichbar | `DATEN VERALTET` mit Datenalter und letztem erfolgreichen Abruf; letzter Stand bleibt sichtbar | wachsender Abstand bis maximal fünf Minuten |
| Daten älter als `api.max_stale_age_minutes` | Abfahrten verschwinden; Fehlerstatus, Datenalter und nächster Versuch bleiben sichtbar | weitere Abrufversuche |
| Geofox-Anfragelimit erreicht | Stale-Status mit nächstem Versuch | `Retry-After` wird bis maximal eine Stunde berücksichtigt |
| Systemzeit nicht synchron | `ZEIT NICHT SYNCHRON` | keine Geofox-Abfrage bis zur Synchronisierung |
| Prozess abgestürzt oder länger als 90 Sekunden blockiert | letztes Bild bleibt kurz stehen | systemd startet den Dienst neu |
| ILI9341 nach kurzem Kontaktverlust weiß, obwohl SPI keinen Fehler meldet | weißes oder beschädigtes Bild | vorsorglicher Controller-Reset alle 60 Sekunden mit vollständigem Neuzeichnen |
| Nachtmodus aktiv | schwarzes Bild | keine Geofox-Abfrage bis zum Ende des Nachtfensters |

### Weißes Pi-Display nach einem Wackelkontakt

Der Pi-Dienst setzt den ILI9341-Controller automatisch alle 60 Sekunden über
den konfigurierten RST-Pin und zusätzlich per SPI-Software-Reset zurück,
überträgt seine Initialisierung erneut und zeichnet
das vollständige Bild neu. Das geschieht auch bei unverändertem Inhalt und im
Nachtmodus; dort bleibt das Zielbild schwarz. Der Reset benötigt rund 520 ms
Wartezeit zuzüglich SPI-Übertragung und kann kurz sichtbar sein. Zusätzliche
Geofox-Abfragen oder ein Neustart des Raspberry Pi sind dafür nicht nötig.
Der vorhandene systemd-Watchdog bleibt für einen blockierten Dienst zuständig.

Die Prüfung erfolgt im normalen Aktualisierungszyklus. Sobald die Kontakte
wieder zuverlässig verbunden sind, folgt der nächste Reset spätestens nach
60 Sekunden zuzüglich eines Aktualisierungszyklus und möglicher laufender
Netzwerkabfragen. Meldet SPI tatsächlich einen Fehler, wird die Verbindung
freigegeben und im nächsten Zyklus erneut geöffnet. Das luma-Treiberobjekt
bleibt auch bei längerem Ausfall erhalten. Die periodische Initialisierung
verwendet dieselbe SPI-Verbindung weiter. Bei Konfigurationswechsel und
regulärem Dienstende werden die bisherigen Verbindungen geschlossen.

Die Anzeige- und Statusschleife schläft höchstens 15 Sekunden, unabhängig vom
eingestellten Geofox-Abrufintervall; die Zahl der Geofox-Abfragen erhöht sich
dadurch nicht. Laufende Netzwerkaufrufe können die Schleife weiterhin verzögern.
Bei blockiertem Prozess greift der systemd-Watchdog nach 90 Sekunden. systemd
begrenzt das Stoppen auf zehn Sekunden und versucht Neustarts mit zehn Sekunden
Abstand dauerhaft weiter. Ein festhängender Kernel-/Hardwarezugriff kann
trotzdem einen physischen Eingriff erfordern.

Das Display liefert keine optische Rückmeldung: Ein erfolgreicher Schreibzugriff
und der Diagnosewert „Display verfügbar“ beweisen kein sichtbares Bild.
Dauerhaft getrennte Kontakte, eine fehlende Stromversorgung oder ein nicht
mehr ansprechbarer Controller lassen sich damit nicht reparieren. Vor Arbeiten
an der Verkabelung immer die Stromversorgung trennen und lose Kontakte dauerhaft
beheben. Ein Hardware-Reset oder ein Aus- und Einschalten kann weiterhin nötig
sein, wenn auch der RST-Pin nicht zuverlässig verbunden ist.

Automatisierte Nachweise und die noch am Pi auszuführende Abnahme stehen in
[Display-Wiederherstellung prüfen](docs/display-recovery-validation.md).

### Zeitschaltuhr und Neustart nach Stromunterbrechung

Bei einer abgeschlossenen Installation starten Anzeige und Webdienst nach
Rückkehr der Versorgung automatisch. Beide Dienste warten nicht auf ein
vollständig verfügbares WLAN oder den Abschluss der Zeitsynchronisierung.
Die Pi-Anzeige zeigt zunächst den Wartezustand; Geofox und der persistente
Abfahrtscache werden erst mit bestätigter Gerätezeit verwendet. Während eines
Netzwerkausfalls gelten weiterhin die Regeln für Datenalter und Wiederholung.

Zugangsdaten, Webpasswort und Haltestellen-Cache werden über eindeutige temporäre
Dateien gespeichert, synchronisiert und atomar veröffentlicht. Ein Abbruch
benötigt keinen nachträglichen Shutdown-Handler, um diese Dateien wieder lesen
zu können. Ein unlesbarer oder nicht schreibbarer Haltestellen-Cache blockiert
keine ansonsten erfolgreiche Online-Abfrage. Eine Gesundheitsdatei aus einem
früheren Linux-Boot wird nicht als aktueller gesunder Dienst ausgegeben.

Auch der Updatepfad wird vor der Veröffentlichung vollständig vorbereitet.
Der installierte Anwendungspfad bleibt beim Versionswechsel auf Linux mit
unterstütztem Dateisystem atomar auf eine vollständige alte oder neue Version
gerichtet; nach der Aktivierung werden keine Pakete mehr in die laufende
Version hinein neu installiert. Zertifikatserneuerungen behalten den Schlüssel
bei, sodass beide Zertifikatsstände dazu passen. Neue systemd-Units werden
ebenfalls atomar ersetzt. Details, Testnachweise und Wiederanlaufprüfung:
[Stromunterbrechungen und Kaltstart](docs/power-loss-recovery.md).

Das schützt die Anwendung, garantiert aber keinen beliebig oft hart
abgeschalteten Raspberry Pi: Eine SD-Karte kann durch Stromverlust selbst
beschädigt werden, und Linux muss sein Root-Dateisystem noch mounten können.
Für eine höhere Betriebssicherheit sind eine geeignete USV mit sauberem
Shutdown oder ein gezielt geplantes schreibgeschütztes System sinnvoll.
Dieser Installer ändert weder Partitionen noch Bootparameter, fsck-Reparaturregeln
oder das Root-Dateisystem automatisch. Der vorhandene Nachtmodus ist die
Alternative ohne täglichen Stromverlust, spart bei dauerhaft angeschlossener
Hintergrundbeleuchtung aber nur wenig Strom.

### Displayfehler in Home Assistant

Das aktualisierte [Home-Assistant-Paket](home-assistant/hvv.yaml) ergänzt
`sensor.hvv_display_error` und `binary_sensor.hvv_display_problem`.
`hvv_health_url` in `/config/secrets.yaml` muss auf
`https://<Hostname>:8080/api/diagnostics` zeigen. Es gilt dasselbe individuelle
Webpasswort wie für die Abfahrten. Paket und Secrets gemeinsam aktualisieren,
die HA-Konfiguration prüfen und Home Assistant neu starten.

Der Fehlersensor zeigt `none`, `initialization`, `reset`, `transfer` oder
`service_unavailable`; bei fehlendem Status ist er unbekannt beziehungsweise
nicht verfügbar. Seine Attribute enthalten Fehlerzahl, aufeinanderfolgende
Fehler, letzte Fehlerart und UTC-Zeit sowie Wiederherstellungsversuche und
erfolgreiche Wiederherstellungen. Der Problemsensor eignet sich für eine
Benachrichtigungsautomation. Nach erfolgreicher Bildausgabe verschwindet der
aktive Fehler; die Historie bleibt bis zum nächsten Dienstneustart erhalten.

Ein vorsorglicher Reset zählt als Wiederherstellungsversuch, nicht als Fehler.
Erst nach anschließender erfolgreicher Bildübertragung zählt er als erfolgreich.
Auch ein anfänglich nicht erreichbares Display wird im laufenden Dienst erneut
versucht und als Initialisierungsfehler gemeldet. Die Diagnoseabfrage liest nur
den lokalen Status, löst keine Geofox-Abfrage aus und liefert bei Gerätefehlern
HTTP 200 mit dem Fehler im JSON. `/api/health` behält seine HTTP-Statuscodes.
Stille Kontaktfehler und die tatsächliche Bildqualität sind ohne Rückmeldung
vom Display weiterhin nicht messbar; Versorgung und LED sind nicht schaltbar.

Erster Diagnoseweg:

```bash
cd /opt/hvv-anzeiger
./diagnose.sh
journalctl -u hvv-anzeiger -n 100 --no-pager
```

### Gesundheit, Monitoring und Support-Diagnose

Im Webinterface öffnet **Gesundheit & Diagnose** den neuen Bereich
`/diagnostics`. Er zeigt den Status des **Anzeigedienstes**, Version, Laufzeit,
Konfigurationsstatus, WLAN-Verbindung, Zeitsynchronisierung, Displaystatus,
letzten erfolgreichen Geofox-Abruf, Datenalter, veraltete Daten sowie
Wiederholungsversuche und Rate-Limit-Pausen. Die Statuswerte und die JSON-Ausgabe
sind dort direkt lesbar. **Aktualisieren** liest einen neuen Status, ohne eine
Geofox-Anfrage auszulösen. Unbekannte Werte werden ausdrücklich als unbekannt
angezeigt; der WLAN-Status beweist keine Internetverbindung.

Beispielansicht mit simulierten Statuswerten, keine Messung eines Raspberry Pi:

![Gesundheit und Diagnose im Webinterface](docs/health-diagnostics.png)

Der Anzeigedienst schreibt einen kleinen, atomar ersetzten Status nach
`var/health.json`. Die mitgelieferten systemd-Dienste verwenden gemeinsam
`/opt/hvv-anzeiger/var/health.json`; `HVV_HEALTH_FILE` überschreibt den Pfad.
Alternativ unterstützt der Anzeigedienst `--health-file DATEI`.
Nach einem Update beide Dienste neu starten, damit der Anzeigedienst den Status
bereitstellt und die Weboberfläche ihn liest. Die Datei hat die Rechte `0600`;
lokales Monitoring liest sie als Dienstbenutzer oder als root.

```bash
cd /opt/hvv-anzeiger
sudo -u hvv-anzeiger .venv/bin/python -m hvv_display.health \
  --file /opt/hvv-anzeiger/var/health.json
sudo -u hvv-anzeiger ./diagnose.sh --json
```

`diagnose.sh` ohne `--json` behält die bisherige ausführliche Diagnose.
Der JSON-Modus liest ausschließlich den vorhandenen Dienststatus, führt keine
Hardwaretests oder Geofox-Abrufe aus und benötigt keine Unix-Systemressourcen.

| Zustand | JSON `status` | HTTP `/api/health` | CLI-Exit-Code |
|---|---|---:|---:|
| Gesund | `healthy` | 200 | 0 |
| Veraltet / eingeschränkt, etwa offline, ohne Daten oder mit Rate-Limit | `degraded` | 503 | 1 |
| Nicht funktionsfähig: Dienst fehlt/beendet, Konfiguration ungültig, Display ausgefallen oder API-Anmeldung abgelehnt | `unavailable` | 500 | 2 |

Ein Lebenszeichen gilt nach `max(90, 3 × api.refresh_seconds)` Sekunden als
abgelaufen. Daten gelten bei fehlendem/fehlgeschlagenem Abruf oder ab
`api.max_stale_age_minutes` als veraltet. Die geplante Nachtruhe ist bei laufendem
Dienst und gültiger Konfiguration kein Ausfall; das Datenalter bleibt sichtbar.
Vor dem ersten Dienststatus oder bei fehlender/beschädigter Datei werden
`snapshot_available: false` und unbekannte Werte ausgegeben. Eine gültige
Konfiguration mit einem abgeschalteten Dienst meldet ausdrücklich einen Ausfall.

`/api/health` liefert dieselben festen Schlüssel mit `schema_version: 1`.
Zeitstempel sind UTC, Dauern ganze Sekunden; unbekannte Werte sind `null`.
Der lokale Webserver bindet standardmäßig an `127.0.0.1`. Bei der eingerichteten
LAN-Weboberfläche erfordern **Diagnose und Health-API** Anmeldung und TLS.
Auch auf Loopback bleiben diese Status-APIs geschützt. Eine enge Ausnahme ist
`/_healthz`: Sie liefert ausschließlich HTTP 204 und nur für Loopback-Clients;
damit prüft Compose den Webprozess, ohne Statusdaten offenzulegen. Auf anderen
Adressen greift die normale Anmeldung. Für passwortfreies lokales Monitoring
die Datei-CLI verwenden.

Die Statusdatei wird auf 8 KiB begrenzt gelesen, unbekannte Felder werden
verworfen. Sie enthält keine Zugangsdaten, Passwort-Hashes, API-Antworten,
Haltestellen-/Personendaten, Fehlertexte oder internen Pfade. Webabfragen sind
auf insgesamt 20 pro Sekunde begrenzt (danach HTTP 429 mit `Retry-After: 1`),
haben ein Schreibtimeout von zwei Sekunden und erzeugen keine Zugriffslogs.
Ein Schreibfehler der Statusdatei bricht den Anzeigedienst nicht ab und wird
nur einmal pro Fehlerphase ohne Pfadangaben protokolliert.

Ein [systemd-Monitoring-Beispiel](docs/health-monitoring.md) führt den lokalen
Check jede Minute aus; ein fehlgeschlagener Check ist im Journal sichtbar.
Es werden keine Diagnoseberichte automatisch übertragen.

## Ressourcen- und Stromverbrauch

Die Angaben zum Ressourcenbedarf beziehen sich auf das Raspberry-Pi-Referenzsetup.

### Erwarteter Ressourcenbedarf

| Ressource | Erwartungswert |
|---|---:|
| Arbeitsspeicher | ungefähr 40–70 MiB |
| CPU | im Mittel meist niedriger einstelliger Prozentbereich |
| Netzwerk | maximal 240 Geofox-Abfragen pro aktiver Stunde |
| Anwendungsinstallation | ungefähr 50–120 MiB |
| Displaybild | 230.400 Byte pro RGB-Bild |

Die Werte sind Richtwerte, keine Messung des konkreten Geräts. Für das Zielsetup
ist normalerweise keine aktive Kühlung erforderlich. In einem engen Gehäuse
sollte die Temperatur nach einigen Stunden geprüft werden.

### Erwarteter Stromverbrauch

#### Raspberry Pi Zero 2 W mit Display

| Messpunkt | Erwarteter Verbrauch |
|---|---:|
| Raspberry Pi Zero 2 W, aktiv | ungefähr 1,8 W |
| vergleichbares 2,2-Zoll-ILI9341-Modul | ungefähr 0,4 W |
| komplettes Setup am USB-Eingang | ungefähr 2,2–2,6 W |
| komplettes Setup an der Steckdose einschließlich Netzteilverlusten | ungefähr 2,5–3,0 W |
| sinnvoller Planungswert | **ungefähr 2,7 W im Durchschnitt** |

Bei 2,7 W im Dauerbetrieb sind das ungefähr:

- 0,065 kWh pro Tag
- 2,0 kWh pro Monat
- 24 kWh pro Jahr

Die Schätzung basiert auf dem dokumentierten typischen aktiven Strom des Zero 2 W
und einem vergleichbaren 2,2-Zoll-Modul. Display-Board, WLAN-Empfang, Netzteil
und CPU-Auslastung verändern den tatsächlichen Wert. Quellen:
[Raspberry Pi power supply documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply)
und
[LCDWiki MSP2202 manual](https://www.lcdwiki.com/res/MSP2202/2.2inch_SPI_Module_MSP2202_User_Manual_EN.pdf).

Ein USB-Leistungsmessgerät zwischen Netzteil und Raspberry Pi liefert den
verlässlichen Wert für das eigene Gerät. Ein Steckdosenmessgerät erfasst
zusätzlich die Verluste des Netzteils.

#### ESP32 mit integriertem 2,8-Zoll-Display (CYD)

Für das CYD-Board (ESP32-2432S028) mit aktivem WLAN und eingeschalteter
Hintergrundbeleuchtung sind **etwa 0,5–1,0 W am USB-Eingang** ein grober
Planungswert. Die Schätzung setzt bei 5 V eine durchschnittliche Stromaufnahme
von 100–200 mA voraus. Displayhelligkeit, Boardvariante und WLAN-Aktivität
beeinflussen den tatsächlichen Verbrauch.

Im Dauerbetrieb entspricht das etwa **0,36–0,72 kWh pro Monat** (30 Tage)
oder **4,4–8,8 kWh pro Jahr**. Netzteilverluste und der Verbrauch des Hosts,
auf dem der Python-Hintergrunddienst läuft, kommen hinzu.

### Spart der Nachtmodus Strom?

Nur wenig. Ein schwarzes TFT-Bild senkt den Displaystrom praktisch nicht, solange
`LED` wie in der dokumentierten Verdrahtung dauerhaft an 3,3 V liegt. Pausierte
API-Abfragen reduzieren lediglich CPU-, SPI- und WLAN-Aktivität.

Für eine relevante Einsparung muss die Hintergrundbeleuchtung elektrisch über
einen zum Modul passenden Transistor oder Treiber abgeschaltet werden. Diese
Hardwaresteuerung ist nicht Bestandteil des dokumentierten Pi-Aufbaus.
Die ESPHome-Referenzprofile enthalten dagegen eine Backlight-Steuerung;
ihre Verdrahtung steht in der [ESP32-Anleitung](docs/esp32-setup.md).

## Sicherheit und Datenschutz

- Der reine Pi-Anzeigedienst stellt keinen eingehenden Netzwerkdienst bereit.
  Die optionale Weboberfläche und ihre APIs verwenden für LAN-Zugriffe
  Anmeldung und HTTPS.
- Geofox-Abfragen verwenden ausschließlich HTTPS zu `gti.geofox.de`.
  Die zusätzlichen Verbindungen für Home Assistant und ESPHome sind in der
  [Home-Assistant-Anleitung](docs/home-assistant.md) und der
  [ESP32-Anleitung](docs/esp32-setup.md) beschrieben.
- Geofox-Zugangsdaten stehen weder im Repository noch in Prozessargumenten.
- Der Dienst läuft als nicht interaktiver Benutzer `hvv-anzeiger`.
- Programm, virtuelle Python-Umgebung und Konfiguration sind für den Dienst
  schreibgeschützt.
- Nur `/opt/hvv-anzeiger/var` ist für Laufzeitdaten beschreibbar.
- Geofox-Antworten sind auf 1 MiB begrenzt.
- Python-Abhängigkeiten sind mit Versionen und SHA-256-Prüfsummen festgelegt.
- GitHub Actions prüft Laufzeitabhängigkeiten auf bekannte Schwachstellen.
- GitHub Secret Scanning, Push Protection, Dependabot und CodeQL sind für das
  öffentliche Repository aktiviert.

Vermutete Sicherheitslücken nicht als öffentliches Issue melden. Der vertrauliche
Meldeweg und die unterstützten Versionen stehen in [SECURITY.md](SECURITY.md).

## Projektentwicklung

### Lokal prüfen

Entwicklungsabhängigkeiten installieren:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes --requirement requirements-dev.txt
python -m pip install --no-build-isolation --no-deps --editable .
```

Prüfungen ausführen:

```bash
ruff check .
coverage run -m unittest discover -s tests -v
coverage report
bash -n install.sh update.sh configure-credentials.sh configure-web.sh diagnose.sh
```

### Automatische Qualitätsprüfung

Bei Pull Requests und Pushes auf `main` prüft GitHub Actions:

- Python 3.13 und 3.15.2 für Tests und Qualitätsprüfungen
- Unit- und Integrationstests mit 100 Prozent Zeilen- und Branch-Coverage
  (gemäß `pyproject.toml`)
- Ruff, Prüfung der Laufzeitabhängigkeiten auf bekannte Schwachstellen,
  Paket-Build und Display-Vorschau
- Shell-Syntax, ShellCheck, Installer-Smoke-Test und Prüfung der systemd-Units
- Backend-Container einschließlich Compose-Konfiguration sowie Installation
  und Neuerstellung mit privaten Laufzeitdateien
- Browser-Smoke- und visuelle Regressionstests; vier ESPHome-Profile,
  Home-Assistant-Paketvorlagen und ESP32-Anzeigelogik auf dem Host
- CodeQL-Sicherheitsanalyse

Hardwarezugriff und ein authentifizierter Geofox-Vertragstest sind in GitHub
Actions nicht möglich.

### Beitragen

Beiträge sind willkommen und werden ausschließlich über einen neuen Branch und
einen Pull Request eingereicht. Einrichtung, Prüfungen, Review-Anforderungen und
Lizenzhinweise stehen in [CONTRIBUTING.md](CONTRIBUTING.md).

`main` ist geschützt: erforderliche Reviews, Code-Owner-Freigabe, erfolgreiche
CI-Prüfungen und CodeQL müssen vor dem Merge erfüllt sein.

Fehler und Funktionswünsche können als
[GitHub-Issue](https://github.com/Ben1991/hvv-anzeiger/issues) gemeldet werden.
Dabei keine Geofox-Zugangsdaten, vollständigen Umgebungsdateien oder andere
Geheimnisse veröffentlichen.

## Grenzen

- Ein Geofox-Zugang ist erforderlich; es gibt keinen öffentlichen
  zugangsdatenfreien Fallback.
- Der Pi-Anzeigedienst ruft ohne synchronisierte Systemzeit keine Abfahrten ab.
  Auch der ESP32 zeigt Abfahrten erst mit gültiger Gerätezeit.
- Wegen der Displaygröße sind maximal fünf Abfahrten sichtbar.
- Das dokumentierte Pi-Zielsetup ist ein ILI9341 mit 320 × 240 Pixeln im
  Querformat. Weitere ESP32-Referenzprofile sind separat dokumentiert.
- Beim dokumentierten Pi-Aufbau schaltet der Nachtmodus die
  Hintergrundbeleuchtung nicht elektrisch aus; ESPHome steuert sie über
  den konfigurierten Backlight-Ausgang.
- Die erwartete Abfahrtszeit bleibt eine Prognose.
- Verbindliche Strom-, RAM- und CPU-Werte erfordern eine Messung am konkreten
  Gerät.
- Display-Hardware und authentifizierte Geofox-Produktivantworten können in
  GitHub Actions nicht geprüft werden.

## Release Notes

### Release V3.1.0 – Haltestellen direkt am CYD einstellen

- **Neue Browser-Konfiguration:** Haltestellen suchen, Linien und Filter für
  Richtung oder Zielstation auswählen und die Einstellungen direkt im CYD
  speichern. Änderungen benötigen keinen erneuten Firmware-Upload.
- **Sicherer Webzugang:** Ohne eigenes Passwort verwendet das CYD zunächst das
  gemeinsame Standardpasswort `hvv-anzeiger` und zeigt nach der Anmeldung einen
  Hinweis zum Ändern. Die Anleitung erklärt Passwort, WLAN-Beschränkung und
  OTA-Update.
- **Anzeige und Einrichtung:** CYD-Linienkennzeichen gleichen nun der
  Raspberry-Pi-Anzeige. Die Hardware- und Home-Assistant-Anleitungen wurden
  ergänzt.

[Änderungen seit V3.0.1](https://github.com/Ben1991/hvv-anzeiger/compare/V3.0.1...V3.1.0) ·
[Vollständige Release Notes](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V3.1.0)

### Release V3.0.1 – Buslinienkennzeichen im CYD

- Die Buslinienkennzeichen auf dem CYD verwenden jetzt dieselbe rote Farbe und
  die spitze Form wie die Pi-Anzeige.

[Vollständige Release Notes](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V3.0.1)

### Release V3.0.0 – eigenständige ESP32-Unterstützung

- Das Standardprofil `hvv-cyd` ruft Geofox direkt ab und rendert Abfahrten
  auf dem CYD. Home Assistant kann Status und Abfahrten über ESPHome übernehmen.
- Fünf ESPHome-Profile decken CYD, externe SPI-Displays und die Datenwege
  über Geofox, Home Assistant oder das HTTPS-Backend ab.
- Die CYD-Anzeige übernimmt das Pi-Layout mit Linienlogos, fünf Abfahrtszeilen
  und Hinweisen zu Ausfällen und veralteten Daten.
- Das Setup führt durch die lokale Konfiguration, prüft Geofox-Eingaben vor dem
  Build und unterstützt Updates per USB oder WLAN.
- Die native HVV-Integration erkennt das Pi-/Container-Backend über mDNS.
  Der Python-Dienst benötigt jetzt Python 3.13 oder neuer.

[System auswählen und aktualisieren](#hier-anfangen) ·
[Vorhandenes CYD migrieren](docs/esp32-setup.md#vorhandenes-cyd-vom-pi-backend-umstellen) ·
[Vollständige Release Notes](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V3.0.0)

### Release V2.7.0 – robuster Kaltstart und sichere Wiederherstellung

V2.7.0 stärkt den Start nach Stromunterbrechungen und macht Installation,
Abfragen und Statusprüfungen zwischen den Diensten zuverlässiger. Die
Paketversion ist `0.7.0`.

- Dauerhafte, atomare Speicherung von Zugangsdaten, Webpasswort und
  Haltestellen-Cache; beschädigte Cachedateien verhindern keine Live-Abfragen.
- Bootspezifischer Gesundheitsstatus und Dienststart ohne harte Abhängigkeit
  von bereits verfügbarem Netzwerk beziehungsweise synchronisierter Uhr.
- Atomarer Versionswechsel und Rollback ohne fehlenden Anwendungspfad,
  vorbereitete virtuelle Umgebung und atomare Veröffentlichung von Units.
- Zertifikatserneuerung ohne Austausch des vorhandenen privaten Schlüssels.
- Gemeinsamer, persistenter Geofox-Anfragetakt für Display- und Webdienst;
  `Retry-After` wird auch nach einem Neustart berücksichtigt. Lange Wartefristen
  blockieren den überwachten Anzeigedienst nicht.
- Lokaler Container-Liveness-Endpunkt, der ausschließlich auf Loopback ein
  inhaltsfreies HTTP-204-Signal liefert; Diagnose-APIs bleiben geschützt.
- Prozessabbruchtests während Schreibvorgängen und Versionswechseln sowie
  Wiederanlauf mit zunächst fehlender Zeitsynchronisierung.
- Container-Smoke-Tests für Installation, Neuerstellung und private Laufzeitdateien.

**Update:** Bestehende Raspberry-Pi-Installationen lassen sich wie bisher mit
`./update.sh` aktualisieren. Einzelheiten zu Kaltstart und Stromausfällen stehen
unter [Zeitschaltuhr, Stromunterbrechung und Kaltstart](docs/power-loss-recovery.md).

[Änderungen seit V2.6.0](https://github.com/Ben1991/hvv-anzeiger/compare/V2.6.0...V2.7.0) ·
[Vollständige Release Notes zu V2.7.0](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V2.7.0)

### Release V2.6.0 – Offline-Abfahrten und klare Datenfrische

V2.6.0 bewahrt den letzten erfolgreichen Abfahrtsstand über Neustarts hinweg
und kennzeichnet veraltete Daten auf dem Display und in der Weboberfläche. Die
Paketversion ist `0.6.0`.

- **Offline-Cache:** Gefilterte Abfahrten und ihr ursprünglicher Abrufzeitpunkt
  werden in einem größenbegrenzten, HMAC-geschützten Snapshot gespeichert.
  Schlüsselanlage und Snapshot-Schreiben sind zwischen Display- und Webdienst
  gesperrt, damit parallele Starts keinen inkonsistenten Cache hinterlassen.
- **Datenfrische:** Beide Oberflächen zeigen Alter und letzten erfolgreichen
  Abruf. Nach Ablauf des konfigurierten Höchstalters verschwinden die
  Abfahrtszeilen; Fehlerstatus und nächster Versuch bleiben sichtbar. Cache-Lesen
  löst keine zusätzliche Geofox-Anfrage aus und `Retry-After` bleibt wirksam.
- **Sicherer Betrieb:** Beschädigte Dateien werden verworfen und ein defekter
  Cache-Schlüssel beim nächsten erfolgreichen Abruf erneuert. Der Container
  verwendet `/data/departures.json` auf dem persistenten Datenvolume.
- **Prüfung:** Linux-CI deckt Neustart, Rate-Limit, manipulierte Dateien,
  parallele Cache-Schreiber, Browser-Smoke, Container und systemd-Units ab.

**Update:** Bestehende Raspberry-Pi-Installationen lassen sich wie bisher mit
`./update.sh` aktualisieren. Cache-Konfiguration, Berechtigungen und
Bereinigung stehen im Abschnitt [Persistenter Abfahrtscache](#persistenter-abfahrtscache).

[Änderungen seit V2.5.0](https://github.com/Ben1991/hvv-anzeiger/compare/V2.5.0...V2.6.0) ·
[Vollständige Release Notes zu V2.6.0](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V2.6.0)

### Release V2.5.0 – Display-Wiederherstellung und Diagnose

V2.5.0 macht den Raspberry-Pi-Bildschirm robuster gegen kurzzeitige Kontaktprobleme und erweitert die Home-Assistant-Diagnose. Die Paketversion ist `0.5.0`.

- **Display-Wiederherstellung:** Der ILI9341-Controller wird vorsorglich alle 60 Sekunden über den RST-Pin und per SPI-Software-Reset neu initialisiert. Danach wird das vollständige Bild übertragen, auch wenn sich der Inhalt nicht geändert hat oder der Nachtmodus aktiv ist. Dafür werden keine zusätzlichen Geofox-Abfragen ausgelöst.
- **Fehlerhafte SPI-Verbindungen:** Erkannte SPI-Fehler geben die Verbindung frei, damit sie im nächsten Aktualisierungszyklus erneut geöffnet werden kann. Der Dienst greift nicht auf den unbenutzten Backlight-GPIO 18 zu.
- **Home-Assistant-Diagnose:** Fehler- und Problemsensoren führen getrennte Fehler- und Wiederherstellungszähler. Diagnosewerte lösen keine zusätzlichen Geofox-Abfragen aus.
- **Betrieb und Prüfung:** CI prüft die Display-Wiederherstellung mit dem luma-Treiber und simuliertem SPI/GPIO; ein Abnahmeablauf beschreibt die Prüfung am angeschlossenen Pi-Display. Langzeittests decken 1.000 fehlgeschlagene Verbindungsversuche und 1.000 periodische Resets ab.

**Update:** Bestehende Raspberry-Pi-Installationen lassen sich wie bisher mit `./update.sh` aktualisieren. Home Assistant und ESP32 haben getrennte [Einrichtungsanleitungen](docs/home-assistant.md) und [Flash-Anleitung](docs/esp32-setup.md).

[Änderungen seit V2.4.0](https://github.com/Ben1991/hvv-anzeiger/compare/V2.4.0...V2.5.0) ·
[Vollständige Release Notes zu V2.5.0](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V2.5.0)

### Release V2.4.0 – Home Assistant und ESP32

V2.4.0 greift das Feedback zur Anzeige außerhalb des Raspberry Pi auf: Der
HVV-Anzeiger lässt sich jetzt in Home Assistant einbinden und auf unterstützten
ESP32-Displays anzeigen. Die Paketversion ist `0.4.0`.

- **Home Assistant:** REST-Sensoren für Datenstatus und nächste Abfahrt,
  Vorlagen für veraltete Daten sowie eine optionale Dashboardkarte. Die neue
  README-Schrittfolge nennt die HA-Menüs und Ablageorte für
  `configuration.yaml`, `packages/hvv.yaml` und `secrets.yaml`.
- **ESP32 mit ESPHome:** Fertige Profile für ein ESP32-Board mit ILI9341, das
  2,8-Zoll-Cheap-Yellow-Display (CYD) und ESP32-S3 mit ILI9488; ein optionales
  Profil kann die Daten direkt per HTTPS abrufen. Helligkeit, Anzeige,
  Neustart und Gerätestatus lassen sich in Home Assistant bedienen.
- **Gemeinsamer Hintergrunddienst:** Der bestehende Python-Dienst übernimmt
  weiter Geofox-Zugang, Haltestellen-/Linienfilter, Cache, Wiederholungen und
  Umgang mit veralteten Daten. Geofox-Zugangsdaten müssen nicht auf den ESP32.
  Zusätzlich kann der Dienst ohne Pi-Display als Container laufen.
- **Wartbarkeit und Prüfung:** Python-Zeilen- und Branch-Coverage sind jetzt
  vollständig abgedeckt. CI prüft außerdem die vier ESPHome-Profile, das HA-
  Paket, den Container, Installer und Browseroberfläche.
- Abhängigkeiten und Dokumentation wurden aktualisiert.

**Update:** Eine bestehende Raspberry-Pi-Installation lässt sich wie bisher
mit `./update.sh` aktualisieren. Für Home Assistant und ESP32 gelten die neuen
[HA-Anleitung](docs/home-assistant.md) und der [ESP32-Anleitung](docs/esp32-setup.md); der
[HA-Schnellstart für den Pi](#home-assistant-mit-raspberry-pi) steht direkt in diesem
README.

[Änderungen seit V2.3.0](https://github.com/Ben1991/hvv-anzeiger/compare/V2.3.0...V2.4.0) ·
[Vollständige Release Notes zu V2.4.0](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V2.4.0)

<details>
<summary>Release-Historie von V2.3.0 bis V1 anzeigen</summary>

### Release V2.3.0 – Diagnose, Sicherungen, Kioskmodus und Sicherheit

V2.3.0 ergänzt die Weboberfläche um Diagnose und sichere
Konfigurationssicherungen, verbessert den Kioskmodus und behebt vier
Security-Findings. Die Paketversion ist `0.3.0`.

- neuer Bereich **Gesundheit und Diagnose** mit Dienstzustand, Version,
  Laufzeit, Netzwerkstatus, Datenalter und Retry-/Rate-Limit-Informationen;
  geschützter JSON-Endpunkt für Monitoring und Support
- Konfigurationsexport und -import mit Vorschau und Bestätigung, privaten
  Sicherungen vor Änderungen und geheimnisfreien öffentlichen Exporten
- versionierte Backup-Leser und Kompatibilitätstests erhalten die Bedeutung
  älterer Sicherungen auch bei neuen Versionen; vorhandene `config.json`-
  und `.bak`-Sicherungen bleiben importierbar
- barrierearmer `/display`-Modus mit Tastatur- und Screenreader-Unterstützung,
  sichtbarem Fokus, reduzierter Bewegung, Vollbild und Pause
- kontrollierte Aktualisierung bei Fehlern; Datenalter, Ausfälle und
  Verspätungen bleiben sichtbar, zu alte Daten werden nicht als aktuell gezeigt
- null Minuten werden unabhängig von `min`, `m` oder fehlender Einheit wieder
  als **sofort** angezeigt – auf Hardware und im Web
- individuelle Erstanmeldung vor dem LAN-Start; das frühere gemeinsame
  Erstpasswort wird bei Updates ersetzt und bei Passwortänderungen abgelehnt
- sichere Datenübernahme im Installer und private Vorschauausgabe außerhalb
  des dienstschreibbaren Datenbereichs
- TLS-Verbindungsaufbau mit Zeitgrenze und begrenzter Parallelität
- aktualisierte Abhängigkeiten, GitHub Actions und Dokumentation; 254
  Python-Tests, acht Browser-/Accessibility-Tests und Installer-/Rollback-Tests

**Update-Hinweis:** Individuelle Webpasswörter und reguläre Konfigurationen
bleiben erhalten. Bei Erstinstallation oder noch unverändertem früherem
Erstpasswort ist eine verdeckte Passworteingabe mit Bestätigung erforderlich.
Unerwartete Dateiverweise, Hardlinks oder Spezialdateien im Datenbereich führen
zum sicheren Abbruch und müssen vor einem erneuten Update geprüft werden.

[Vollständige Release Notes zu V2.3.0](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V2.3.0)

### Release V2.2.2 – einfachere Stations- und Linienauswahl

V2.2.2 macht die Einrichtung von Haltestellen in der Weboberfläche klarer und
schneller:

- eine sichtbare Schrittfolge führt von der Geofox-Haltestellensuche über das
  Laden der Linien bis zum Speichern
- Stadt, Geofox-ID und ein freies Anzeige-Kürzel werden nach der Auswahl eines
  Geofox-Treffers automatisch übernommen
- Linien werden nach Verkehrsmittel gruppiert und können über ein Suchfeld
  gefiltert werden; die Auswahl zeigt jederzeit „x von y ausgewählt“
- die Statusanzeige zeigt den nächsten sinnvollen Schritt und blendet leere
  Suchfelder aus
- Browser-Smoke-Tests prüfen zusätzlich das Laden, Gruppieren und Filtern der
  Linienauswahl

### Release V2.2.1 – überarbeitete V2.2-Release

V2.2.1 veröffentlicht die überarbeitete V2.2-Implementierung mit einem
zusätzlichen End-to-End- und Responsive-Testlauf:

- Geofox-gestützte Haltestellen- und Linienauswahl für Bus, U-Bahn, S-Bahn,
  AKN, Regionalverkehr und Fähre
- Richtungs- und Zielstationsfilter bleiben beim erneuten Laden der Linien
  erhalten
- Geofox-Anfragen werden global serialisiert; HTTP-400-Fehlercodes aus
  Response-Bodies werden verständlich ausgewertet
- Speichermeldungen erscheinen zusätzlich direkt am betroffenen Feld bzw. an
  der Liniengruppe
- responsiver, geschützter `/display`-Modus und mobile Stations-/
  Linienkonfiguration ohne horizontalen Overflow
- Browser-Smoke- und visuelle Regressionstests prüfen Dashboard, Displaymodus,
  Settings, Filterpersistenz und das 390-Pixel-Mobile-Layout
- `web.py` ist in der Coverage-Messung enthalten; die CI läuft mit Python 3.13 und 3.15.2
- README-Screenshots wurden aus der geprüften Weboberfläche neu erzeugt,
  einschließlich eines Displaybeispiels Jungfernstieg Richtung Hauptbahnhof
- alle GitHub-CI-Gates einschließlich Shell-Installer und CodeQL sind grün

<details>
<summary>Ältere Release Notes anzeigen</summary>

### Version 0.2.2 / V2.2

- Stationsverwaltung über die Weboberfläche für alle von Geofox gemeldeten
  Verkehrsmittel, einschließlich Bus, U-Bahn, S-Bahn, AKN, Regionalverkehr
  und Fähre
- sichere Linienauswahl mit konfigurierbarem Richtungs- oder
  Zielstationsfilter; bestehende manuelle Bus-Konfigurationen bleiben
  kompatibel
- einheitliche, verkehrsmittelabhängige Linienfarben und -formen in Display,
  Web-Dashboard und geschütztem Displaymodus
- konfigurierbare Darstellung mit Countdown oder absoluter Abfahrtszeit,
  wählbarer Countdown-Einheit und optional ausgeblendeten Haltestellenkürzeln
- geschützter, responsiver `/display`-Modus für Kiosk- und Zweitbildschirme
- zusätzliche Sicherheitskorrekturen für Geofox-Anfrageserialisierung und
  nicht-lokale Webzugriffe
- Code of Conduct sowie strukturierte Bug- und Feature-Issue-Templates für
  Beiträge zum Projekt

### Version 0.2.1 / V2.1

- lokal gebundene Weboberfläche unter `http://127.0.0.1:8080`; Zugriff von
  anderen Rechnern per SSH-Tunnel oder mit eigener TLS-Konfiguration
- automatischer Start der Weboberfläche bei Installation und nach jedem Reboot
- Standard-Anmeldung `hvv-anzeiger` / `hvv-anzeiger`; beim ersten Login ist ein
  eigenes Passwort erforderlich
- Webpasswort in der Einstellungsseite änderbar; gespeichert wird nur ein
  gesalzener Hash
- README mit Hinweisen zum Deaktivieren und späteren Reaktivieren des
  Webdienst-Autostarts

### Version 0.2.0 / V2

- lokale Weboberfläche mit Abfahrtsanzeige im Display-Stil
- Bearbeitung und Speicherung aller konfigurierbaren Werte einschließlich
  Geofox-Zugangsdaten
- Haltestellen-Autovervollständigung über die Geofox-API mit verständlichem
  Hinweis zu Vollständigkeit und Korrektheit der Vorschläge
- „Auf Standard zurücksetzen“-Schaltflächen für einzelne Konfigurationswerte
- direkte Übernahme gespeicherter Einstellungen ohne Neustart, wenn möglich
- automatische Wiederherstellung der Anzeige nach einem kurzzeitigen
  Display-/SPI-Verbindungsfehler
- Hardware-Übersicht für CPU, RAM und SD-Speicher sowie System-Neustartaktion
- Schutz der Weboberfläche durch CSRF-Prüfung und Token-Authentifizierung bei
  Zugriff außerhalb des lokalen Rechners
- einfaches `update.sh` für sichere Updates aus einem sauberen `main`-Checkout

Die vollständige Installations-, Konfigurations- und Update-Anleitung steht in
den folgenden Abschnitten dieses README.

### Version 0.1.0 / V1

V1 war die erste veröffentlichte Version des HVV-Anzeigers. Sie wurde am
10. August 2026 unter dem unveränderlichen Git-Tag `V1` veröffentlicht.

- [V1 auf GitHub ansehen](https://github.com/Ben1991/hvv-anzeiger/releases/tag/V1)
- [Quellcode von V1 anzeigen](https://github.com/Ben1991/hvv-anzeiger/tree/V1)

</details>

</details>

## Haftungsausschluss

Dieses unabhängige Open-Source-Projekt wird ohne Zusicherung einer bestimmten
Eigenschaft oder dauerhaften Verfügbarkeit bereitgestellt. Fahrplandaten,
Echtzeitprognosen und Störungshinweise stammen von externen Anbietern und können
unvollständig, verspätet oder fehlerhaft sein. Die Anzeige ist deshalb nicht als
alleinige Grundlage für zeitkritische Reiseentscheidungen gedacht; im Zweifel
die offiziellen hvv-Auskünfte prüfen.

Installation, elektrische Verdrahtung und Betrieb erfolgen in eigener
Verantwortung. Vor Arbeiten an Raspberry Pi und Display die Stromversorgung
trennen und die Vorgaben der jeweiligen Hardwarehersteller beachten. Betreiber
sind selbst dafür verantwortlich, die für ihren Geofox-Zugang geltenden
Nutzungs-, Kennzeichnungs- und Datenschutzbedingungen einzuhalten.

Soweit gesetzlich zulässig, haften die Projektverantwortlichen nicht für Schäden
oder Folgeschäden aus Nutzung, Nichtverfügbarkeit oder Fehlfunktion der Software
und der angezeigten Daten. Zwingende gesetzliche Haftung, insbesondere für
Vorsatz, grobe Fahrlässigkeit sowie Schäden an Leben, Körper oder Gesundheit,
bleibt unberührt. Dieser Hinweis ist keine Rechtsberatung.

## Lizenz und Unterstützung

### Lizenz

Copyright © 2026 Benjamin Maier.

Dieses Projekt ist freie Open-Source-Software unter der
[GNU General Public License Version 3](LICENSE), ausschließlich Version 3
(`GPL-3.0-only`).

Die GPL erlaubt Nutzung, Kopieren, Veränderung, Weitergabe und kommerzielle
Nutzung. Bei einer Weitergabe müssen insbesondere korrespondierender Quellcode,
Änderungs-, Copyright- und Lizenzhinweise bereitgestellt beziehungsweise
erhalten werden. Weitergegebene abgeleitete Werke müssen ebenfalls unter
GPL-3.0 lizenziert werden.

Eine zusätzliche Zustimmung ist für Nutzungen innerhalb der GPL nicht
erforderlich. Abweichende Lizenzbedingungen benötigen eine separate schriftliche
Vereinbarung mit den jeweiligen Rechteinhabern. Die GPL enthält einen
Gewährleistungs- und Haftungsausschluss; ergänzend gilt der oben dokumentierte
Haftungsausschluss.

### Projekt unterstützen

Der HVV-Anzeiger bleibt frei verfügbar. Freiwillige Unterstützung für
Entwicklung, Tests und Dokumentation ist möglich über:

[HVV-Anzeiger auf Ko-fi unterstützen](https://ko-fi.com/bema1991)

Eine Unterstützung hat keinen Einfluss auf Geofox-Zugang, Funktionen oder
Updates. Die erteilten Geofox-Zugangs- und Nutzungsbedingungen haben Vorrang.
Ob eine öffentliche Finanzierung oder Spendeneinbindung damit vereinbar ist,
muss der Betreiber im Zweifel vorab mit dem Schnittstellenanbieter klären.
