"""Prüft docs/daten/ vor dem Veröffentlichen. Jeder Fehler bricht ab, die alte Fassung bleibt online.

Aufruf: python skripte/pruefen.py            Alter, Vollständigkeit, Vergleich mit der letzten Fassung
        python skripte/pruefen.py --faellig  meldet von Hand gepflegte Werte, deren Prüftermin vorbei ist
"""

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
DATEIEN = ("berufe", "titel", "verwandt", "regionen", "wechsel", "stand")
# Um so viel darf eine Anzahl gegenüber der letzten Fassung höchstens sinken.
HOECHSTER_SCHWUND = 0.1


def alter_monate(stand, heute):
    return (heute.year - int(stand[:4])) * 12 + heute.month - int(stand[5:7])


def pruefe_alter(quellen, staende, heute):
    fehler = []
    for k, q in quellen.items():
        stand = staende.get(k) or q.get("stand")
        if not stand:
            fehler.append(f"{k}: kein Stand")
        elif q["rolle"] == "Hauptdaten" and "maxAlterMonate" not in q:
            fehler.append(f"{k}: Hauptdaten ohne Höchstalter")
        elif alter_monate(stand, heute) > q.get("maxAlterMonate", 9999):
            fehler.append(f"{k}: Stand {stand} ist älter als {q['maxAlterMonate']} Monate")
    fehler += [f"{k}: Stand ohne Quelle in werte.json" for k in staende if k not in quellen]
    return fehler


def kennzahlen(d):
    berufe = d["berufe"].values()
    return {
        "Berufe": len(d["berufe"]),
        "Titel": len(d["titel"]),
        "Berufe mit Gehalt": sum("w" in b for b in berufe),
        "Berufe mit Stellen": sum(bool(b.get("s", [0])[0]) for b in berufe),
        "Berufe mit KI-Wert": sum("ki" in b for b in berufe),
        "Berufe mit Engpasswert": sum("e" in b for b in berufe),
        "Berufe mit Verwandten": sum(bool(v) for v in d["verwandt"]["berufe"].values()),
        "Kreise": len(d["regionen"]["kreise"]),
        "Gehälter in Regionen": sum(len(v) for v in d["regionen"]["entgelt"].values()),
        "Berufsgruppen mit Wechseln": len(d["wechsel"]["von"]),
    }


def pruefe_inhalt(d):
    fehler = []
    for k, b in d["berufe"].items():
        if "w" in b and not 1500 <= b["w"] <= 40000:
            fehler.append(f"{k}: Gehalt {b['w']} unplausibel")
        for art in "as":
            werte = b.get(art, [])
            # Die Länder zusammen können nicht über Deutschland liegen (gesperrte Werte fehlen).
            if werte and werte[0] is not None and sum(w or 0 for w in werte[1:]) > werte[0] * 1.02 + 5:
                fehler.append(f"{k}: Länder ergeben mehr als Deutschland")
    for k, liste in d["verwandt"]["berufe"].items():
        for z, *_ in liste:
            if "w" not in d["berufe"][z] or z == k:
                fehler.append(f"{k}: Ziel {z} ohne Gehalt oder derselbe Beruf")
    return fehler


def vergleiche(neu, alt):
    fehler = []
    for name, wert in kennzahlen(alt).items():
        jetzt = kennzahlen(neu)[name]
        if jetzt < wert * (1 - HOECHSTER_SCHWUND):
            fehler.append(f"{name}: von {wert} auf {jetzt} gesunken")
    for k, stand in alt["stand"]["stand"].items():
        if neu["stand"]["stand"].get(k, "") < stand:
            fehler.append(f"{k}: Stand {neu['stand']['stand'].get(k)} älter als zuvor ({stand})")
    return fehler


def letzte_fassung():
    """Die zuletzt eingecheckte Fassung, oder None beim ersten Mal."""
    d = {}
    for name in DATEIEN:
        r = subprocess.run(
            ["git", "show", f"HEAD:docs/daten/{name}.json"], cwd=WURZEL, capture_output=True, check=False
        )
        if r.returncode:
            return None
        d[name] = json.loads(r.stdout)
    return d


def main():
    werte = json.loads((WURZEL / "docs" / "werte.json").read_text())
    heute = dt.date.today()
    if "--faellig" in sys.argv:
        if heute.isoformat() > werte["pruefenBis"]:
            sys.exit(f"Prüftermin {werte['pruefenBis']} ist vorbei, siehe docs/werte-aktualisieren.md")
        print(f"Nächster Prüftermin: {werte['pruefenBis']}")
        return
    neu = {n: json.loads((WURZEL / "docs" / "daten" / f"{n}.json").read_text()) for n in DATEIEN}
    fehler = pruefe_alter(werte["quellen"], neu["stand"]["stand"], heute) + pruefe_inhalt(neu)
    if alt := letzte_fassung():
        fehler += vergleiche(neu, alt)
    if fehler:
        sys.exit("Nicht veröffentlichen:\n" + "\n".join(fehler[:30]))
    print("In Ordnung:", ", ".join(f"{k} {v}" for k, v in kennzahlen(neu).items()))


if __name__ == "__main__":
    main()
