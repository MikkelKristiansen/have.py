"""Wizards — høns: nye høner og observationer (have hons …)."""

import datetime
import os
import sys

import yaml

from ..entries import år_for_dato
from ..hoens import _markér_dyr_inaktiv
from ..indlaes import _dyr_label, _slug, byg_dyr_db
from ..kontekst import DATA_MAPPE, DYR_FIL, HONS_TYPER


def hons_ny_høne():
    """Wizard: tilføj en ny høne til dyr.yaml."""
    import questionary
    import re as _re
    from ruamel.yaml import YAML as RuamelYAML
    from ruamel.yaml.comments import CommentedMap, CommentedSeq

    ry = RuamelYAML()
    ry.preserve_quotes = True
    ry.default_flow_style = False
    ry.width = 120

    navn = questionary.text("Navn (kan være tom):").ask()
    if navn is None:
        sys.exit(0)
    navn = navn.strip()

    race = questionary.text("Race:").ask()
    if not race or not race.strip():
        sys.exit(0)
    race = race.strip()

    farve = questionary.text("Farve/mærke (kan være tom):").ask()
    if farve is None:
        sys.exit(0)
    farve = farve.strip()

    fødsel = questionary.text(
        "Fødselsdato (ISO, fx 2023-04-12 — kan være tom):",
        validate=lambda v: (not v.strip()) or bool(_re.match(r"^\d{4}-\d{2}-\d{2}$", v.strip()))
            or "Format: ÅÅÅÅ-MM-DD",
    ).ask()
    if fødsel is None:
        sys.exit(0)
    fødsel = fødsel.strip()

    noter = questionary.text("Noter (kan være tom):").ask()
    if noter is None:
        sys.exit(0)
    noter = noter.strip()

    # Generér løbenummereret id: slug(race-farve)-N
    db = byg_dyr_db()
    basis = _slug(f"{race}-{farve}") if farve else _slug(race)
    n = 1
    nyt_id = f"{basis}-{n}"
    while nyt_id in db:
        n += 1
        nyt_id = f"{basis}-{n}"

    ny = CommentedMap()
    ny["id"] = nyt_id
    if navn:
        ny["navn"] = navn
    ny["race"] = race
    if farve:
        ny["farve"] = farve
    if fødsel:
        ny["fødselsdato"] = fødsel
    ny["aktiv"] = True
    if noter:
        ny["noter"] = noter

    import io
    buf = io.StringIO()
    ry.dump([ny], buf)
    print("\n── YAML-preview ──────────────────────────────────────────")
    print(buf.getvalue().rstrip())
    print("──────────────────────────────────────────────────────────\n")

    if not questionary.confirm(f"Tilføj '{nyt_id}' til dyr.yaml?", default=True).ask():
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    if os.path.exists(DYR_FIL):
        with open(DYR_FIL, encoding="utf-8") as f:
            data = ry.load(f)
    else:
        data = None
    if isinstance(data, dict):
        if not data.get("dyr"):
            data["dyr"] = CommentedSeq()
        data["dyr"].append(ny)
    else:
        if data is None:
            data = CommentedSeq()
        data.append(ny)

    with open(DYR_FIL, "w", encoding="utf-8") as f:
        ry.dump(data, f)
    print(f"✓ Høne '{nyt_id}' tilføjet til {DYR_FIL}")


