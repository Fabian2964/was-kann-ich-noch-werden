# Neuorientierungs-Check: Was kann ich noch werden?

Prototyp. Wer seinen heutigen Beruf eingibt, sieht drei Richtungen für einen Wechsel: was am nächsten liegt, wo mehr verdient wird und was in der Region am stärksten gefragt ist. Dazu kommen vorhandene und neue Kompetenzen, Gehalt, Stellen, Engpässe, KI-Betroffenheit und die Berufe, in die Arbeitslose tatsächlich gewechselt sind.

Der Check gibt Orientierung und ersetzt keine Berufsberatung. Eingaben bleiben im Browser: kein Server, keine Cookies, keine Statistik.

## Aufbau

| Pfad | Inhalt |
| --- | --- |
| `docs/` | die Seite, ohne Bauschritt und ohne fremde Bibliotheken |
| `docs/rechnen.js` | Auswahl der drei Richtungen, Einordnung, Altersprüfung |
| `docs/daten/` | aufbereitete Daten, automatisch erzeugt |
| `docs/werte.json` | Quellen, Höchstalter, von Hand gepflegte Werte |
| `quellen/` | ESCO- und ILO-Abruf |
| `skripte/` | `laden.py`, `bauen.py`, `pruefen.py` |
| `recherche/wettbewerb.md` | bestehende Angebote und Zusatznutzen |

```sh
pip install -r requirements.txt && npm ci
python skripte/laden.py    # neueste Dateien nach .cache/
python skripte/bauen.py    # docs/daten/
python skripte/pruefen.py  # Alter, Vollständigkeit, Vergleich mit der letzten Fassung
python -m pytest && npm test && npm run e2e
python -m http.server -d docs
```

## Aktuell halten

Einen Zeitplan gibt es nicht, neue Zahlen kommen nur per Handstart: in GitHub unter Actions den Lauf „Daten aktualisieren und veröffentlichen“ öffnen, „Run workflow“ wählen und den Zweig `main` einstellen. Der Lauf sucht auf den Seiten der Bundesagentur für Arbeit (BA) und von Destatis die neuesten Dateien, baut die Daten, prüft sie, checkt sie ein und veröffentlicht. Bricht ein Schritt ab, bleibt die letzte geprüfte Fassung online. Sind Hauptdaten älter als erlaubt, warnt die Seite selbst. Am schnellsten veralten die Arbeitsmarktzahlen: nach drei Monaten.

Abgebrochen wird, wenn sich der Aufbau einer Quelle ändert, eine Anzahl um mehr als 10 Prozent sinkt, ein Stand älter wird als zuvor oder Hauptdaten ihr Höchstalter überschreiten. Was von Hand zu prüfen ist, steht in [`docs/werte-aktualisieren.md`](docs/werte-aktualisieren.md).

## Quellen

| Quelle | Inhalt | Art und Umfang | Rhythmus | Lizenz |
| --- | --- | --- | --- | --- |
| Destatis, Verdiensterhebung 62361-03 | Median je Beruf, bundesweit | Excel, 1.300 Berufe | jährlich | dl-de/by-2-0 |
| BA, Arbeitsmarkt nach Berufen | Stellen und Arbeitslose je Beruf und Land | Excel, 5 MB | monatlich | Quellenangabe |
| BA, Fachkräfteengpassanalyse | Engpässe in Bund und Ländern | ZIP mit Excel | jährlich | Quellenangabe |
| BA, Entgelt, Tabelle 8.4 | Median je Berufsfeld, Land und Kreis | Excel, 4 MB | jährlich | Quellenangabe |
| BA, berufliche Mobilität | Berufswechsel Arbeitsloser | Excel, 4,5 MB | jährlich | Quellenangabe |
| BA, Klassifikation der Berufe | Namen, 18.900 Titel, Umsteigeschlüssel zu ISCO-08 | 3 Excel-Dateien | bei Änderung | Quellenangabe |
| EU-Kommission, ESCO | Kompetenzen von 2.938 Berufen | Schnittstelle | beim Lauf, wenn älter als 90 Tage | Beschluss 2011/833/EU |
| ILO, Working Paper 140 | KI-Betroffenheit von 427 ISCO-Berufen | HTML-Tabelle | unregelmäßig | CC BY 4.0 |

Die BA begrenzt schnelle Zugriffe (HTTP 429). `laden.py` lädt deshalb nacheinander und mit Pausen.

## Rechenweg

1. Der amtliche Umsteigeschlüssel ordnet jeden Beruf der KldB 2010 einer ISCO-Gruppe zu. Darin zählen die ESCO-Berufe, deren Name im Berufsverzeichnis der BA bei diesem Beruf steht. 15 große Berufe mit abweichendem Namen sind von Hand zugeordnet (`VON_HAND` in `bauen.py`).
2. Aus den ESCO-Kompetenzen entsteht ein gewichtetes Profil. Seltene Kompetenzen zählen mehr, „weitere“ zählen 0,4-fach. Die Ähnlichkeit ist der Kosinus zweier Profile.
3. Ziele brauchen ein veröffentlichtes Gehalt, mindestens 100 gemeldete Stellen in zwölf Monaten und eine belastbare Zuordnung.
4. Die drei Richtungen folgen je einer Regel, siehe `wegweiser` in `docs/rechnen.js`.

## Abgleich

- 157 Engpassberufe 2025, wie in der [Pressemitteilung der BA](https://www.arbeitsagentur.de/presse/2026-32-fachkraefte-bleiben-knapp-zuwanderung-gewinnt-weiter-an-bedeutung).
- Verdienste für drei Berufe, wie in der [Pressemitteilung von Destatis](https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/03/PD26_103_62.html). Sie nennt Durchschnitte, die Seite zeigt den Median aus derselben Tabelle.

## Bekannte Lücken

- **Die Ähnlichkeit ist eine eigene Schätzung.** Die Zuordnung von KldB zu ESCO kann danebenliegen. Bei grober Zuordnung sagt die Seite das und empfiehlt den Beruf nicht als Ziel. Die Schwellen sind gesetzt, nicht an echten Wechseln geeicht.
- **Regionales Gehalt gibt es nur je Berufsfeld**, nicht je Einzelberuf. Der Entgeltatlas der BA hat keine dokumentierte offene Schnittstelle und wird nicht genutzt.
- **Tatsächliche Wechsel kennt die Statistik nur für Arbeitslose**, nicht für Wechsel aus einem Job heraus.
- **KI:** Das Substituierbarkeitspotenzial des IAB steht je Beruf nicht als offene Datei bereit. Deshalb der internationale Index der ILO.
- **Weiterbildung** ist nur verlinkt (mein NOW), nicht je Zielberuf ausgewählt.
- **Geschützte Berufe:** Die Liste ist von Hand gepflegt und nicht vollständig.
- Vier ESCO-Berufe liefert die Schnittstelle nicht aus.

## Vor einer redaktionellen Veröffentlichung

- Nutzungsbedingungen der BA-Statistik klären: Kommerzielle Nutzung braucht eine Erlaubnis, Presse und Rundfunk sind ausgenommen.
- Zuordnungen der meistgesuchten Berufe fachlich gegenlesen lassen.
