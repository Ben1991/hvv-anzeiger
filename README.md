# HVV-Anzeiger

Die nächsten Bus- und Bahnabfahrten auf einem kleinen Bildschirm – auf dem
Raspberry Pi mit separatem Display oder als kompaktes ESP32-Gerät mit
integriertem Display (CYD). Die Anzeige läuft bei dir zu Hause und lässt sich
an deine Haltestellen anpassen.

[![Lizenz: GPLv3 + Commons Clause](https://img.shields.io/badge/Lizenz-GPLv3%20%2B%20Commons%20Clause-blue.svg)](LICENSE)
[![CI](https://github.com/Ben1991/hvv-anzeiger/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ben1991/hvv-anzeiger/actions/workflows/ci.yml)

## Welche Variante passt zu mir?

| Variante | Passt zu dir, wenn … | Einstieg |
|---|---|---|
| **Raspberry Pi + Display** | du einen Pi hast oder ein eigenes Gehäuse und Display verwenden möchtest. Das empfohlene Referenzsetup nutzt einen Raspberry Pi Zero 2 W und ein separates 2,2-Zoll-Display. | [Pi einrichten](docs/complete-guide.md#raspberry-pi-mit-ili-display-einrichten) |
| **ESP32 + CYD** | du eine kompakte Komplettlösung mit eingebautem 2,8-Zoll-Display möchtest. Das Gerät holt Abfahrten selbst ab; ein Pi ist nicht nötig. | [CYD einrichten](docs/esp32-setup.md#schnellstart-für-windows-cyd-einrichten-und-flashen) |

Home Assistant ist optional: Wenn du Abfahrten und Gerätestatus zusätzlich in
Home Assistant sehen möchtest, kannst du einen bereits eingerichteten Pi oder
ein CYD [mit Home Assistant verbinden](docs/home-assistant.md).

## Was zeigt die Anzeige?

Sie zeigt bis zu fünf kommende Abfahrten mit Linie, Ziel und Uhrzeit. Je nach
Gerät kannst du statt der Uhrzeit einen Countdown anzeigen und auswählen,
welche Haltestellen und Verbindungen erscheinen. Verspätungen und Ausfälle
werden berücksichtigt. Neue Daten werden laufend abgerufen; die Zeitangabe
bleibt eine Prognose und kann sich ändern.

### Beispielgeräte

Der Raspberry Pi verwendet ein eigenes Display. Beim CYD sitzen Display und
ESP32 auf einer Platine.

<img src="docs/practice-example.png" width="420" alt="HVV-Abfahrtsanzeige auf einem Raspberry Pi mit separatem Display">

<img src="docs/esp32-practice-example.jpg" width="420" alt="HVV-Abfahrtsanzeige auf einem ESP32-CYD im Gehäuse">

## Was brauche ich?

Beide Varianten brauchen WLAN und einen eigenen Geofox-Zugang. Den Antrag
prüft die HOCHBAHN; es gibt keinen Anspruch auf Freigabe. Laut
Nutzungsbedingungen muss die Fahrplanauskunft für Endnutzer kostenfrei sein.
Lies vor dem Antrag die
[aktuellen Informationen und Bedingungen des hvv](https://www.hvv.de/de/fahrplaene/abruf-fahrplaninfos/datenabruf).

- **Raspberry Pi:** einen unterstützten Raspberry Pi, ein passendes Display,
  microSD-Karte und Netzteil. Die [Teileliste und der Anschluss](docs/complete-guide.md#voraussetzungen-für-raspberry-pi--ili9341)
  zeigen die Anforderungen des Referenzaufbaus.
- **ESP32/CYD:** ein kompatibles CYD-Board und für die erste Einrichtung ein
  USB-Datenkabel. Die [CYD-Anleitung](docs/esp32-setup.md) führt durch den
  Windows-Schnellstart und nennt Alternativen für Linux und macOS.

## Einrichten

1. Beantrage zuerst den [Geofox-Zugang beim hvv](https://www.hvv.de/de/fahrplaene/abruf-fahrplaninfos/datenabruf).
2. Wähle oben deine Gerätevariante und folge der jeweiligen Anleitung.
3. Prüfe die mitgelieferten Beispielabfahrten. Danach stellst du deine eigenen
   Haltestellen und Ziele ein.

Die ausführliche [Raspberry-Pi-Anleitung](docs/complete-guide.md) enthält die
Installation, die erste Anmeldung und die Einrichtung des Displays. Für das
CYD gibt es einen [Schritt-für-Schritt-Schnellstart](docs/esp32-setup.md).

## Haltestellen ändern und Updates installieren

- **Raspberry Pi:** Haltestellen und Anzeige änderst du in der lokalen
  Weboberfläche. Die vollständige Anleitung steht unter
  [Pi konfigurieren](docs/complete-guide.md#konfigurieren).
- **ESP32/CYD:** Haltestellen, Linien und Zielstationen änderst du nach der
  einmaligen Aktivierung direkt im Browser. Dafür ist kein erneuter Upload
  nötig. Siehe [CYD-Haltestellen einstellen](docs/esp32-stations.md).
- **CYD-Firmware aktualisieren:** Das geht von einem Windows-PC im selben WLAN
  drahtlos per WLAN (OTA). Die [Update-Anleitung](docs/esp32-setup.md#firmware-aktualisieren)
  enthält die Befehle und erklärt auch den USB-Weg.
- **Pi-Software aktualisieren:** Die Schritte stehen unter
  [Pi aktualisieren](docs/complete-guide.md#anwendung-aktualisieren).

## Passwort und Datenschutz

Die Geofox-Zugangsdaten bleiben in deiner lokalen Installation. Pi und CYD
fragen Geofox direkt ab; ein Cloudkonto ist für die Anzeige nicht erforderlich.
Home Assistant ist ebenfalls optional.

Beim CYD-Webzugang gilt ohne eigenes Passwort zunächst das Standardpasswort
`hvv-anzeiger` (Benutzername `cyd`). Ändere es möglichst vor dem ersten Login.
Die lokale CYD-Seite nutzt HTTP; verwende sie nur in deinem privaten WLAN ohne
Portfreigabe oder öffentlichen Tunnel. Die [CYD-Anleitung](docs/esp32-stations.md#im-browser-konfigurieren)
erklärt, wie du ein eigenes Passwort setzt. Auf dem Pi wird die Weboberfläche
über HTTPS geschützt; Einzelheiten stehen in der
[Pi-Sicherheitsanleitung](docs/complete-guide.md#sicherheit-und-datenschutz).

## Wenn etwas nicht klappt

Prüfe zuerst WLAN, Geofox-Zugang und die Schreibweise der Haltestelle. Wenn
keine Abfahrt erscheint, kontrolliere auch die ausgewählte Linie und das Ziel.
Weitere Schritte stehen in der [Fehlerhilfe für Pi](docs/complete-guide.md#fehlerverhalten-und-diagnose)
und in der [CYD-Funktionsprüfung](docs/esp32-setup.md#4-funktion-am-gerät-prüfen).
Du kannst außerdem ein
[GitHub-Issue](https://github.com/Ben1991/hvv-anzeiger/issues) eröffnen.

## Weitere Informationen

- [Ausführliche Einrichtungs- und Betriebsanleitung](docs/complete-guide.md)
- [ESP32/CYD einrichten und flashen](docs/esp32-setup.md)
- [CYD-Haltestellen und Routen einstellen](docs/esp32-stations.md)
- [Home Assistant verbinden](docs/home-assistant.md)
- [Barrierefreiheit](accessibility.md)
- [Sicherheitshinweise](SECURITY.md)
- [Aktuelle Versionen und Änderungen](https://github.com/Ben1991/hvv-anzeiger/releases)
- [Mitwirken am Projekt](CONTRIBUTING.md)
- [Projekt unterstützen](https://ko-fi.com/U3D523YISZ)

## Lizenz & Nutzungsbedingungen

Dieses Projekt steht unter der [**GNU GPLv3**](LICENSE) in Kombination mit der
**Commons Clause (v1.0)** (*Source Available*).

* **Privat & DIY (erlaubt):** Du darfst den Code kostenlos herunterladen, für
  dich anpassen und auf einem kompatiblen Gerät (z. B. Raspberry Pi oder
  ESP32) betreiben. Du darfst das Projekt privat nachbauen und mit anderen
  teilen.
* **Kommerzielle Nutzung durch Dritte (verboten):** Ohne ausdrückliche
  schriftliche Genehmigung des Autors ist es untersagt, diese Software oder
  abgeleitete Versionen zu verkaufen, als kostenpflichtigen Dienst anzubieten
  oder fertig bespielte Hardware-Geräte mit dieser Software kommerziell zu
  vertreiben.
* **Beiträge und kommerzielle Rechte:** Beitragende behalten das
  Urheberrecht an ihren Beiträgen. Für neue urheberrechtlich geschützte
  Beiträge ist vor dem Merge die Zustimmung zur [Contributor License Agreement
  (CLA)](CLA.md) erforderlich. Der Annahmekommentar erfasst ausdrücklich auch
  eigene geschützte Beiträge, die bereits im selben PR eingereicht wurden, und
  spätere Updates dieses PRs. Die CLA räumt `Ben1991` eine nicht ausschließliche
  Lizenz ein, die auch kommerzielle Nutzung und Unterlizenzierung erlaubt.
  Frühere Beiträge außerhalb dieses PRs werden nicht rückwirkend erfasst; sie
  benötigen eine gesonderte ausdrückliche Vereinbarung. `Ben1991` muss für
  eigene Beiträge keine Rechte an sich selbst übertragen; der CI-Check verlangt
  die Zustimmung nur von anderen Mitwirkenden.

Bei Interesse an einer kommerziellen Lizenz kontaktiere mich bitte direkt über
GitHub.

Ich freue mich, wenn du den HVV-Anzeiger privat nutzt, an deine Bedürfnisse
anpasst und mit anderen teilst. Ich habe die Lizenz angepasst, damit diese
private Nutzung kostenlos bleibt und zugleich klar geregelt ist, dass Dritte
die Arbeit nicht ohne meine Zustimmung kommerziell verwerten. So kann ich
kommerzielle Anfragen selbst entscheiden und bei passenden Vereinbarungen auch
Zeit und Mittel für Pflege und Weiterentwicklung sichern. An Code mitzuarbeiten,
Fehler oder Featurewünsche als Issue zu melden und auch nur einen kleinen Teil
beizusteuern bleibt ausdrücklich willkommen.

## Hinweis & Haftungsausschluss (Disclaimer)

* **Kein offizielles hvv-Produkt:** Dieses private Community-Projekt steht in
  keiner offiziellen Verbindung zum hvv, zur HOCHBAHN oder zu Geofox. Genannte
  Marken- und Produktnamen gehören den jeweiligen Rechteinhabern und dienen
  ausschließlich der Beschreibung der Kompatibilität.
* **Eigene Geofox-Zugangsdaten erforderlich:** Für den Betrieb brauchst du
  eigene Zugangsdaten zur Geofox-GTI-Schnittstelle. Du kannst den Zugang bei
  der HOCHBAHN beantragen; die Schnittstelle wird kostenfrei bereitgestellt,
  ein Anspruch auf Zugang besteht jedoch nicht. Die Daten dürfen nur für eine
  Fahrplanauskunft genutzt werden, die Endnutzern kostenlos zur Verfügung
  steht. Im Projekt und in Hardware-Bausätzen oder Geräten sind keine
  Zugangsdaten enthalten. Siehe die
  [aktuellen hvv-Informationen und Nutzungsbedingungen](https://www.hvv.de/de/fahrplaene/abruf-fahrplaninfos/datenabruf).
* **Haftung:** Du nutzt die Software und baust Hardware auf eigene
  Verantwortung. Es wird keine Gewähr für dauerhafte Verfügbarkeit,
  Aktualität oder Richtigkeit der abgerufenen Fahrplandaten übernommen.
  Zwingende gesetzliche Haftung bleibt unberührt.