def hons_ny_obs(dato: str = None):
    """Wizard: registrér en hønse-observation som YAML-entry i entries/hons/.

    dato: hvis angivet springes dato-spørgsmålet over (bruges når ny_entry allerede har indsamlet det).
    """
    import questionary
    import re as _re
    from ruamel.yaml import YAML as RuamelYAML

    # 1. Type
    valgt_type = questionary.select(
        "Hvilken type observation?",
        choices=[questionary.Choice(title=f"{cfg['ikon']} {cfg['label']}", value=t)
                 for t, cfg in HONS_TYPER.items()],
    ).ask()
    if not valgt_type:
        sys.exit(0)

    # 2. Dato (springes over hvis allerede indsamlet af kalderen)
    if dato is None:
        i_dag = datetime.date.today().isoformat()
        dato = questionary.text(
            "Dato:",
            default=i_dag,
            validate=lambda v: bool(_re.match(r"^\d{4}-\d{2}-\d{2}$", v)) or f"Ugyldigt datoformat: {v!r}",
        ).ask()
        if not dato:
            sys.exit(0)

    db = byg_dyr_db()
    aktive = [d for d in db.values() if d.get("aktiv", True)]

    def vælg_høne(prompt: str, valgfri: bool = False):
        """Autocomplete over aktive høner — vis 'race farve', returnér id."""
        if not aktive:
            if not valgfri:
                print("  ⚠️  Ingen aktive høner i dyr.yaml — feltet springes over.")
            return None
        labels = {f"{_dyr_label(d)} [{d['id']}]": d["id"] for d in aktive}
        valg = questionary.autocomplete(
            prompt,
            choices=list(labels.keys()),
            validate=lambda v: True if (valgfri and not v.strip()) else (v in labels)
                or "Vælg en høne fra listen (Tab for forslag)",
        ).ask()
        if valg is None:
            sys.exit(0)
        return labels.get(valg.strip()) if valg.strip() else None

    def _heltal(v):
        return v.strip().isdigit() or "Skal være et heltal"

    def _tal(v):
        if not v.strip():
            return True
        try:
            float(v.replace(",", "."))
            return True
        except ValueError:
            return "Skal være et tal"

    entry: dict = {"dato": dato, "type": valgt_type}

    if valgt_type == "æglægning":
        antal = questionary.text("Antal æg:", default="0", validate=_heltal).ask()
        if antal is None:
            sys.exit(0)
        entry["æg"] = int(antal)

    elif valgt_type == "ruge-start":
        høne = vælg_høne("Høne (rugende):", valgfri=True)
        if høne:
            entry["høne"] = høne
        antal = questionary.text("Antal æg lagt til rugning:", default="0", validate=_heltal).ask()
        if antal is None:
            sys.exit(0)
        entry["æg_antal"] = int(antal)
        klæk = (datetime.date.fromisoformat(dato) + datetime.timedelta(days=21)).isoformat()
        entry["forventet_klæk"] = klæk
        print(f"\n🐣 Forventet klækning: {klæk}  (sat-dato + 21 dage)\n")

    elif valgt_type == "foderkøb":
        foder = questionary.text("Foder-type (fx pellets):").ask()
        if foder and foder.strip():
            entry["foder_type"] = foder.strip()
        mængde = questionary.text("Mængde i kg:", validate=_tal).ask()
        if mængde is None:
            sys.exit(0)
        if mængde.strip():
            tal = float(mængde.replace(",", "."))
            entry["mængde_kg"] = int(tal) if tal == int(tal) else tal
        pris = questionary.text("Pris i kr:", validate=_tal).ask()
        if pris and pris.strip():
            tal = float(pris.replace(",", "."))
            entry["pris"] = int(tal) if tal == int(tal) else tal
        butik = questionary.text("Butik:").ask()
        if butik and butik.strip():
            entry["butik"] = butik.strip()

    elif valgt_type == "sundhedsobs":
        høne = vælg_høne("Høne (Enter/tom = hele flokken):", valgfri=True)
        if høne:
            entry["høne"] = høne
        obs = questionary.text("Observation:",
                               validate=lambda v: bool(v.strip()) or "Observation er påkrævet").ask()
        if not obs:
            sys.exit(0)
        entry["observation"] = obs.strip()
        handling = questionary.text("Handling (kan være tom):").ask()
        if handling and handling.strip():
            entry["handling"] = handling.strip()

    elif valgt_type == "dødsfald":
        høne = vælg_høne("Høne:", valgfri=False)
        if høne:
            entry["høne"] = høne
        årsag = questionary.text("Årsag (kan være tom):", default="ukendt").ask()
        if årsag and årsag.strip():
            entry["årsag"] = årsag.strip()

    elif valgt_type == "fjerfældning":
        fase = questionary.select("Fase:", choices=["start", "slut"]).ask()
        if not fase:
            sys.exit(0)
        entry["fase"] = fase

    noter = questionary.text("Noter (kan være tom):").ask()
    if noter is None:
        sys.exit(0)
    if noter.strip():
        entry["noter"] = noter.strip()

    # Preview
    ry = RuamelYAML()
    ry.default_flow_style = False
    ry.width = 120
    ry.allow_unicode = True
    import io
    buf = io.StringIO()
    ry.dump(entry, buf)
    print("\n── Entry-preview ─────────────────────────────────────────")
    print(buf.getvalue().rstrip())
    print("──────────────────────────────────────────────────────────\n")

    if not questionary.confirm("Gem denne observation?", default=True).ask():
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # Skriv entry-fil med kollisionshåndtering
    mappe = os.path.join(DATA_MAPPE.parent, str(år_for_dato(dato)), "entries", "hons")
    os.makedirs(mappe, exist_ok=True)
    basis = f"{dato}-{_slug(valgt_type)}"
    sti = os.path.join(mappe, basis + ".yaml")
    n = 2
    while os.path.exists(sti):
        sti = os.path.join(mappe, f"{basis}-{n}.yaml")
        n += 1
    with open(sti, "w", encoding="utf-8") as f:
        ry.dump(entry, f)
    print(f"✓ Observation gemt: {sti}")

    # Ved dødsfald: markér hønen udgået i dyr.yaml
    if valgt_type == "dødsfald" and entry.get("høne"):
        _markér_dyr_inaktiv(entry["høne"])

    print("  Kør 'have build' for at opdatere sitet.")


