"""Baut aus den geladenen Quellen die JSON-Dateien der Seite (docs/daten/)."""

import datetime as dt
import gzip
import io
import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

WURZEL = Path(__file__).resolve().parent.parent
CACHE = WURZEL / ".cache"
QUELLEN = WURZEL / "quellen"
ZIEL = WURZEL / "docs" / "daten"

LAENDER = {
    "01": "Schleswig-Holstein",
    "02": "Hamburg",
    "03": "Niedersachsen",
    "04": "Bremen",
    "05": "Nordrhein-Westfalen",
    "06": "Hessen",
    "07": "Rheinland-Pfalz",
    "08": "Baden-Württemberg",
    "09": "Bayern",
    "10": "Saarland",
    "11": "Berlin",
    "12": "Brandenburg",
    "13": "Mecklenburg-Vorpommern",
    "14": "Sachsen",
    "15": "Sachsen-Anhalt",
    "16": "Thüringen",
}
KI_STUFEN = ["Not Exposed", "Minimal Exposure", "Gradient 1", "Gradient 2", "Gradient 3", "Gradient 4"]

# Laut BA sind Krankenpflege (813) und Altenpflege (821) nur gemeinsam zu betrachten.
PFLEGE = re.compile(r"^(8130|8138|821[0-8])")

# Zusammengefasste Zeilen der Engpassanalyse und die Berufsuntergruppen, für die sie gelten
# (Fußnote 4 im Bericht der BA; Kindererziehung gilt für Fachkräfte und Spezialisten).
SAMMELZEILEN = {
    "Pflegeberufe": ("8130", "8131", "8132", "8138", "8139", "8210", "8218", "8219"),
    "Berufe in der Kindererziehung": ("8311",),
}

# Wörter, die in vielen Berufsnamen vorkommen und deshalb keine Verwandtschaft belegen.
ALLERWELT = set(
    "techniker technikerin technisch technische technischer fachkraft facharbeiter facharbeiterin helfer "
    "helferin assistent assistentin assistenz leiter leiterin berater beraterin manager managerin "
    "spezialist spezialistin meister meisterin mitarbeiter mitarbeiterin referent referentin ingenieur "
    "ingenieurin angestellte angestellter kaufmann kauffrau kaufleute sonstige allgemein allgemeine "
    "bereich fachwirt fachwirtin experte expertin arbeiter arbeiterin bediener bedienerin fachmann "
    "fachfrau dienst service betrieb schwerpunkt fachrichtung sachbearbeiter sachbearbeiterin".split()
)

# Ähnlichkeit: „weitere“ Kompetenzen zählen weniger als „wichtige“ (ESCO: optional und essential).
GEWICHT_WEITERE = 0.4
MINDEST_AEHNLICHKEIT = 0.05
HOECHSTENS_VERWANDTE = 25
# Zielberufe brauchen einen spürbaren Stellenmarkt: gemeldete Stellen in zwölf Monaten, bundesweit.
MINDEST_STELLENZUGANG = 100


# ESCO führt Pflegefachkräfte nur unter ISCO 2221, der deutsche Umsteiger unter 3221.
ISCO_ERSATZ = {"3221": "2221"}


# Große Berufe, bei denen BA und ESCO verschiedene Namen verwenden. Von Hand geprüft am 25.12.2026,
# Name in ESCO (männliche Form). Die Liste ist bewusst kurz: Nur eindeutige Fälle.
VON_HAND = {
    "82102": ["Krankenpfleger Allgemeine Krankenpflege", "Pflegehelfer"],  # Altenpfleger/in
    "73202": ["Verwaltungsassistent"],  # Verwaltungsfachangestellte/r
    "73203": ["Verwaltungsassistent", "Verwaltungsbeamter"],  # Verwaltungsfachwirt/in
    "83133": ["Sozialbetreuer Behindertenbetreuung"],  # Heilerziehungspfleger/in
    "33302": ["Deckenverkleider", "Stuckateur"],  # Trockenbauer/in
    "81404": ["Arzt für Allgemeinmedizin", "Facharzt"],  # Arzt/Ärztin
    "29202": ["Lebensmittelproduktionsmitarbeiter"],  # Lebensmittelfachkraft
    "32202": ["Kanalbauer"],  # Tiefbauer/in
    "43102": ["Fachinformatiker der Fachrichtung Systemintegration"],  # EDV-Fachmann/-frau
    "83112": ["Kinderbetreuer"],  # Kinderpfleger/in
    "81332": ["Anästhesietechnischer Assistent"],  # OP- und Anästhesieassistenz
    "26303": ["Elektrotechniker"],  # Elektroniktechniker/in
    "51622": ["Speditionskaufmann", "Frachtdisponent"],  # Speditionskaufmann/-frau
    "51632": ["Frachtdisponent", "Logistikkoordinator Schienenverkehr"],  # Disponent/in im Güterverkehr
    "71513": ["Personalsachbearbeiter"],  # Personalfachwirt/in
}


