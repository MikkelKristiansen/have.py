"""Wizards — ny plante i planter.yaml (have ny-plante)."""

import os
import sys
from pathlib import Path

import yaml

from ..config import sti
from ..indlaes import byg_plante_db, plante_id
from ..kontekst import PLANTER_FIL, _config
from ..wikidata import (
    wikidata_hent_foto_metadata,
    wikidata_hent_foto_url,
    wikidata_hent_plantedata,
    wikidata_søg,
)


def opret_plante(plante_dict: dict) -> str:
    """Appender en ny plante til PLANTER_FIL. Returnerer plante_dict['id']."""
    pid = plante_dict["id"]
    eksisterende = byg_plante_db(PLANTER_FIL)
    if pid in eksisterende:
        print(f"❌ plante_id {pid!r} eksisterer allerede i {PLANTER_FIL.name}")
        sys.exit(1)

    # Sørg for at filen ender med newline inden append
    indhold = PLANTER_FIL.read_bytes()
    if indhold and indhold[-1:] != b"\n":
        with open(PLANTER_FIL, "ab") as f:
            f.write(b"\n")

    yaml_blok = yaml.dump(
        [plante_dict],
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
    )
    with open(PLANTER_FIL, "a", encoding="utf-8") as f:
        f.write(yaml_blok)

    return pid, yaml_blok


