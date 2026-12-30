"""Wizards — skriv og ret dagbogsindlæg (have ny-entry, ret-entry)."""

import datetime
import os
import sys
from pathlib import Path

import yaml

from ..entries import opret_entry, år_for_dato
from ..indlaes import _find_yaml_filer, load_yaml
from ..kontekst import AKTIVT_ÅR, DATA_MAPPE, PLANTER_FIL
from .hoens import _ret_hons_entry, hons_ny_obs


def ny_entry():
    """Interaktiv wizard til at oprette en ny dagbogsentry."""
    import re as _re
    import questionary

    i_dag = datetime.date.today().isoformat()
    dato_input = questionary.text(
        "Dato:",
        default=i_dag,
        validate=lambda v: bool(_re.match(r"^\d{4}-\d{2}-\d{2}$", v))
            or f"Ugyldigt datoformat: {v!r} (forventet YYYY-MM-DD)",
    ).ask()
    if dato_input is None:
        sys.exit(0)

    år = år_for_dato(dato_input)
    if år != AKTIVT_ÅR:
        print(f"ℹ️  Indlægget gemmes under {år} (det aktive år er {AKTIVT_ÅR}).")

    yaml_filer = _find_yaml_filer()
    zoner = []  # (html_navn, titel, er_husdyr)
    for yaml_sti in yaml_filer:
        if not os.path.exists(yaml_sti):
            continue
        meta = load_yaml(yaml_sti).get("meta", {})
        html_navn = meta.get("html_navn")
        if html_navn:
            er_husdyr = meta.get("type") == "husdyr"
            zoner.append((html_navn, meta.get("titel", html_navn), er_husdyr))

    zone = questionary.select(
        "Zone:",
        choices=[
            questionary.Choice(title=f"{zone_titel} ({zone_id})", value=zone_id)
            for zone_id, zone_titel, _ in zoner
        ],
    ).ask()
    if zone is None:
        sys.exit(0)

    zone_er_husdyr = next((hd for zid, _, hd in zoner if zid == zone), False)

    if zone_er_husdyr:
        hons_ny_obs(dato=dato_input)
        return
    else:
        plante_data = load_yaml(PLANTER_FIL)
        planter = plante_data if isinstance(plante_data, list) else plante_data.get("planter", [])
        plante_choices = [
            questionary.Choice(title=f"{p.get('navn', '?')} ({p.get('id', '?')})", value=p.get("id"))
            for p in sorted(planter, key=lambda p: p.get("navn", "").lower())
        ]
        valgte_planter = questionary.checkbox(
            "Planter (valgfri — brug mellemrum til at vælge, Enter for at bekræfte):",
            choices=plante_choices,
        ).ask()
        if valgte_planter is None:
            sys.exit(0)
        plante_id = valgte_planter

    tekst = (questionary.text(
        "Tekst:",
        validate=lambda v: bool(v.strip()) or "Tekst er påkrævet",
    ).ask() or "").strip()
    if not tekst:
        sys.exit(1)

    foto_input = (questionary.text("Foto (sti til fil, tast Enter for at springe over):").ask() or "").strip()
    foto_kilde = None
    if foto_input:
        if not os.path.isfile(foto_input):
            print(f"❌ Filen eksisterer ikke: {foto_input!r}")
            sys.exit(1)
        foto_kilde = foto_input

    sti = opret_entry(dato_input, zone, tekst, plante_id, foto_kilde)
    print(f"✓ Entry gemt: {sti}")


def _ret_dagbog_entry():
    """Wizard til at rette i en eksisterende dagbogsentry (.md med YAML-frontmatter)."""
    import questionary

    # Alle år, nyeste først (filnavnene begynder med datoen)
    filer = sorted(DATA_MAPPE.parent.glob("*/entries/sektioner/*.md"),
                   key=lambda p: p.name, reverse=True)
    if not filer:
        print("Ingen dagbogsindlæg fundet.")
        return

    def _parse_md(p: Path):
        tekst = p.read_text(encoding="utf-8")
        dele = tekst.split("---", 2)
        if len(dele) < 3:
            return {}, tekst
        try:
            fm = yaml.safe_load(dele[1]) or {}
        except Exception:
            fm = {}
        return fm, dele[2].lstrip("\n")

    choices = []
    for p in filer:
        fm, krop = _parse_md(p)
        dato = fm.get("dato", "?")
        zone = fm.get("zone", "?")
        preview = krop.strip()[:50].replace("\n", " ")
        choices.append(questionary.Choice(
            title=f"{dato}  {zone} — {preview}",
            value=p,
        ))

    if not choices:
        print("Ingen dagbogsindlæg kunne læses.")
        return

    valgt = questionary.select("Vælg entry at rette:", choices=choices).ask()
    if valgt is None:
        sys.exit(0)

    fm, krop = _parse_md(valgt)

    ny_tekst = questionary.text(
        "Tekst:",
        default=krop.strip(),
        validate=lambda v: bool(v.strip()) or "Tekst er påkrævet",
    ).ask()
    if not ny_tekst:
        sys.exit(0)

    plante_data = load_yaml(PLANTER_FIL)
    planter = plante_data if isinstance(plante_data, list) else plante_data.get("planter", [])
    nuv_ids = fm.get("plante_id") or []
    if isinstance(nuv_ids, str):
        nuv_ids = [nuv_ids]

    plante_choices = [
        questionary.Choice(
            title=f"{p.get('navn', '?')} ({p.get('id', '?')})",
            value=p.get("id"),
            checked=p.get("id") in nuv_ids,
        )
        for p in sorted(planter, key=lambda p: p.get("navn", "").lower())
    ]
    nye_planter = questionary.checkbox(
        "Planter (mellemrum = vælg, Enter = bekræft):",
        choices=plante_choices,
    ).ask()
    if nye_planter is None:
        sys.exit(0)

    ny_fm = dict(fm)
    if not nye_planter:
        ny_fm.pop("plante_id", None)
    elif len(nye_planter) == 1:
        ny_fm["plante_id"] = nye_planter[0]
    else:
        ny_fm["plante_id"] = nye_planter

    # Serialisér frontmatter manuelt for at bevare felternes rækkefølge
    fm_linjer = ["---"]
    for k, v in ny_fm.items():
        if isinstance(v, list):
            fm_linjer.append(f"{k}:")
            for item in v:
                fm_linjer.append(f"  - {item}")
        else:
            fm_linjer.append(f"{k}: {v}")
    fm_linjer.append("---")

    nyt_indhold = "\n".join(fm_linjer) + "\n\n" + ny_tekst.strip() + "\n"

    print(f"\n── Entry-preview ({valgt.name}) ──────────────────────────────────")
    print(nyt_indhold.rstrip())
    print("──────────────────────────────────────────────────────────\n")

    if not questionary.confirm("Gem rettelserne?", default=True).ask():
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    valgt.write_text(nyt_indhold, encoding="utf-8")
    print(f"✓ Entry opdateret: {valgt}")

    from ..byg import generer_alle
    generer_alle()


def ret_entry():
    """Interaktiv wizard til at rette i en eksisterende dagbogs- eller hønse-entry."""
    import questionary

    type_valg = questionary.select(
        "Hvilken type entry vil du rette?",
        choices=[
            questionary.Choice("🐔 Hønseobservation", value="hons"),
            questionary.Choice("📖 Dagbogsentry", value="dagbog"),
        ],
    ).ask()
    if type_valg is None:
        sys.exit(0)

    if type_valg == "hons":
        _ret_hons_entry()
    else:
        _ret_dagbog_entry()