def _hons_entry_label(data: dict) -> str:
    """Kort beskrivende linje til listet valg af en hønse-entry."""
    t = data.get("type", "?")
    cfg = HONS_TYPER.get(t, {})
    ikon = cfg.get("ikon", "●")
    label = cfg.get("label", t)
    dato = data.get("dato", "?")
    ekstra = ""
    if t == "æglægning":
        ekstra = f" — {data.get('æg', '?')} æg"
    elif t == "ruge-start":
        ekstra = f" — {data.get('æg_antal', '?')} æg til rugning"
    elif t == "foderkøb":
        dele = []
        if "mængde_kg" in data:
            dele.append(f"{data['mængde_kg']} kg")
        if "foder_type" in data:
            dele.append(str(data["foder_type"]))
        if dele:
            ekstra = " — " + " ".join(dele)
    elif t == "sundhedsobs":
        obs = data.get("observation", "")
        if obs:
            ekstra = f" — {obs[:40]}"
    elif t == "dødsfald":
        if data.get("høne"):
            ekstra = f" — {data['høne']}"
    elif t == "fjerfældning":
        if data.get("fase"):
            ekstra = f" — {data['fase']}"
    elif t == "note":
        noter = data.get("noter", "")
        if noter:
            ekstra = f" — {noter[:40]}"
    return f"{dato}  {ikon} {label}{ekstra}"


