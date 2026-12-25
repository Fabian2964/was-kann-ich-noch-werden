"""Aufbereitung mit fiktiven Beispieldaten, ohne Netz."""

import datetime as dt
import io
import sys
import zipfile
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skripte"))
import bauen
import laden


def buch(blaetter):
    w = openpyxl.Workbook()
    w.remove(w.active)
    for name, zeilen in blaetter.items():
        blatt = w.create_sheet(name)
        for z in zeilen:
            blatt.append(z)
    ablage = io.BytesIO()
    w.save(ablage)
    return ablage


def verdienste(spalte="VST052__Mittlere_Brutto"):
    zeilen = [[f"S{i}" for i in range(13)] + ["VST047__Durchschn", spalte]]
    for i in range(1000):
        wert = "/" if i == 0 else 3000 + i
        zeilen.append([*[None] * 4, dt.datetime(2025, 4, 1), *[None] * 6, f"KB10-{10000 + i}", "x", 9999, wert])
    return buch({"csv-62361-03_3": zeilen})


def test_verdienste_nimmt_median_und_laesst_gesperrte_werte_leer():
    werte, stand = bauen.lies_verdienste(verdienste())
    assert werte["10000"] is None and werte["10001"] == 3001 and stand == "2025-04"


def test_geaenderter_aufbau_bricht_ab():
    with pytest.raises(bauen.AufbauFehler):
        bauen.lies_verdienste(verdienste(spalte="Anders"))


def engpass(sonderzeile="Pflegeberufe"):
    kopf = ["Beruf", "Durchschnittliche Punktezahl"]
    bund = {}
    for i, blatt in enumerate(("Fachkräfte", "Spezialisten", "Experten")):
        zeilen = [["x"]] * 5 + [["2025"], ["x"], ["x"], kopf]
        zeilen += [[f"{1000 + j} Beruf", 2.0 if j < 5 else 1.0] for j in range(150)]
        zeilen += [[sonderzeile, 2.5], ["9999 Ohne Wert", None]] if i == 0 else []
        bund[blatt] = zeilen
    laender = list(bauen.LAENDER.values())
    # Zwölf Regionen, vier davon aus zwei Ländern.
    regionen = [" / ".join(laender[i : i + 2]) for i in range(0, 8, 2)] + laender[8:]
    land = {
        b: [["Beruf", "Nr", "Deutschland", *regionen]]
        + [[f"{j} Gruppe", str(j), 1, *range(12)] for j in range(100, 130)]
        + [["Pflegeberufe", "Pfl", 1, *[2.5] * 12]]
        for b in bund
    }
    datei = io.BytesIO()
    with zipfile.ZipFile(datei, "w") as z:
        z.writestr("2025_Deutschland_Engpass.xlsx", buch(bund).getvalue())
        z.writestr("2025_Länderergebnisse.xlsx", buch(land).getvalue())
    return datei


def test_engpass_sammelzeilen_und_zusammengelegte_laender():
    bund, land, anzahl, stand = bauen.lies_engpass(engpass())
    assert anzahl == 16 and stand == "2025-12"
    assert bund["81302"] == bund["82102"] == 2.5 and "81342" not in bund  # Rettungsdienst zählt nicht zur Pflege
    assert land["81302"] == [2.5] * 16 and "8132" not in land
    assert land["1002"][:3] == [0, 0, 1]


def test_unbekannte_sammelzeile_bricht_ab():
    with pytest.raises(bauen.AufbauFehler):
        bauen.lies_engpass(engpass("Neue Sammelzeile"))


def esco(code, name, wichtig, weitere=(), auch=()):
    return {
        "code": code,
        "name": name,
        "auch": list(auch),
        "wichtig": [[s, s] for s in wichtig],
        "weitere": [[s, s] for s in weitere],
    }


ESCO = [
    esco("1000.1", "Bäcker/Bäckerin", ["teig", "ofen", "hygiene", "frühschicht"]),
    esco("1000.2", "Metzger/Metzgerin", ["fleisch", "hygiene"]),
    esco("2000.1", "Konditor/Konditorin", ["teig", "ofen", "hygiene", "verzieren"]),
    esco("3000.1", "Pilot/Pilotin", ["fliegen", "funk", "wetter"]),
]


def test_zuordnung_nimmt_gleichen_namen_vor_ganzer_gruppe():
    titel = [("Bäcker/in", "11112"), ("Konditor/in", "22222"), ("Unbekannt/e", "33332")]
    z = bauen.ordne_esco_zu({"11112": ["1000"], "22222": ["1000"], "33332": ["1000"]}, titel, ESCO)
    assert z == {"11112": ([0], 3), "22222": ([2], 2), "33332": ([0, 1], 0)}


def test_verwandte_nur_mit_gemeinsamen_kompetenzen():
    z = {"11112": ([0], 3), "22222": ([2], 3), "33334": ([3], 3)}
    paare = bauen.verwandte(bauen.profile(z, ESCO), z, list(z), lambda k: k)
    ((ziel, wert, gemeinsam, neu),) = paare["11112"]
    assert ziel == "22222" and 0 < wert < 1
    assert set(gemeinsam) == {"teig", "ofen", "hygiene"} and neu == ["verzieren"]
    assert paare["33334"] == []


@pytest.mark.parametrize(
    "lang, kurz",
    [
        ("Berufe in der technischen Informatik - hoch komplexe Tätigkeiten", "Technische Informatik"),
        ("Berufe im Verkauf (ohne Produktspezialisierung) - fachlich ausgerichtete Tätigkeiten", "Verkauf (ohne Produktspezialisierung)"),
        ("Aufsichtskräfte - Hochbau", "Aufsicht: Hochbau"),
    ],
)
def test_anzeigename(lang, kurz):
    assert bauen.anzeigename(lang) == kurz


def test_neuester_link_nimmt_juengsten_zeitraum():
    seite = '<a href="/a-202610.xlsx;jsessionid=X?v=1"> <a href="/a-202611.xlsx?b=1&amp;v=2"> <a href="/b.pdf">'
    assert laden.neuester_link(seite, r"/a-(\d{6})\.xlsx", "https://x.de/s") == "https://x.de/a-202611.xlsx?b=1&v=2"
    with pytest.raises(RuntimeError):
        laden.neuester_link(seite, r"/c\.xlsx", "https://x.de/s")
