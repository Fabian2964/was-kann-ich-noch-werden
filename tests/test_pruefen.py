"""Prüfregeln und Abgleich der echten Daten mit anderswo veröffentlichten Werten."""

import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "skripte"))
import bauen
import pruefen

D = {n: json.loads((WURZEL / "docs" / "daten" / f"{n}.json").read_text()) for n in pruefen.DATEIEN}
WERTE = json.loads((WURZEL / "docs" / "werte.json").read_text())


def test_zu_alte_hauptdaten_brechen_ab():
    q = {"a": {"rolle": "Hauptdaten", "maxAlterMonate": 24}}
    assert pruefen.pruefe_alter(q, {"a": "2025-04"}, dt.date(2027, 4, 30)) == []
    assert pruefen.pruefe_alter(q, {"a": "2025-04"}, dt.date(2027, 5, 1))
    assert pruefen.pruefe_alter({"a": {"rolle": "Hauptdaten"}}, {"a": "2025-04"}, dt.date(2025, 5, 1))
    assert pruefen.pruefe_alter({}, {"b": "2025-04"}, dt.date(2025, 5, 1))


def test_einbruch_und_aelterer_stand_brechen_ab():
    assert pruefen.vergleiche(D, D) == []
    weniger = {**D, "berufe": dict(list(D["berufe"].items())[:500])}
    assert any("Berufe" in f for f in pruefen.vergleiche(weniger, D))
    aelter = copy.deepcopy(D["stand"])
    aelter["stand"]["arbeitsmarkt"] = "2020-01"
    assert pruefen.vergleiche({**D, "stand": aelter}, D)


def test_jede_quelle_ist_vollstaendig():
    for k, q in WERTE["quellen"].items():
        assert {"titel", "url", "zweck", "lizenz", "rolle", "rhythmus"} <= q.keys(), k
        assert q["url"].startswith("https://")
    assert WERTE["reglementiert"]["quelle"] in WERTE["quellen"]


def test_geschuetzte_titel_stehen_im_berufsverzeichnis():
    titel = {t for t, _ in D["titel"]}
    assert [t for t in WERTE["reglementiert"]["titel"] if t not in titel] == []


def test_von_hand_zugeordnete_berufe_wirken():
    assert [k for k in bauen.VON_HAND if D["berufe"][k].get("g") or not D["verwandt"]["berufe"][k]] == []


# https://www.arbeitsagentur.de/presse/2026-32-fachkraefte-bleiben-knapp-zuwanderung-gewinnt-weiter-an-bedeutung
@pytest.mark.skipif(D["stand"]["stand"]["engpass"] != "2025-12", reason="Vergleichswert gilt für 2025")
def test_zahl_der_engpassberufe_wie_in_der_ba_pressemitteilung():
    assert D["stand"]["engpassberufe"] == 157


# https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/03/PD26_103_62.html nennt Durchschnitte
# für April 2025. Sie stehen in derselben Tabelle neben dem Median, den die Seite verwendet.
@pytest.mark.skipif(not (bauen.CACHE / "verdienste.xlsx").exists(), reason="Quelldatei nicht geladen")
@pytest.mark.skipif(D["stand"]["stand"]["verdienste"] != "2025-04", reason="Vergleichswert gilt für 2025")
def test_verdienste_wie_in_der_destatis_pressemitteilung():
    zeilen = bauen.mappe(bauen.CACHE / "verdienste.xlsx")["csv-62361-03_3"].iter_rows(values_only=True)
    spalten = next(zeilen)
    je_beruf = {z[11]: z for z in zeilen}
    assert spalten[13].startswith("VST047__Durchschn")
    for beruf, wert in {"32122": 3910, "82312": 2470, "24522": 4179}.items():
        assert je_beruf[f"KB10-{beruf}"][13] == wert
        assert D["berufe"][beruf]["w"] == je_beruf[f"KB10-{beruf}"][14]
