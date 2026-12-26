"""Lädt die neuesten Fassungen aller Quellen nach .cache/ und schreibt .cache/stand.json.

Aufruf: python skripte/laden.py [--esco]
"""

import argparse
import datetime as dt
import gzip
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
CACHE = WURZEL / ".cache"
QUELLEN = WURZEL / "quellen"

BA = "https://statistik.arbeitsagentur.de"
SUCHE = BA + "/SiteGlobals/Forms/Suche/Einzelheftsuche/Einzelheftsuche_Formular.html?topic_f="
KLDB = (
    BA + "/DE/Navigation/Grundlagen/Klassifikationen/Klassifikation-der-Berufe/KldB2010-Fassung2020/"
)
DESTATIS = "https://www.destatis.de/DE/Themen/Arbeit/Verdienste/Verdienste-Branche-Berufe/_inhalt.html"
ILO = "https://webapps.ilo.org/static/english/intserv/working-papers/wp140/index.html"
ESCO = "https://ec.europa.eu/esco/api/"

# Name: (Übersichtsseite, Muster für den Link der neuesten Fassung)
DATEIEN = {
    "arbeitsmarkt": (SUCHE + "berufe-heft-kldb2010", r"/berufe-heft-kldb2010-dwol-0-(\d{6})-xlsx\.xlsx"),
    "engpass": (SUCHE + "fachkraefte-engpassanalyse", r"/fachkraefte-engpassanalyse-dl-0-(\d{6})-zip\.zip"),
    "entgelt": (SUCHE + "beschaeftigung-entgelt-entgelt", r"/entgelt-dwolk-0-(\d{6})-xlsx\.xlsx"),
    "wechsel": (SUCHE + "berufsspezifische-aloquoten", r"/Aktuell/.*berufsspezifische-aloquoten-dl-0-xlsm\.xlsm"),
    "umsteiger": (KLDB + "Arbeitsmittel/Arbeitsmittel-Nav.html", r"/Umsteigeschluessel-KLDB2020-ISCO08\.xlsx"),
    "titel": (
        KLDB + "Systematik-Verzeichnisse/Systematik-Verzeichnisse-Nav.html",
        r"/Alphabetisches-Verzeichnis-Berufsbenennungen\.xlsx",
    ),
    "systematik": (
        KLDB + "Systematik-Verzeichnisse/Systematik-Verzeichnisse-Nav.html",
        r"/Systematisches-Verzeichnis-KldB-2020\.xlsx",
    ),
    "verdienste": (DESTATIS, r"/statistischer-bericht-verdienste-(\d+)\.xlsx"),
}


def hole(url, wartezeiten=(60, 180, 300, 600, 900)):
    """Lädt eine Adresse. Die BA begrenzt Zugriffe (HTTP 429), deshalb lange Pausen."""
    for pause in (*wartezeiten, None):
        try:
            anfrage = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Datenabgleich)"})
            with urllib.request.urlopen(anfrage, timeout=120) as antwort:
                return antwort.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as fehler:
            if pause is None or getattr(fehler, "code", 500) in (400, 401, 403, 404, 410):
                raise RuntimeError(f"{url}: {fehler}") from fehler
            print(f"  {fehler}, neuer Versuch in {pause} s")
            time.sleep(pause)


def neuester_link(seite, muster, basis):
    """Sucht den Link mit dem jüngsten Zeitraum. Kein Treffer heißt: Aufbau der Seite geändert."""
    treffer = []
    for link in re.findall(r'href="([^"]+)"', seite):
        link = re.sub(r";jsessionid=[^?#]*", "", html.unescape(link))
        if m := re.search(muster, link):
            treffer.append((m.group(1) if m.groups() else "", link))
    if not treffer:
        raise RuntimeError(f"Kein Link gefunden für {muster}")
    return urllib.parse.urljoin(basis, max(treffer, key=lambda t: t[0])[1])


def lade_dateien():
    CACHE.mkdir(exist_ok=True)
    datei = CACHE / "stand.json"
    stand = json.loads(datei.read_text()) if datei.exists() else {}
    seiten = {}
    for name, (seite, muster) in DATEIEN.items():
        if seite not in seiten:
            seiten[seite] = hole(seite).decode("utf-8", "replace")
            time.sleep(15)
        url = neuester_link(seiten[seite], muster, seite)
        ziel = CACHE / (name + Path(urllib.parse.urlparse(url).path).suffix)
        # „Aktuell“ behält seine Adresse bei neuem Inhalt und wird immer neu geholt.
        if stand.get(name, {}).get("url") == url and ziel.exists() and "/Aktuell/" not in url:
            print(f"{name}: unverändert")
        else:
            inhalt = hole(url)
            if inhalt[:2] != b"PK":
                raise RuntimeError(f"{name}: keine Excel- oder ZIP-Datei erhalten")
            ziel.write_bytes(inhalt)
            print(f"{name}: {len(inhalt)} Bytes")
            time.sleep(45)
        stand[name] = {"url": url, "datei": ziel.name, "abruf": dt.date.today().isoformat()}
        datei.write_text(json.dumps(stand, ensure_ascii=False, indent=1))