class AufbauFehler(RuntimeError):
    """Eine Quelle sieht anders aus als erwartet. Dann lieber nichts veröffentlichen."""


def erwarte(bedingung, meldung):
    if not bedingung:
        raise AufbauFehler(meldung)


def mappe(quelle):
    return openpyxl.load_workbook(quelle, read_only=True, data_only=True)


def zahl(wert):
    """Nur echte Zahlen. Gesperrte oder unsichere Werte („/“, „.“, „X“, „*“) werden None."""
    return wert if isinstance(wert, (int, float)) and not isinstance(wert, bool) else None


def monat(wert):
    return f"{wert.year}-{wert.month:02d}"


# ---------- Einzelne Quellen ----------


def lies_systematik(datei):
    lang = {}
    for z in mappe(datei)["Systematik_Langbezeichnungen"].iter_rows(min_row=5, values_only=True):
        if z[0] is not None and re.fullmatch(r"\d{1,5}", str(z[0]).strip()):
            lang[str(z[0]).strip()] = str(z[1]).strip()
    erwarte(sum(len(k) == 5 for k in lang) >= 1300, "Systematik: zu wenige Berufsgattungen")
    return lang


def lies_titel(datei):
    titel = []
    for z in mappe(datei)["alphabet_Verz_Berufsb"].iter_rows(min_row=5, values_only=True):
        if z[0] and re.fullmatch(r"\d{5}", str(z[1] or "").strip()):
            titel.append((str(z[0]).strip(), str(z[1]).strip()))
    erwarte(len(titel) > 15000, f"Berufsverzeichnis: nur {len(titel)} Titel")
    return titel


def lies_umsteiger(datei):
    """KldB-Beruf -> ISCO-Berufe, der amtliche Schwerpunkt zuerst."""
    blatt = next(b for b in mappe(datei) if b.title.startswith("Umsteiger"))
    zeilen = list(blatt.iter_rows(min_row=5, values_only=True))
    erwarte("ISCO-08" in str(zeilen[0][3]) and "Schwerpunkt" in str(zeilen[0][7]), "Umsteiger: Spalten")
    isco = defaultdict(list)
    for z in zeilen[1:]:
        if re.fullmatch(r"\d{5}", str(z[0] or "").strip()):
            isco[str(z[0]).strip()].append((int(z[7] or 9), str(z[3]).strip().zfill(4)))
    return {k: [c for _, c in sorted(v)] for k, v in isco.items()}


def lies_verdienste(datei):
    blatt = mappe(datei)["csv-62361-03_3"]
    zeilen = blatt.iter_rows(values_only=True)
    kopf = list(next(zeilen))
    spalte = next((i for i, k in enumerate(kopf) if str(k).startswith("VST052__Mittlere_Brutto")), None)
    erwarte(spalte is not None, "Destatis: Spalte für den Median fehlt")
    werte, zeit = {}, None
    for z in zeilen:
        if m := re.fullmatch(r"KB10-(\d{5})", str(z[11])):
            werte[m.group(1)] = zahl(z[spalte])
            zeit = z[4]
    erwarte(sum(v is not None for v in werte.values()) > 900, "Destatis: zu wenige Verdienste")
    return werte, monat(zeit if isinstance(zeit, dt.datetime) else dt.datetime.fromisoformat(str(zeit)))


