# Werte aktualisieren

Neue Zahlen lädt der Lauf „Daten aktualisieren und veröffentlichen“, der von Hand gestartet wird, siehe README. Von Hand gepflegt werden die Werte unten, spätestens zum Termin `pruefenBis` in `werte.json`. Eine automatische Erinnerung gibt es nicht. Der Lauf „Quellen und Prüftermine“ zeigt auf Wunsch, ob der Termin vorbei ist.

1. **Geschützte Berufe** (`reglementiert.titel` in `werte.json`): mit dem Verzeichnis unter `quellen.reglementiert.url` vergleichen. Titel genau so schreiben wie im Berufsverzeichnis der BA, ein Test prüft das. Danach `stand` anpassen.
2. **Berufsverzeichnis**: Hat die BA eine neue Fassung, `quellen.klassifikation.stand` anpassen.
3. **ILO**: Gibt es eine neuere Fassung des Index, Adresse in `skripte/laden.py` und Stand in `skripte/bauen.py` ändern, `quellen/ilo.json` neu laden.
4. **Zuordnungen** (`VON_HAND` in `skripte/bauen.py`): bei Rückmeldungen ergänzen.
5. **Links** zu mein NOW und KI-Job-Check auf der Seite öffnen.
6. Tests laufen lassen, `pruefenBis` um sechs Monate nach hinten setzen.

## Wenn der Lauf abbricht

- „Kein Link gefunden“: Die Quelle hat ihre Seite umgebaut. Muster in `DATEIEN` (`skripte/laden.py`) anpassen.
- „AufbauFehler“: Spalten oder Blätter haben sich geändert. Datei ansehen, Leseroutine in `skripte/bauen.py` anpassen.
- „älter als … Monate“: Die Quelle hat nichts Neues veröffentlicht. Nicht das Höchstalter erhöhen, sondern entscheiden, ob der Wert online bleiben darf.