def ny_plante():
    """Interaktiv wizard til at oprette en ny plante i planter.yaml."""
    import re as _re
    import shutil as _shutil
    import questionary

    db = byg_plante_db(PLANTER_FIL)
    kendte_ids = set(db.keys())

    # ── Trin 0: Wikidata-søgning ───────────────────────────────────────────────
    wikidata_q_id  = None
    wikidata_label = None
    auto_latin     = None
    auto_familie   = None

    søgeterm = (questionary.text("Søg på Wikidata (fx 'spinat', Enter = spring over):").ask() or "").strip()
    if søgeterm:
        try:
            kandidater = wikidata_søg(søgeterm)
            if not kandidater:
                print("⚠️  Ingen resultater fra Wikidata — fortsætter manuelt")
            else:
                wikidata_choices = [questionary.Choice(title="Spring Wikidata over", value=None)]
                wikidata_choices += [
                    questionary.Choice(
                        title=f"{k['id']:12} {k['label']:25} {k['description'][:55]}",
                        value=k,
                    )
                    for k in kandidater
                ]
                valgt = questionary.select("Vælg Wikidata-resultat:", choices=wikidata_choices).ask()
                if valgt:
                    wikidata_q_id  = valgt["id"]
                    wikidata_label = valgt["label"]
                    print(f"  → {wikidata_q_id} valgt — henter plantedata ...")
                    try:
                        pdata = wikidata_hent_plantedata(wikidata_q_id)
                        auto_latin   = pdata.get("latin")
                        auto_familie = pdata.get("familieNavn")
                        if auto_latin:
                            print(f"  Latin:   {auto_latin}")
                        if auto_familie:
                            print(f"  Familie: {auto_familie}")
                    except Exception as e:
                        print(f"  ⚠️  Kunne ikke hente plantedata: {e}")
        except Exception as e:
            print(f"⚠️  Wikidata utilgængeligt ({e}) — fortsætter manuelt")

    print()

    # ── navn ──────────────────────────────────────────────────────────────────
    default_navn = wikidata_label or ""

    def _valider_navn(v):
        if not v.strip() and not default_navn:
            return "navn er påkrævet"
        return True

    navn = (questionary.text(
        "Navn (fx 'Spinat'):",
        default=default_navn,
        validate=_valider_navn,
    ).ask() or default_navn).strip()
    if not navn:
        sys.exit(0)

    # ── sort ──────────────────────────────────────────────────────────────────
    sort = (questionary.text("Sort/Kultivar (fx 'Matador', Enter = ingen):").ask() or "").strip() or None

    # ── id ────────────────────────────────────────────────────────────────────
    id_forslag = plante_id(navn, sort)

    def _valider_pid(v):
        v = v.strip()
        if not v:
            return "id er påkrævet"
        if not _re.match(r"^[a-z0-9-]+$", v):
            return "id må kun indeholde [a-z0-9-]"
        if v in kendte_ids:
            return f"{v!r} eksisterer allerede"
        return True

    pid = (questionary.text(
        "Plante-id:",
        default=id_forslag,
        validate=_valider_pid,
    ).ask() or "").strip()
    if not pid:
        sys.exit(0)

    # ── latin ─────────────────────────────────────────────────────────────────
    def _valider_latin(v):
        v = v.strip()
        if not v:
            return True
        if " " not in v:
            return "latinsk navn skal indeholde mindst ét mellemrum"
        return True

    latin_input = questionary.text(
        "Latin (fx 'Spinacia oleracea', Enter = ingen):",
        default=auto_latin or "",
        validate=_valider_latin,
    ).ask()
    latin = ((latin_input or "").strip() or auto_latin or None)

    # ── familie ───────────────────────────────────────────────────────────────
    # Driver familiebaserede skadedyr-opslag på plante-siden — spørg altid, så
    # feltet ikke kun udfyldes når Wikidata leverer det.
    familie_input = questionary.text(
        "Familie (fx 'Natskygge', Enter = ingen):",
        default=auto_familie or "",
    ).ask()
    familie = ((familie_input or "").strip() or auto_familie or None)

    # ── placering ─────────────────────────────────────────────────────────────
    placering = (questionary.text(
        "Placering (fx 'Sol', 'Halvskygge'):",
        validate=lambda v: bool(v.strip()) or "placering er påkrævet",
    ).ask() or "").strip()

    # ── farve ─────────────────────────────────────────────────────────────────
    # ── farve ─────────────────────────────────────────────────────────────────
    _FARVEFORSLAG = [
        ("#2d5a27", "Mørkegrøn     — kål, spinat, persille"),
        ("#4a7c59", "Grøn          — salat, ærter, bønner"),
        ("#8bc34a", "Lysegrøn      — agurk, courgette"),
        ("#374720", "Olivengrøn    — rosmarin, timian"),
        ("#ff6f00", "Orange        — gulerod, græskar"),
        ("#e53935", "Rød           — tomat, jordbær, rød peber"),
        ("#c2185b", "Mørkerød      — rødbede, rødkål"),
        ("#f9a825", "Gul           — gul peber, majskolbe"),
        ("#6d4c41", "Brun          — kartoffel, jordskokke"),
        ("#7b1fa2", "Lilla         — aubergine, lilla basilikum"),
        ("#ffffff", "Hvid          — blomkål, fennikel, hvidløg"),
    ]

    def _swatch(hex_kode):
        r, g, b = int(hex_kode[1:3], 16), int(hex_kode[3:5], 16), int(hex_kode[5:7], 16)
        return f"\033[48;2;{r};{g};{b}m   \033[0m"

    farve_valg = questionary.select(
        "Farve:",
        choices=[
            questionary.Choice(
                title=[("bg:" + h, "   "), ("", f"  {h}  {label}")],
                value=h,
            )
            for h, label in _FARVEFORSLAG
        ] + [questionary.Choice(title="Indtast selv …", value="__manuel__")],
    ).ask()

    if farve_valg == "__manuel__":
        farve = (questionary.text(
            "Farve hex (fx '#374720'):",
            validate=lambda v: bool(_re.match(r"^#[0-9a-fA-F]{6}$", v)) or f"ugyldig hex-farve: {v!r}",
        ).ask() or "").strip()
    else:
        farve = farve_valg

    # ── afstand / rækkeafstand ────────────────────────────────────────────────
    def _valider_afstand(v):
        v = v.strip()
        if not v:
            return True
        if _re.match(r"^\d+(-\d+)?$", v):
            return True
        return f"ugyldigt format: {v!r}"

    afstand = (questionary.text(
        "Planteafstand cm (fx '30' eller '12-15', Enter = ingen):",
        validate=_valider_afstand,
    ).ask() or "").strip() or None

    rækkeafstand = (questionary.text(
        "Rækkeafstand cm (fx '25-30', Enter = ingen):",
        validate=_valider_afstand,
    ).ask() or "").strip() or None

    # ── sådybde ───────────────────────────────────────────────────────────────
    def _valider_sådybde(v):
        v = v.strip()
        if not v:
            return True
        try:
            n = int(v)
            if n > 0:
                return True
            return "sådybde skal være et positivt heltal"
        except ValueError:
            return f"ugyldigt heltal: {v!r}"

    sådybde_str = (questionary.text(
        "Sådybde cm (fx '1', Enter = ingen):",
        validate=_valider_sådybde,
    ).ask() or "").strip()
    sådybde = int(sådybde_str) if sådybde_str else None

    # ── høst_fra / høst_til ───────────────────────────────────────────────────
    def _valider_måned(v):
        v = v.strip()
        if not v:
            return True
        try:
            m = int(v)
            if 1 <= m <= 12:
                return True
            return "skal være 1–12"
        except ValueError:
            return f"ugyldigt heltal: {v!r}"

    def spørg_måned(prompt, default: int | None = None):
        default_str = str(default) if default else ""
        suffix = f"1-12, Enter = {default}" if default else "1-12, Enter = ingen"
        val = (questionary.text(f"{prompt} ({suffix}):", default=default_str, validate=_valider_måned).ask() or "").strip()
        return int(val) if val else None

    while True:
        høst_fra = spørg_måned("Høst fra måned", default=7)
        høst_til = spørg_måned("Høst til måned", default=9)
        if høst_fra and høst_til and høst_fra > høst_til:
            if høst_fra > 6 and høst_til < 6:
                print(f"  (wrap-around antaget: {høst_fra}–{høst_til}, fx oktober–marts)")
            else:
                print(f"⚠️  høst_fra={høst_fra} > høst_til={høst_til} — er det korrekt?")
                if not questionary.confirm("Fortsæt alligevel?", default=False).ask():
                    continue
        break

    # ── indendørs / udplantning / direkte ─────────────────────────────────────
    indendørs   = spørg_måned("Forspiring indendørs måned", default=3)
    udplantning = spørg_måned("Udplantning måned", default=5)
    direkte     = spørg_måned("Direkte såning måned", default=4)

    # ── noter ─────────────────────────────────────────────────────────────────
    noter = (questionary.text("Noter (Enter = ingen):").ask() or "").strip() or None

    # ── pasning ───────────────────────────────────────────────────────────────
    pasning = (questionary.text("Pasning (Enter = ingen):").ask() or "").strip() or None

    # ── skadedyr (plantespecifikke) ───────────────────────────────────────────
    # Familie-baserede skadedyr arves automatisk via 'familie'; her vælges kun
    # eventuelle plantespecifikke skadedyr ud over familien.
    skadedyr_ids = []
    from ..indlaes import load_skadedyr
    sk_db = load_skadedyr()
    if sk_db and questionary.confirm(
        "Tilføj plantespecifikke skadedyr? (familie-skadedyr kommer automatisk)",
        default=False,
    ).ask():
        skadedyr_ids = questionary.checkbox(
            "Vælg skadedyr:",
            choices=[questionary.Choice(title=f"{s.get('navn', sid)} [{sid}]", value=sid)
                     for sid, s in sk_db.items()],
        ).ask() or []

    # ── foto ──────────────────────────────────────────────────────────────────
    foto = None

    if wikidata_q_id:
        try:
            p18_url = wikidata_hent_foto_url(wikidata_q_id)
            if p18_url:
                foto_meta = wikidata_hent_foto_metadata(p18_url)
                ext = Path(p18_url.rsplit("/", 1)[-1]).suffix.lower() or ".jpg"
                fil_forslag = f"{pid}{ext}"
                print(f"\n  Foto fundet på Wikidata (P18):")
                print(f"    Fil:       {fil_forslag}")
                print(f"    Kilde:     {foto_meta.get('url') or p18_url}")
                print(f"    Licens:    {foto_meta.get('licens') or '?'}")
                print(f"    Forfatter: {foto_meta.get('forfatter') or '?'}")
                if questionary.confirm("  Download og gem?", default=True).ask():
                    import urllib.request as _ur, shutil as _sh
                    fotos_mappe = sti(_config, "fotos") / "planter"
                    fotos_mappe.mkdir(exist_ok=True)
                    dest = fotos_mappe / fil_forslag
                    req = _ur.Request(p18_url, headers={"User-Agent": "have.py/1.0"})
                    with _ur.urlopen(req, timeout=15) as r:
                        with open(dest, "wb") as f:
                            _sh.copyfileobj(r, f)
                    print(f"  💾 Gemt: {dest.name}")
                    foto = {"fil": dest.name}
                    if foto_meta.get("url"):
                        foto["kilde"] = foto_meta["url"]
                    if foto_meta.get("licens"):
                        foto["licens"] = foto_meta["licens"]
                    if foto_meta.get("forfatter"):
                        foto["forfatter"] = foto_meta["forfatter"]
        except Exception as e:
            print(f"  ⚠️  Kunne ikke hente P18-foto: {e}")

    if foto is None:
        foto_valg = questionary.select(
            "Foto:",
            choices=[
                questionary.Choice(title="Placeholder (sættes ind nu, rettes senere)", value="1"),
                questionary.Choice(title="Eget foto", value="2"),
                questionary.Choice(title="Fra nettet (Wikimedia el.lign.)", value="3"),
            ],
        ).ask()

        if foto_valg == "1":
            foto = {"fil": "placeholder.jpg", "licens": "placeholder", "forfatter": "-"}
        elif foto_valg == "2":
            fil = (questionary.text(
                "Filnavn (fx 'spinat.jpg'):",
                validate=lambda v: bool(v.strip()) or "filnavn er påkrævet",
            ).ask() or "").strip()
            default_forfatter = os.getenv("USER", "")
            forfatter = (questionary.text("Forfatter:", default=default_forfatter).ask() or default_forfatter).strip()
            foto = {"fil": fil, "licens": "eget værk", "forfatter": forfatter}
        elif foto_valg == "3":
            fil = (questionary.text(
                "Filnavn (fx 'spinat.jpg'):",
                validate=lambda v: bool(v.strip()) or "filnavn er påkrævet",
            ).ask() or "").strip()
            kilde = (questionary.text(
                "Kilde-URL:",
                validate=lambda v: bool(v.strip()) or "kilde er påkrævet",
            ).ask() or "").strip()
            licens = (questionary.text(
                "Licens (fx 'CC BY-SA 4.0'):",
                validate=lambda v: bool(v.strip()) or "licens er påkrævet",
            ).ask() or "").strip()
            forfatter = (questionary.text(
                "Forfatter:",
                validate=lambda v: bool(v.strip()) or "forfatter er påkrævet",
            ).ask() or "").strip()
            foto = {"fil": fil, "kilde": kilde, "licens": licens, "forfatter": forfatter}
        else:
            print(f"❌ Ugyldigt valg: {foto_valg!r}")
            sys.exit(1)

    # ── Byg plante-dict i YAML-feltrækkefølge ─────────────────────────────────
    plante = {"id": pid, "navn": navn}
    if sort:
        plante["sort"] = sort
    if latin:
        plante["latin"] = latin
    if familie:
        plante["familie"] = familie
    if wikidata_q_id:
        plante["wikidata"] = wikidata_q_id
    plante["farve"] = farve
    plante["placering"] = placering
    if afstand:
        plante["afstand"] = int(afstand) if afstand.isdigit() else afstand
    if rækkeafstand:
        plante["rækkeafstand"] = int(rækkeafstand) if rækkeafstand.isdigit() else rækkeafstand
    if sådybde is not None:
        plante["sådybde"] = sådybde
    if indendørs:
        plante["indendørs"] = indendørs
    if udplantning:
        plante["udplantning"] = udplantning
    if direkte:
        plante["direkte"] = direkte
    if høst_fra:
        plante["høst_fra"] = høst_fra
    if høst_til:
        plante["høst_til"] = høst_til
    if noter:
        plante["noter"] = noter
    if pasning:
        plante["pasning"] = pasning
    plante["foto"] = foto
    # Tom nabo-skabelon skrives med, så feltet er synligt i planter.yaml og
    # minder om at udfylde gode/dårlige naboer manuelt senere.
    plante["naboer"] = {"gode": [], "dårlige": []}
    if skadedyr_ids:
        plante["skadedyr_ids"] = skadedyr_ids

    gem_pid, yaml_blok = opret_plante(plante)
    print(f"\n✓ Plante gemt: {gem_pid}")
    print(f"  Fil: {PLANTER_FIL}\n")
    print("─" * 40)
    print(yaml_blok.rstrip())
    print("─" * 40)
    if not familie:
        print("\n  ℹ️  Ingen familie sat — uden den vises familiebaserede skadedyr ikke.")
    print("\n  💡 Husk at udfylde naboer.gode / naboer.dårlige i planter.yaml.")
    print("\n  Redigér planter.yaml direkte for at justere værdierne.")
    print("  Kør 'have' for at opdatere sitet, eller 'have check' for at validere.")