def lies_arbeitsmarkt(datei):
    """Arbeitslose und gemeldete Stellen je Berufsgattung, Reihenfolge: Deutschland, dann Länder."""
    w = mappe(datei)
    reihenfolge = ["Deutschland", *LAENDER.values()]
    daten, stand = defaultdict(lambda: [[None] * 17, [None] * 17, None]), None
    gesehen = set()
    for blatt in w:
        if not blatt.title.startswith("2."):
            continue
        z = list(blatt.iter_rows(values_only=True))
        region = str(z[5][0]).strip()
        if region not in reihenfolge:
            continue
        erwarte("Arbeitslose" in str(z[10]) and "Gemeldete Arbeitsstellen" in str(z[10]), "Arbeitsmarkt: Kopf")
        erwarte(z[10].index("Arbeitslose") == 2, "Arbeitsmarkt: Spalte Arbeitslose")
        erwarte(z[10].index("Gemeldete Arbeitsstellen") == 10, "Arbeitsmarkt: Spalte Stellen")
        i = reihenfolge.index(region)
        gesehen.add(region)
        stand = monat(z[6][0])
        for r in z[15:]:
            if re.fullmatch(r"\d{5}", str(r[0] or "").strip()):
                eintrag = daten[str(r[0]).strip()]
                eintrag[0][i], eintrag[1][i] = zahl(r[2]), zahl(r[10])
                if i == 0:
                    eintrag[2] = zahl(r[14])
    erwarte(len(gesehen) == 17, f"Arbeitsmarkt: Regionen fehlen {set(reihenfolge) - gesehen}")
    return dict(daten), stand


def lies_engpass(datei):
    """Engpasswerte: Bund je Berufsgattung, Länder je Berufsgruppe und Anforderungsniveau.

    Dritter Wert ist die Zahl der Engpassberufe, wie die BA sie zählt (Sammelzeilen einmal).
    """
    archiv = zipfile.ZipFile(datei)

    def buch(muster):
        name = next((n for n in archiv.namelist() if re.search(muster, n)), None)
        erwarte(name, f"Engpassanalyse: Datei {muster} fehlt")
        return mappe(io.BytesIO(archiv.read(name)))

    bund, land, jahr, anzahl = {}, {}, None, 0
    niveaus = {"Fachkräfte": "2", "Spezialisten": "3", "Experten": "4"}
    w = buch(r"Deutschland_Engpass\.xlsx$")
    for blatt, niveau in niveaus.items():
        zeilen = list(w[blatt].iter_rows(values_only=True))
        jahr = int(zeilen[5][0])
        spalte = zeilen[8].index("Durchschnittliche Punktezahl")
        for z in zeilen[9:]:
            name, wert = str(z[0] or "").strip(), zahl(z[spalte])
            if wert is None:
                continue
            anzahl += wert >= 2
            if m := re.match(r"(\d{4}) ", name):
                bund[m.group(1) + niveau] = round(wert, 2)
                continue
            erwarte(name in SAMMELZEILEN, f"Engpassanalyse: unbekannte Zeile {name}")
            for gruppe in SAMMELZEILEN[name]:
                for n in ("23" if name == "Berufe in der Kindererziehung" else niveau):
                    bund[gruppe + n] = round(wert, 2)
    w = buch(r"L.*nderergebnisse\.xlsx$")
    regionen = None
    for blatt, niveau in niveaus.items():
        zeilen = list(w[blatt].iter_rows(values_only=True))
        kopf = next(z for z in zeilen if z[2] == "Deutschland")
        regionen = [str(k).split(" / ") for k in kopf[3:15]]
        for z in zeilen:
            if re.fullmatch(r"\d{3}|Pfl", gruppe := str(z[1] or "").strip()):
                je_land = {}
                for namen, wert in zip(regionen, z[3:15], strict=True):
                    for n in namen:
                        if zahl(wert) is not None:
                            je_land[n] = round(wert, 2)
                if not je_land:
                    continue
                # „Pfl“ sind die Pflegeberufe, „(Fk+Sp)“ gilt für Fachkräfte und Spezialisten.
                for g in SAMMELZEILEN["Pflegeberufe"] if gruppe == "Pfl" else (gruppe,):
                    for n in "23" if "(Fk+Sp)" in str(z[0]) else niveau:
                        land[g + n] = [je_land.get(name) for name in LAENDER.values()]
    erwarte(sorted(n for r in regionen for n in r) == sorted(LAENDER.values()), "Engpassanalyse: Länder")
    erwarte(len(bund) > 300 and len(land) > 80, "Engpassanalyse: zu wenige Werte")
    return bund, land, anzahl, f"{jahr}-12"