def lade_ilo():
    """Tabelle A1 des ILO-Arbeitspapiers 140: KI-Betroffenheit je ISCO-Beruf."""
    seite = hole(ILO).decode("utf-8", "replace")
    werte = {}
    for zeile in re.findall(r"<tr.*?</tr>", seite, re.S):
        z = [
            html.unescape(re.sub("<[^>]+>", "", x)).strip()
            for x in re.findall(r"<t[dh].*?</t[dh]>", zeile, re.S)
        ]
        if len(z) == 5 and re.fullmatch(r"\d{3,4}", z[1]):
            werte[z[1].zfill(4)] = [z[0], float(z[3])]
    if len(werte) < 400:
        raise RuntimeError(f"ILO-Tabelle unvollständig: {len(werte)} Berufe")
    (QUELLEN / "ilo.json").write_text(
        json.dumps({"abruf": dt.date.today().isoformat(), "url": ILO, "werte": werte}, separators=(",", ":"))
    )
    print(f"ilo: {len(werte)} Berufe")


def esco_beruf(b):
    links = b["_links"]

    def kompetenzen(art):
        return [[s["uri"].rsplit("/", 1)[1], s["title"]] for s in links.get(art, [])]

    return {
        "id": b["uri"].rsplit("/", 1)[1],
        "code": b["code"],
        "name": b["preferredLabel"].get("de") or b["title"],
        "auch": b.get("alternativeLabel", {}).get("de", []),
        "wichtig": kompetenzen("hasEssentialSkill"),
        "weitere": kompetenzen("hasOptionalSkill"),
    }


def esco_seite(nummer):
    # Ein abgebrochener Abruf lässt sich im selben Monat fortsetzen.
    ablage = CACHE / f"esco-{dt.date.today():%Y-%m}" / f"{nummer}.json"
    if ablage.exists():
        return json.loads(ablage.read_text())
    adresse = f"{ESCO}search?language=de&type=occupation&limit=20&offset={nummer}"
    try:
        d = json.loads(hole(adresse + "&full=true", (10, 30)))
        gesamt, berufe = d["total"], [esco_beruf(b) for b in d["_embedded"]["results"]]
    except RuntimeError:
        # Einzelne Berufe lösen bei der Schnittstelle einen Fehler aus und reißen die Seite mit.
        d = json.loads(hole(adresse, (10, 30)))
        gesamt, berufe = d["total"], []
        for b in d["_embedded"]["results"]:
            try:
                url = f"{ESCO}resource/occupation?language=de&uri={b['uri']}"
                berufe.append(esco_beruf(json.loads(hole(url, (5,)))))
            except RuntimeError as fehler:
                print(f"  ausgelassen: {b['title']} ({fehler})")
    ablage.write_text(json.dumps([gesamt, berufe], ensure_ascii=False))
    return [gesamt, berufe]


def lade_esco():
    """Alle ESCO-Berufe mit Kompetenzen. Die Schnittstelle ist langsam: rund eine halbe Stunde."""
    (CACHE / f"esco-{dt.date.today():%Y-%m}").mkdir(parents=True, exist_ok=True)
    gesamt = esco_seite(0)[0]
    with ThreadPoolExecutor(3) as gleichzeitig:
        seiten = list(gleichzeitig.map(esco_seite, range(-(-gesamt // 20))))
    alle = {b["id"]: b for s in seiten for b in s[1]}.values()
    berufe = sorted(alle, key=lambda b: (b["code"], b["id"]))
    if len(berufe) < gesamt - 10:
        raise RuntimeError(f"ESCO unvollständig: {len(berufe)} von {gesamt}")
    inhalt = json.dumps({"abruf": dt.date.today().isoformat(), "berufe": berufe}, ensure_ascii=False)
    (QUELLEN / "esco.json.gz").write_bytes(gzip.compress(inhalt.encode(), mtime=0))
    print(f"esco: {len(berufe)} von {gesamt} Berufen")


def esco_alter():
    datei = QUELLEN / "esco.json.gz"
    if not datei.exists():
        return 9999
    abruf = json.loads(gzip.decompress(datei.read_bytes()))["abruf"]
    return (dt.date.today() - dt.date.fromisoformat(abruf)).days


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--esco", action="store_true", help="ESCO auch dann neu laden, wenn der Abruf jung ist")
    argumente = a.parse_args()
    QUELLEN.mkdir(exist_ok=True)
    lade_dateien()
    if not (QUELLEN / "ilo.json").exists():
        lade_ilo()
    if argumente.esco or esco_alter() > 90:
        try:
            lade_esco()
        except RuntimeError as fehler:
            # ESCO ist eine Ergänzung: Bei einem Ausfall gilt der alte Abruf mit sichtbarem Stand weiter.
            print(f"::warning::ESCO nicht aktualisiert: {fehler}")
