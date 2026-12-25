# Werte aktualisieren

Fast alles läuft automatisch, siehe README. Von Hand gepflegt werden nur die Werte unten. Am Monatsersten schlägt der Lauf „Quellen und Prüftermine“ fehl, sobald `pruefenBis` in `werte.json` vorbei ist.

1. **Geschützte Berufe** (`reglementiert.titel` in `werte.json`): mit dem Verzeichnis unter `quellen.reglementiert.url` vergleichen. Titel genau so schreiben wie im Berufsverzeichnis der BA, ein Test prüft das. Danach `stand` anpassen.
2. **Berufsverzeichnis**: Hat die BA eine neue Fassung, `quellen.klassifikation.stand` anpassen.
3. **ILO**: Gibt es eine neuere Fassung des Index, Adresse in `skripte/laden.py` und Stand in `skripte/bauen.py` ändern, `quellen/ilo.json` neu laden.
4. **Zuordnungen** (`VON_HAND` in `skripte/bauen.py`): bei Rückmeldungen ergänzen.
5. **Links** zu mein NOW und KI-Job-Check auf der Seite öffnen.
6. Tests laufen lassen, `pruefenBis` um sechs Monate nach hinten setzen.

## Wenn der wöchentliche Lauf abbricht

- „Kein Link gefunden“: Die Quelle hat ihre Seite umgebaut. Muster in `DATEIEN` (`skripte/laden.py`) anpassen.
- „AufbauFehler“: Spalten oder Blätter haben sich geändert. Datei ansehen, Leseroutine in `skripte/bauen.py` anpassen.
- „älter als … Monate“: Die Quelle hat nichts Neues veröffentlicht. Nicht das Höchstalter erhöhen, sondern entscheiden, ob der Wert online bleiben darf.