def lies_entgelt(datei):
    """Medianentgelt je Berufsfeld (Berufshauptgruppe, teils feiner) für Bund, Länder und Kreise."""
    blatt = mappe(datei)["8.4"]
    zeilen = blatt.iter_rows(values_only=True)
    oben = [next(zeilen) for _ in range(9)]
    stand = re.search(r"Stichtag: \d\d\.(\d\d)\.(\d{4})", str(oben))
    erwarte(stand and "Median" in str(oben[6][10]), "Entgelt: Kopf")
    kreise, felder, werte = {}, {}, defaultdict(dict)
    for z in zeilen:
        ags = str(z[0] or "").strip()
        m = re.match(r"(\d{2,4}) (.+)", str(z[2] or ""))
        if not re.fullmatch(r"D|\d{2}|\d{5}", ags) or not m:
            continue
        kreise[ags] = str(z[1]).strip()
        felder[m.group(1)] = re.sub(r"\d\)$", "", m.group(2)).strip()
        if zahl(z[10]) is not None:
            werte[m.group(1)][ags] = round(z[10])
    erwarte(len(kreise) >= 400 and len(felder) > 50, "Entgelt: zu wenige Kreise oder Felder")
    return kreise, felder, dict(werte), f"{stand.group(2)}-{stand.group(1)}"


def lies_wechsel(datei):
    """In welche Berufsgruppen Arbeitslose bei Aufnahme einer Beschäftigung tatsächlich wechseln."""
    alle, jahr = defaultdict(lambda: [0, 0, []]), 0
    for ziel, ein, anzahl, _ in mappe(datei)["mobi_top10"].iter_rows(min_row=2, values_only=True):
        m = re.fullmatch(r"D_(\d{3}) .*_(\d{4})_0", str(ziel))
        if not m or zahl(anzahl) is None:
            continue
        jahr = max(jahr, int(m.group(2)))
        gruppe = alle[m.group(1)]
        if ein == "Ins Gesamt":
            gruppe[0] = anzahl
        elif e := re.match(r"Ins (\d{3}) ", str(ein)):
            if e.group(1) == m.group(1):
                gruppe[1] = anzahl
            else:
                gruppe[2].append([e.group(1), anzahl])
    # Erst ab 50 Fällen aussagekräftig (Mindestfallzahl der BA).
    alle = {k: v for k, v in alle.items() if v[0] >= 50}
    erwarte(len(alle) > 90, "Berufswechsel: zu wenige Gruppen")
    return alle, f"{jahr}-12"


# ---------- Verwandtschaft über Kompetenzen ----------


def grundform(titel):
    """„Redakteur/in - Online (Presse)“ -> „redakteur“, „Journalist/Journalistin“ -> „journalist“."""
    t = re.sub(r"\(.*?\)", "", titel)
    t = re.split(r"/", t)[0]
    return re.sub(r"\s+", " ", t).strip(" -").lower()


def stamm(wort):
    """Wort ohne Endung für den groben Namensvergleich: „Mechatronikerin“ und „Mechatronik“."""
    return re.sub(r"(innen|erin|erinnen|in|er|ik|en|e|s)$", "", wort)


def staemme(texte):
    worte = {w for t in texte for w in re.findall(r"[a-zäöüß]{5,}", t.lower())}
    return {stamm(w) for w in worte - ALLERWELT}