def _ret_hons_entry():
    """Wizard til at rette i en eksisterende hønse-entry."""
    import io
    import re as _re
    import questionary
    from ruamel.yaml import YAML as RuamelYAML

    # Alle år, nyeste først (filnavnene begynder med datoen)
    filer = sorted(DATA_MAPPE.parent.glob("*/entries/hons/*.yaml"),
                   key=lambda p: p.name, reverse=True)
    if not filer:
        print("Ingen hønse-entries fundet.")
        return

    entries = []
    for entry_sti in filer:
        try:
            with open(entry_sti, encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
            if isinstance(data, dict):
                entries.append((entry_sti, data))
        except Exception:
            pass

    if not entries:
        print("Ingen hønse-entries kunne læses.")
        return

    valg = questionary.select(
        "Vælg entry at rette:",
        choices=[
            questionary.Choice(title=_hons_entry_label(d), value=(p, d))
            for p, d in entries
        ],
    ).ask()
    if valg is None:
        sys.exit(0)

    entry_sti, data = valg
    t = data.get("type", "")

    def _heltal(v):
        return v.strip().isdigit() or "Skal være et heltal"

    def _tal(v):
        if not v.strip():
            return True
        try:
            float(v.replace(",", "."))
            return True
        except ValueError:
            return "Skal være et tal"

    ny = dict(data)

    if t == "æglægning":
        antal = questionary.text(
            "Antal æg:", default=str(ny.get("æg", 0)), validate=_heltal
        ).ask()
        if antal is None:
            sys.exit(0)
        ny["æg"] = int(antal)

    elif t == "ruge-start":
        db = byg_dyr_db()
        aktive = [d for d in db.values() if d.get("aktiv", True)]
        if aktive:
            labels = {f"{_dyr_label(d)} [{d['id']}]": d["id"] for d in aktive}
            nuv_høne = ny.get("høne", "")
            # find nøglen der svarer til nuværende høne-id
            nuv_label = next((k for k, v in labels.items() if v == nuv_høne), "")
            høne_valg = questionary.autocomplete(
                "Høne (rugende, tom = ingen):",
                choices=list(labels.keys()),
                default=nuv_label,
                validate=lambda v: True if not v.strip() else (v in labels)
                    or "Vælg en høne fra listen (Tab for forslag)",
            ).ask()
            if høne_valg is None:
                sys.exit(0)
            stripped = høne_valg.strip()
            if stripped:
                ny["høne"] = labels.get(stripped, stripped)
            else:
                ny.pop("høne", None)

        antal = questionary.text(
            "Antal æg lagt til rugning:",
            default=str(ny.get("æg_antal", 0)),
            validate=_heltal,
        ).ask()
        if antal is None:
            sys.exit(0)
        ny["æg_antal"] = int(antal)

        nuv_klæk = str(ny.get("forventet_klæk", ""))
        klæk = questionary.text(
            "Forventet klæk (YYYY-MM-DD):",
            default=nuv_klæk,
            validate=lambda v: bool(_re.match(r"^\d{4}-\d{2}-\d{2}$", v))
                or "Ugyldigt datoformat",
        ).ask()
        if klæk is None:
            sys.exit(0)
        ny["forventet_klæk"] = klæk

    elif t == "foderkøb":
        foder = questionary.text("Foder-type:", default=ny.get("foder_type", "")).ask()
        if foder is None:
            sys.exit(0)
        if foder.strip():
            ny["foder_type"] = foder.strip()
        else:
            ny.pop("foder_type", None)

        mængde = questionary.text(
            "Mængde i kg:", default=str(ny.get("mængde_kg", "")), validate=_tal
        ).ask()
        if mængde is None:
            sys.exit(0)
        if mængde.strip():
            tal = float(mængde.replace(",", "."))
            ny["mængde_kg"] = int(tal) if tal == int(tal) else tal
        else:
            ny.pop("mængde_kg", None)

        pris = questionary.text(
            "Pris i kr:", default=str(ny.get("pris", "")), validate=_tal
        ).ask()
        if pris is None:
            sys.exit(0)
        if pris.strip():
            tal = float(pris.replace(",", "."))
            ny["pris"] = int(tal) if tal == int(tal) else tal
        else:
            ny.pop("pris", None)

        butik = questionary.text("Butik:", default=ny.get("butik", "")).ask()
        if butik is None:
            sys.exit(0)
        if butik.strip():
            ny["butik"] = butik.strip()
        else:
            ny.pop("butik", None)

    elif t == "sundhedsobs":
        obs = questionary.text(
            "Observation:",
            default=ny.get("observation", ""),
            validate=lambda v: bool(v.strip()) or "Observation er påkrævet",
        ).ask()
        if not obs:
            sys.exit(0)
        ny["observation"] = obs.strip()

        handling = questionary.text("Handling:", default=ny.get("handling", "")).ask()
        if handling is None:
            sys.exit(0)
        if handling.strip():
            ny["handling"] = handling.strip()
        else:
            ny.pop("handling", None)

    elif t == "dødsfald":
        årsag = questionary.text(
            "Årsag:", default=ny.get("årsag", "ukendt")
        ).ask()
        if årsag is None:
            sys.exit(0)
        if årsag.strip():
            ny["årsag"] = årsag.strip()
        else:
            ny.pop("årsag", None)

    elif t == "fjerfældning":
        fase = questionary.select(
            "Fase:",
            choices=["start", "slut"],
            default=ny.get("fase", "start"),
        ).ask()
        if fase is None:
            sys.exit(0)
        ny["fase"] = fase

    # Noter — fælles for alle typer
    noter = questionary.text("Noter:", default=ny.get("noter", "") or "").ask()
    if noter is None:
        sys.exit(0)
    if noter.strip():
        ny["noter"] = noter.strip()
    else:
        ny.pop("noter", None)

    # Preview
    ry = RuamelYAML()
    ry.default_flow_style = False
    ry.width = 120
    ry.allow_unicode = True
    buf = io.StringIO()
    ry.dump(ny, buf)
    print(f"\n── Entry-preview ({entry_sti.name}) ─────────────────────────────")
    print(buf.getvalue().rstrip())
    print("──────────────────────────────────────────────────────────\n")

    if not questionary.confirm("Gem rettelserne?", default=True).ask():
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    with open(entry_sti, "w", encoding="utf-8") as fh:
        ry.dump(ny, fh)
    print(f"✓ Entry opdateret: {entry_sti}")

    from ..byg import generer_alle
    generer_alle()
