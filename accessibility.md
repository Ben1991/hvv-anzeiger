# Barrierefreiheit

Der HVV-Anzeiger soll möglichst vielen Menschen ermöglichen, Abfahrten zu lesen,
das Projekt einzurichten und daran mitzuwirken. Diese Erklärung beschreibt
unseren aktuellen Anspruch, bekannte Grenzen und den Weg, Barrieren zu melden.

Barrierefreiheit ist laufende Arbeit. Ein Ziel oder ein automatisierter Test ist
kein Nachweis, dass jede Ansicht für alle Menschen und Hilfsmittel zugänglich
ist.

## Ziele und aktueller Stand

Für die browserbasierten Oberflächen orientieren wir uns an
[WCAG 2.2, Level AA](https://www.w3.org/TR/WCAG22/). Das ist ein Arbeitsziel
und keine bestätigte Konformitätserklärung.

Wir achten bei Änderungen insbesondere auf:

- Tastaturbedienbarkeit interaktiver Elemente mit sichtbarem Fokus.
- Sinnvolle Überschriften, Bedienelemente, Beschriftungen und Lesereihenfolge.
- Statusmeldungen, die nicht allein durch Farbe vermittelt werden.
- Lesbarkeit bei schmalen Ansichten und vergrößertem Text.
- Zurückhaltende Aktualisierungen und die Einstellung für reduzierte Bewegung.

Die browserbasierte Abfahrtsseite `/display` hat automatisierte Prüfungen für
Tastaturbedienung, Fokus, Textvergrößerung, reduzierte Bewegung und häufige
WCAG-A/AA-Verstöße. Die Prüfungen ersetzen weder einen vollständigen
Konformitätstest noch die Bedienung mit echten Screenreadern. Weitere
Informationen zu Verhalten und Prüfumfang stehen in der
[Dokumentation zum Display- und Kioskmodus](docs/kiosk-accessibility.md).

## Oberflächen und Grenzen

Das Projekt umfasst unterschiedliche Installationen: einen Raspberry Pi mit
separatem Display, ein ESP32-Gerät mit CYD-Display sowie Browseroberflächen zur
Anzeige oder Konfiguration. Die kleinen Hardwaredisplays sind grafische
Anzeigen; ihre Lesbarkeit hängt unter anderem von Display, Auflösung,
Ausrichtung, Kontrast und Betrachtungsabstand ab. Sie bieten keine
Screenreader-Ausgabe und keine allgemeine Tastaturbedienung. Die Browserprüfung
der Seite `/display` belegt daher nicht die Zugänglichkeit der Displays an der
Hardware oder aller Konfigurationsseiten.

Ein manueller NVDA- oder Orca-Test sowie ein grafischer Kiosk-Test am Raspberry
Pi sind laut [Prüfdokumentation](docs/kiosk-accessibility.md) noch separat am
Zielgerät durchzuführen. Eine vollständige Liste geprüfter Kombinationen aus
Browser, Betriebssystem und Hilfsmitteln liegt derzeit nicht vor.

## Barrieren melden

Melde eine Barriere als
[GitHub-Issue](https://github.com/Ben1991/hvv-anzeiger/issues/new). Beschreibe,
wenn möglich:

- Was du tun wolltest und was stattdessen passiert ist.
- Schritte, mit denen sich die Barriere nachvollziehen lässt.
- Betroffene Seite oder Gerätevariante sowie Betriebssystem und Browser.
- Verwendete Eingabehilfe, etwa Screenreader, und deren Version.
- Erwartetes und tatsächliches Verhalten.

Screenshots oder Aufzeichnungen sind optional. Bitte teile keine Passwörter,
Geofox-Zugangsdaten oder andere vertrauliche beziehungsweise personenbezogene
Daten. Eine Diagnose musst du nicht nennen. Wir prüfen Meldungen respektvoll,
priorisieren Hindernisse bei wichtigen Aufgaben und nennen, wenn möglich,
Zwischenlösungen. Eine feste Reaktions- oder Behebungsfrist können wir nicht
zusagen.

## Hinweise für Mitwirkende

Bei Änderungen an Browseroberflächen prüfe bitte, soweit die Änderung es
betrifft:

- vollständige Tastaturbedienung, sinnvolle Reihenfolge und sichtbaren Fokus;
- verständliche Namen und Beschriftungen für interaktive Elemente;
- Status und Fehlerhinweise, die auch ohne Farbe verständlich sind;
- schmale Ansichten, vergrößerten Text und reduzierte Bewegung;
- Screenreader-Ausgabe bei neuen oder wesentlich geänderten Steuerelementen.
- Betroffene Menschen möglichst früh in Entwürfe und Nutzertests einbeziehen.

Führe die vorhandenen Browserprüfungen aus, wenn du deren Oberfläche änderst,
und beschreibe im Pull Request, was du tatsächlich geprüft hast. Automatisierte
Prüfungen ersetzen keine manuelle Prüfung mit Hilfsmitteln.

Für Dokumentation gelten dieselben Grundsätze: klare Überschriften,
beschreibende Linktexte, echte Listen und Alternativtexte für aussagekräftige
Bilder. Bei einem Diagramm sollte die wesentliche Information zusätzlich als
Text verfügbar sein.

## Weiterführende Leitfäden

- [Accessibility Toolkit][toolkit]
- [Accessibility Best Practices for Your Project][guide]

[toolkit]: https://github.com/open-source-accessibility/accessibility-toolkit/blob/main/ACCESSIBILITY.md
[guide]: https://opensource.guide/accessibility-best-practices-for-your-project/#start-with-an-accessibility-statement