def ordne_esco_zu(isco, titel, esco):
    """Berufsgattung -> (ESCO-Berufe, Güte).

    Der amtliche Umsteigeschlüssel gibt die ISCO-Gruppen vor. Darin zählen die ESCO-Berufe, deren
    Name im BA-Verzeichnis dieser Berufsgattung steht. Güte:
      3  gleicher Name in der amtlichen ISCO-Gruppe
      2  gleicher Name in einer anderen ISCO-Gruppe oder von Hand zugeordnet (VON_HAND)
      1  gemeinsamer Wortstamm in der amtlichen ISCO-Gruppe
      0  kein Name passt, alle Berufe der ISCO-Gruppe. Zu grob für eine Empfehlung.
    """
    je_isco = defaultdict(list)
    for i, b in enumerate(esco):
        je_isco[b["code"].split(".")[0]].append(i)
    namen = [{grundform(n) for n in [b["name"], *b["auch"]]} for b in esco]
    stamm_esco = [staemme(n) for n in namen]
    je_name = defaultdict(set)
    for i, n in enumerate(namen):
        for x in n:
            je_name[x].add(i)
    je_beruf, genau = defaultdict(set), defaultdict(set)
    for t, k in titel:
        name = grundform(t)
        je_beruf[k].add(name)
        # „Assistent/in - Kinderpflege“ heißt nicht einfach „Assistent“: Außerhalb der amtlichen
        # Gruppe zählen nur Titel ohne Zusatz.
        if not re.search(r" - |\(", t) and name not in ALLERWELT:
            genau[k].add(name)
    je_erstem = {b["name"].split("/")[0].strip(): i for i, b in enumerate(esco)}
    zuordnung = {}
    for k, amtlich in isco.items():
        if von_hand := [je_erstem[n] for n in VON_HAND.get(k, []) if n in je_erstem]:
            zuordnung[k] = (von_hand, 2)
            continue
        kandidaten = [i for g in amtlich for i in je_isco[ISCO_ERSATZ.get(g, g)]]
        in_gruppe = [i for i in kandidaten if namen[i] & je_beruf[k]]
        gleich = sorted({i for t in genau[k] for i in je_name[t]})
        eigene = staemme(je_beruf[k])
        aehnlich = [i for i in kandidaten if stamm_esco[i] & eigene]
        for gewaehlt, guete in ((in_gruppe, 3), (gleich, 2), (aehnlich, 1), (kandidaten, 0)):
            if gewaehlt:
                zuordnung[k] = (gewaehlt, guete)
                break
    return zuordnung


def profile(zuordnung, esco):
    """Gewichtetes Kompetenzprofil je Berufsgattung, seltene Kompetenzen zählen mehr."""
    haeufigkeit = Counter(s for b in esco for s, _ in {tuple(x) for x in b["wichtig"] + b["weitere"]})
    n = len(esco)
    ergebnis = {}
    for k, (berufe, _) in zuordnung.items():
        p, wichtig = defaultdict(float), Counter()
        for i in berufe:
            for s, _name in esco[i]["wichtig"]:
                p[s] += 1 / len(berufe)
                wichtig[s] += 1
            for s, _name in esco[i]["weitere"]:
                p[s] += GEWICHT_WEITERE / len(berufe)
        p = {s: v * math.log(n / haeufigkeit[s]) for s, v in p.items()}
        laenge = math.sqrt(sum(v * v for v in p.values()))
        if laenge:
            # Zweiter Wert: Anteil der zugeordneten ESCO-Berufe, für die eine Kompetenz wichtig ist.
            ergebnis[k] = (
                {s: v / laenge for s, v in p.items()},
                {s: anzahl / len(berufe) for s, anzahl in wichtig.items()},
            )
    return ergebnis


def verwandte(profil, zuordnung, ziele, name):
    """Je Beruf die ähnlichsten Zielberufe (Kosinus der Profile) mit gemeinsamen und neuen Kompetenzen."""
    index = defaultdict(list)
    for z in ziele:
        for s, v in profil[z][0].items():
            index[s].append((z, v))
    ergebnis = {}
    for k, (p, kern_k) in profil.items():
        wert = defaultdict(float)
        for s, v in p.items():
            for z, w in index[s]:
                wert[z] += v * w
        liste, benannt = [], {(name(k), k[4])}
        for z, a in sorted(wert.items(), key=lambda x: (-x[1], x[0])):
            if a < MINDEST_AEHNLICHKEIT or len(liste) == HOECHSTENS_VERWANDTE:
                break
            # Gleiche Tätigkeit ist kein Wechsel, gleiche ESCO-Zuordnung kein Vergleich.
            if z[:4] == k[:4] or (PFLEGE.match(z) and PFLEGE.match(k)):
                continue
            # Leitung setzt Erfahrung im Feld voraus: nur innerhalb derselben Berufshauptgruppe.
            if re.match("Aufsicht: |Führungskraft: ", name(z)) and z[:2] != k[:2]:
                continue
            if set(zuordnung[z][0]) == set(zuordnung[k][0]) or (name(z), z[4]) in benannt:
                continue
            q, kern = profil[z]
            # Gezeigt wird zuerst, was für beide Berufe zentral ist, dann was besonders kennzeichnend ist.
            gemeinsam = sorted(
                (s for s in q if s in p),
                key=lambda s: (-round(kern.get(s, 0) * kern_k.get(s, 0), 2), -p[s] * q[s], s),
            )
            neu = sorted((s for s in kern if s not in p), key=lambda s: (-round(kern[s], 2), -q[s], s))
            if len(gemeinsam) >= 3:
                benannt.add((name(z), z[4]))
                liste.append((z, round(a, 3), gemeinsam[:6], neu[:5]))
        ergebnis[k] = liste
    return ergebnis


def anzeigename(lang):
    """„Berufe in der technischen Informatik - hoch komplexe Tätigkeiten“ -> „Technische Informatik“."""
    t = re.sub(r" ?[-–] ?(Helfer|fachlich|komplex|hoch komplex).*$", "", lang)
    t = re.sub(r"\((ohne Spezialisierung|sonstige spezifische Tätigkeitsangabe)\)", "", t)
    t = re.sub(r"^Aufsichtskräfte - ", "Aufsicht: ", t)
    t = re.sub(r"^Führungskräfte - ", "Führungskraft: ", t)
    if m := re.match(r"(?:Technische |Kaufmännische )?Berufe (in der|im|in|für|der|des|auf)(?: dem| den| die| das)? ", t):
        t = t[m.end() :]
        endung = "e" if m.group(1) in ("in der", "der") else "er" if re.search(r"betrieb\b", t, re.I) else "es"
        # Gebeugte Adjektive am Anfang (im Original klein geschrieben) in die Grundform bringen.
        worte = t.split(" ")
        for i, wort in enumerate(worte):
            if wort[0].isupper():
                break
            if wort.endswith("en"):
                worte[i] = wort[:-2] + endung
        t = " ".join(worte)
    t = re.sub(r"\s+", " ", t).strip()
    return t[0].upper() + t[1:]


def beispiele(k, titel_je_beruf, esco, zuordnung):
    """Bis zu drei geläufige Titel: erst solche, die auch ESCO kennt, dann die kürzesten."""
    bekannt = {grundform(n) for i in zuordnung.get(k, ([], 0))[0] for n in [esco[i]["name"], *esco[i]["auch"]]}
    alle = [t for t in titel_je_beruf.get(k, []) if "(" not in t]
    alle.sort(key=lambda t: (grundform(t) not in bekannt, len(t), t))
    gewaehlt = []
    for t in alle:
        if not any(grundform(t) in grundform(g) or grundform(g) in grundform(t) for g in gewaehlt):
            gewaehlt.append(t)
        if len(gewaehlt) == 3:
            break
    return gewaehlt


# ---------- Zusammenbau ----------


def baue(geladen, ilo, esco, reglementiert, abruf):
    lang = lies_systematik(geladen["systematik"])
    titel = lies_titel(geladen["titel"])
    isco = lies_umsteiger(geladen["umsteiger"])
    lohn, stand_lohn = lies_verdienste(geladen["verdienste"])
    markt, stand_markt = lies_arbeitsmarkt(geladen["arbeitsmarkt"])
    eng_bund, eng_land, eng_anzahl, stand_eng = lies_engpass(geladen["engpass"])
    kreise, felder, entgelt, stand_entgelt = lies_entgelt(geladen["entgelt"])
    wechsel, stand_wechsel = lies_wechsel(geladen["wechsel"])

    titel_je_beruf = defaultdict(list)
    for t, k in titel:
        titel_je_beruf[k].append(t)
    gattungen = [k for k in lang if len(k) == 5 and k[0] != "0"]
    zuordnung = {k: v for k, v in ordne_esco_zu(isco, titel, esco["berufe"]).items() if k in lang}
    profil = profile(zuordnung, esco["berufe"])
    ziele = [
        k
        for k in gattungen
        if k in profil
        and zuordnung[k][1] > 0
        and k[4] in "234"
        and lohn.get(k) is not None
        and (markt.get(k, [0, 0, 0])[2] or 0) >= MINDEST_STELLENZUGANG
    ]
    paare = verwandte({k: profil[k] for k in gattungen if k in profil}, zuordnung, ziele, lambda k: anzeigename(lang[k]))

    berufe = {}
    for k in gattungen:
        ki = next((ilo["werte"][c] for c in isco.get(k, [])[:1] if c in ilo["werte"]), None)
        b = {"n": anzeigename(lang[k]), "t": beispiele(k, titel_je_beruf, esco["berufe"], zuordnung)}
        if lohn.get(k) is not None:
            b["w"] = round(lohn[k])
        if ki:
            b["ki"] = [KI_STUFEN.index(ki[0]), ki[1]]
        if k in eng_bund:
            b["e"] = eng_bund[k]
        if k in markt:
            b["a"], b["s"] = markt[k][0], markt[k][1]
        if k in zuordnung and zuordnung[k][1] == 0:
            b["g"] = 1  # nur grob zugeordnet
        if geschuetzt := next((t for t in reglementiert if t in titel_je_beruf[k]), None):
            b["r"] = geschuetzt
        berufe[k] = b

    namen, nummer = [], {}
    esco_name = {s: n for b in esco["berufe"] for s, n in b["wichtig"] + b["weitere"]}

    def nr(s):
        if s not in nummer:
            nummer[s] = len(namen)
            namen.append(esco_name[s])
        return nummer[s]

    verwandt = {
        k: [[z, a, [nr(s) for s in gemeinsam], [nr(s) for s in neu]] for z, a, gemeinsam, neu in liste]
        for k, liste in paare.items()
    }
    return {
        "berufe": berufe,
        "titel": [[t, k] for t, k in titel if k in berufe],
        "verwandt": {"kompetenzen": namen, "berufe": verwandt},
        "regionen": {
            "laender": LAENDER,
            "kreise": {a: n for a, n in kreise.items() if len(a) == 5},
            # Die Quelle kürzt Namen stark ab, die Systematik schreibt sie aus.
            "felder": {k: anzeigename(lang.get(k, n)) for k, n in felder.items()},
            "entgelt": entgelt,
            "engpass": eng_land,
        },
        "wechsel": {"gruppen": {k: anzeigename(v) for k, v in lang.items() if len(k) == 3}, "von": wechsel},
        "stand": {
            "geprueft": abruf,
            "engpassberufe": eng_anzahl,
            "stand": {
                "verdienste": stand_lohn,
                "arbeitsmarkt": stand_markt,
                "engpass": stand_eng,
                "entgelt": stand_entgelt,
                "wechsel": stand_wechsel,
                "esco": esco["abruf"][:7],
                "ilo": "2025-05",
            },
        },
    }


def main():
    stand = json.loads((CACHE / "stand.json").read_text())
    geladen = {n: CACHE / e["datei"] for n, e in stand.items()}
    ilo = json.loads((QUELLEN / "ilo.json").read_text())
    esco = json.loads(gzip.decompress((QUELLEN / "esco.json.gz").read_bytes()))
    werte = json.loads((WURZEL / "docs" / "werte.json").read_text())
    ergebnis = baue(geladen, ilo, esco, werte["reglementiert"]["titel"], min(e["abruf"] for e in stand.values()))
    ergebnis["stand"]["dateien"] = {n: e["url"] for n, e in stand.items()}
    ZIEL.mkdir(parents=True, exist_ok=True)
    for name, inhalt in ergebnis.items():
        text = json.dumps(inhalt, ensure_ascii=False, separators=(",", ":"))
        (ZIEL / f"{name}.json").write_text(text + "\n")
        print(f"{name}.json: {len(text) // 1024} KB")


if __name__ == "__main__":
    main()
