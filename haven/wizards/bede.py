"""Wizards — bedene selv: opret et bed, fordel pladsen (have nyt-bed, ret-bed)."""

import os
import sys

from ..indlaes import byg_plante_db
from ..kontekst import DATA_MAPPE
from ..soeg import _plante_label, _søg_planter


def nyt_bed():
    """Interaktiv wizard til at oprette et nyt bed i en eksisterende zone-YAML-fil."""
    import questionary
    from ruamel.yaml import YAML as RuamelYAML

    ry = RuamelYAML()
    ry.preserve_quotes = True
    ry.default_flow_style = False
    ry.width = 120

    plante_db = byg_plante_db()

    # ── 1. Vælg zone-YAML-fil ──────────────────────────────────────────────────
    yaml_filer = sorted(
        f for f in os.listdir(DATA_MAPPE)
        if f.endswith(".yaml") and f not in {"almanak.yaml", "entries.yaml"}
    )
    if not yaml_filer:
        print(f"❌ Ingen zone-YAML-filer fundet i {DATA_MAPPE}/")
        sys.exit(1)

    valgt_fil = questionary.select(
        "Hvilken zone-fil skal bedet tilføjes til?",
        choices=yaml_filer,
    ).ask()
    if not valgt_fil:
        sys.exit(0)

    yaml_sti = DATA_MAPPE / valgt_fil
    with open(yaml_sti, encoding="utf-8") as f:
        zone_data = ry.load(f)

    eksisterende_ids = {b.get("id", "") for b in zone_data.get("bede", [])}

    print(f"\nTilføjer bed til {valgt_fil}\n")

    # ── 2. Stamoplysninger ─────────────────────────────────────────────────────
    while True:
        bed_id = questionary.text("Bed-id (url-venlig streng, fx 'bed-5'):").ask()
        if not bed_id:
            sys.exit(0)
        bed_id = bed_id.strip()
        if bed_id in eksisterende_ids:
            print(f"  ❌ '{bed_id}' findes allerede i {valgt_fil}. Vælg et andet id.")
        else:
            break

    bed_navn = questionary.text("Navn (vises over bedtegningen):").ask()
    if not bed_navn:
        sys.exit(0)

    bredde_str = questionary.text("Bredde i cm:", default="120").ask()
    dybde_str  = questionary.text("Dybde i cm:",  default="80").ask()
    farve      = questionary.text("Baggrundsfarve (hex, fx #d4edda):", default="#d4edda").ask()
    noter      = questionary.text("Noter (kan være tom):").ask()

    try:
        bredde_cm = int(bredde_str or 120)
        dybde_cm  = int(dybde_str  or 80)
    except ValueError:
        print("❌ Bredde og dybde skal være heltal.")
        sys.exit(1)

    # ── 3. Zoner ───────────────────────────────────────────────────────────────
    zoner = []
    print("\nTilføj zoner (tryk Enter uden navn for at afslutte)\n")

    while True:
        zone_navn = questionary.text(f"Zone {len(zoner) + 1} navn (Enter for at stoppe):").ask()
        if not zone_navn:
            if not zoner:
                print("  ❌ Bedet skal have mindst én zone.")
                continue
            break

        zone_bredde_str = questionary.text("  Relativ bredde (fx 0.5):", default="0.5").ask()
        try:
            zone_bredde = float(zone_bredde_str or 0.5)
        except ValueError:
            zone_bredde = 0.5

        zone_type = questionary.select(
            "  Zonetype:",
            choices=["Simpel (én plante_id)", "Sædskifte (afgrøder med måneder)"],
        ).ask()

        if zone_type and zone_type.startswith("Simpel"):
            while True:
                søg = questionary.text("  Søg plante (navn/sort/id):").ask()
                if not søg:
                    print("  ❌ Zone kræver en plante.")
                    continue
                hits = _søg_planter(søg, plante_db)
                if not hits:
                    print(f"  Ingen planter matcher '{søg}'. Prøv igen.")
                    continue
                if len(hits) == 1:
                    valgt_plante = hits[0]
                else:
                    labels = [_plante_label(p) for p in hits]
                    valgt_label = questionary.select("  Vælg plante:", choices=labels).ask()
                    if not valgt_label:
                        continue
                    valgt_plante = hits[labels.index(valgt_label)]
                break

            antal_str = questionary.text("  Antal planter (kan være tom):").ask()
            note_zone = questionary.text("  Kort note (kan være tom):").ask()

            zone = {"navn": zone_navn, "bredde": zone_bredde, "plante_id": valgt_plante["id"]}
            if antal_str and antal_str.strip().isdigit():
                zone["antal"] = int(antal_str.strip())
            if note_zone and note_zone.strip():
                zone["note"] = note_zone.strip()
        else:
            # Sædskifte
            afgrøder = []
            print("  Tilføj afgrøder (Enter uden plante for at afslutte)")
            while True:
                søg = questionary.text(f"    Afgrøde {len(afgrøder) + 1} (Enter for at stoppe):").ask()
                if not søg:
                    if not afgrøder:
                        print("    ❌ Sædskiftezone kræver mindst én afgrøde.")
                        continue
                    break
                hits = _søg_planter(søg, plante_db)
                if not hits:
                    print(f"    Ingen planter matcher '{søg}'. Prøv igen.")
                    continue
                if len(hits) == 1:
                    valgt_plante = hits[0]
                else:
                    labels = [_plante_label(p) for p in hits]
                    valgt_label = questionary.select("    Vælg plante:", choices=labels).ask()
                    if not valgt_label:
                        continue
                    valgt_plante = hits[labels.index(valgt_label)]

                fra_str = questionary.text("    Fra måned (1-12):").ask()
                til_str = questionary.text("    Til måned (1-12):").ask()
                try:
                    fra = int(fra_str or 0)
                    til = int(til_str or 0)
                except ValueError:
                    fra, til = 0, 0

                afgrøder.append({"plante_id": valgt_plante["id"], "fra": fra, "til": til})
                print(f"    ✓ {_plante_label(valgt_plante)} ({fra}–{til})")

            zone = {"navn": zone_navn, "bredde": zone_bredde, "afgrøder": afgrøder}

        zoner.append(zone)
        if 'plante_id' in zone:
            print(f"  ✓ Zone '{zone_navn}' tilføjet ({zone['plante_id']})")
        else:
            print(f"  ✓ Zone '{zone_navn}' tilføjet (sædskifte)")

    # ── 4. Byg bed-dict og vis YAML-preview ────────────────────────────────────
    from ruamel.yaml.comments import CommentedMap, CommentedSeq

    def _cm(**kwargs):
        m = CommentedMap()
        for k, v in kwargs.items():
            if v is not None:
                m[k] = v
        return m

    nyt_bed_data = _cm(
        id=bed_id,
        navn=bed_navn,
        bredde_cm=bredde_cm,
        dybde_cm=dybde_cm,
        farve=farve or "#d4edda",
    )
    if noter and noter.strip():
        nyt_bed_data["noter"] = noter.strip()

    zone_seq = CommentedSeq()
    for z in zoner:
        zm = CommentedMap()
        zm["navn"]   = z["navn"]
        zm["bredde"] = z["bredde"]
        if "plante_id" in z:
            zm["plante_id"] = z["plante_id"]
            if "antal" in z:
                zm["antal"] = z["antal"]
            if "note" in z:
                zm["note"] = z["note"]
        else:
            afg_seq = CommentedSeq()
            for a in z["afgrøder"]:
                am = CommentedMap()
                am["plante_id"] = a["plante_id"]
                am["fra"]       = a["fra"]
                am["til"]       = a["til"]
                afg_seq.append(am)
            zm["afgrøder"] = afg_seq
        zone_seq.append(zm)
    nyt_bed_data["zoner"] = zone_seq

    import io
    buf = io.StringIO()
    ry.dump({"__bed__": [nyt_bed_data]}, buf)
    preview_yaml = buf.getvalue()
    # Strip the wrapper key
    lines = preview_yaml.splitlines()
    bed_lines = [l[2:] if l.startswith("  ") else l for l in lines if not l.startswith("__bed__:")]
    print("\n── YAML-preview ──────────────────────────────────────────")
    print("\n".join(bed_lines))
    print("──────────────────────────────────────────────────────────\n")

    ok = questionary.confirm("Tilføj dette bed til filen?", default=True).ask()
    if not ok:
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 5. Indsæt i YAML-fil ───────────────────────────────────────────────────
    if "bede" not in zone_data or zone_data["bede"] is None:
        zone_data["bede"] = CommentedSeq()
    zone_data["bede"].append(nyt_bed_data)

    with open(yaml_sti, "w", encoding="utf-8") as f:
        ry.dump(zone_data, f)

    print(f"✓ Bed '{bed_id}' tilføjet til {yaml_sti}")
    print("  Kør 'have' for at opdatere sitet.")


def ret_bed():
    """Interaktiv wizard til at omfordele zone-bredder og tilføje nye zoner i et bed."""
    import questionary
    from ruamel.yaml import YAML as RuamelYAML
    from ruamel.yaml.comments import CommentedSeq, CommentedMap

    ry = RuamelYAML()
    ry.preserve_quotes   = True
    ry.default_flow_style = False
    ry.width = 120

    plante_db = byg_plante_db()

    # ── 1. Vælg område ────────────────────────────────────────────────────────
    yaml_filer = sorted(
        f for f in os.listdir(DATA_MAPPE)
        if f.endswith(".yaml") and f not in {"almanak.yaml", "entries.yaml"}
    )
    if not yaml_filer:
        print(f"❌ Ingen zone-YAML-filer fundet i {DATA_MAPPE}/")
        sys.exit(1)

    fil_data: dict = {}
    fil_valg = []
    for fil in yaml_filer:
        with open(DATA_MAPPE / fil, encoding="utf-8") as fh:
            data = ry.load(fh)
        fil_data[fil] = data
        meta = data.get("meta", {}) if isinstance(data, dict) else {}
        titel = meta.get("titel", fil)
        fil_valg.append(questionary.Choice(title=f"{titel}  ({fil})", value=fil))

    valgt_fil = questionary.select("Hvilket område vil du rette i?", choices=fil_valg).ask()
    if not valgt_fil:
        sys.exit(0)

    zone_data = fil_data[valgt_fil]

    # ── 2. Vælg bed ───────────────────────────────────────────────────────────
    bede = zone_data.get("bede", []) if isinstance(zone_data, dict) else []
    if not bede:
        print(f"❌ Ingen bede fundet i {valgt_fil}")
        sys.exit(1)

    bed_valg = []
    for bed in bede:
        bid   = bed.get("id", "?")
        bnavn = bed.get("navn", bid)
        bcm   = bed.get("bredde_cm", "?")
        dcm   = bed.get("dybde_cm",  "?")
        antal = len(bed.get("zoner") or [])
        bed_valg.append(questionary.Choice(
            title=f"{bnavn}  [{bcm}×{dcm} cm — {antal} zone{'r' if antal != 1 else ''}]",
            value=bid,
        ))

    valgt_bed_id = questionary.select("Hvilket bed vil du rette?", choices=bed_valg).ask()
    if not valgt_bed_id:
        sys.exit(0)

    valgt_bed = next(b for b in bede if b.get("id") == valgt_bed_id)
    if "zoner" not in valgt_bed or valgt_bed["zoner"] is None:
        valgt_bed["zoner"] = CommentedSeq()
    zoner = valgt_bed["zoner"]

    # ── 3. Vis nuværende zoner ────────────────────────────────────────────────
    def _zone_info(z, i, mærke=""):
        znavn  = z.get("navn", f"Zone {i+1}")
        bredde = z.get("bredde")
        bredde_txt = f"{bredde:.2f} — {bredde*100:.0f}%" if bredde else "—"
        pid = z.get("plante_id")
        if pid:
            p = plante_db.get(pid, {})
            pnavn = p.get("sort") or p.get("navn") or pid
            return f"  {i+1}. {znavn:<28} ({pnavn})  [{bredde_txt}]{mærke}"
        afg = z.get("afgrøder")
        if afg:
            navne = []
            for a in afg:
                p = plante_db.get(a.get("plante_id", ""), {})
                navne.append(p.get("sort") or p.get("navn", a.get("plante_id", "?")))
            return f"  {i+1}. {znavn:<28} ({' → '.join(navne)})  [{bredde_txt}]{mærke}"
        return f"  {i+1}. {znavn:<28} [{bredde_txt}]{mærke}"

    print(f"\nNuværende zoner i '{valgt_bed.get('navn', valgt_bed_id)}':")
    for i, z in enumerate(zoner):
        print(_zone_info(z, i))
    print()

    # ── 4. Tilføj nye zoner (loop) ────────────────────────────────────────────
    def _søg_og_vælg_plante():
        valgt = None
        while valgt is None:
            søg = questionary.text("Søg efter plante (navn, sort eller id):").ask()
            if søg is None:
                return None
            hits = _søg_planter(søg, plante_db)
            if not hits:
                print(f"  Ingen planter matcher '{søg}'. Prøv igen.")
                continue
            if len(hits) == 1:
                valgt = hits[0]
            else:
                labels = [_plante_label(p) for p in hits]
                valgt_label = questionary.select("Vælg plante:", choices=labels).ask()
                if not valgt_label:
                    return None
                valgt = hits[labels.index(valgt_label)]
        return valgt

    nye_zoner: list = []
    while True:
        tilføj = questionary.confirm("Tilføj en ny zone?", default=False).ask()
        if not tilføj:
            break

        ny_navn = (questionary.text("Navn på ny zone:").ask() or "").strip()
        if not ny_navn:
            sys.exit(0)

        med_plante = questionary.confirm(
            "Tilføj plante nu? (ellers: brug 'have plant-en-plante' bagefter)",
            default=True,
        ).ask()
        if med_plante is None:
            sys.exit(0)

        ny_zone = CommentedMap()
        ny_zone["navn"] = ny_navn

        if med_plante:
            ny_plante = _søg_og_vælg_plante()
            if ny_plante is None:
                sys.exit(0)
            ny_zone["plante_id"] = ny_plante["id"]

        nye_zoner.append(ny_zone)
        print(f"  ✓ '{ny_navn}' tilføjet")

    n_eksisterende = len(zoner)
    alle_zoner     = list(zoner) + nye_zoner
    n              = len(alle_zoner)

    if n == 0:
        print("❌ Ingen zoner at fordele.")
        sys.exit(1)

    # ── 5. Ratio-input ────────────────────────────────────────────────────────
    print(f"\nAlle {n} zoner — angiv nyt ratio:")
    for i, z in enumerate(alle_zoner):
        mærke = "  ← ny" if i >= n_eksisterende else ""
        print(_zone_info(z, i, mærke))

    # Byg forslag ud fra nuværende bredder (afrundet til hele tal)
    eks_bredder = [z.get("bredde", 0) for z in zoner]
    if all(b > 0 for b in eks_bredder):
        eks_sum = sum(eks_bredder)
        forslag_tal = [round(b / eks_sum * 100) for b in eks_bredder]
        forslag_tal += [round(100 / n)] * len(nye_zoner)
    else:
        forslag_tal = [1] * n
    default_ratio = ":".join(str(t) for t in forslag_tal)

    def _valider_ratio(v):
        parts = [p.strip() for p in v.replace(" ", ":").split(":") if p.strip()]
        if len(parts) != n:
            return f"Angiv præcis {n} værdier (én per zone), adskilt af ':'"
        try:
            vals = [float(p.replace(",", ".")) for p in parts]
        except ValueError:
            return "Alle værdier skal være tal"
        if any(val <= 0 for val in vals):
            return "Alle værdier skal være positive"
        return True

    ratio_str = questionary.text(
        f"Ratio (fx '{default_ratio}'):",
        default=default_ratio,
        validate=_valider_ratio,
    ).ask()
    if ratio_str is None:
        sys.exit(0)

    parts  = [p.strip() for p in ratio_str.replace(" ", ":").split(":") if p.strip()]
    vals   = [float(p.replace(",", ".")) for p in parts]
    total  = sum(vals)
    bredder = [round(v / total, 4) for v in vals]
    # Ret afrundingsfejl så summen er præcis 1.0
    rest = round(1.0 - sum(bredder), 4)
    if rest:
        bredder[-1] = round(bredder[-1] + rest, 4)

    # ── 6. Preview ────────────────────────────────────────────────────────────
    print("\n── Ny fordeling ──────────────────────────────────────────")
    for i, z in enumerate(alle_zoner):
        znavn  = z.get("navn", f"Zone {i+1}")
        b      = bredder[i]
        mærke  = "  ← ny" if i >= n_eksisterende else ""
        print(f"  {i+1}. {znavn:<30} {b:.4f}  ({b*100:.1f}%){mærke}")
    print("──────────────────────────────────────────────────────────\n")

    ok = questionary.confirm(
        f"Gem ny fordeling i '{valgt_bed.get('navn', valgt_bed_id)}'?",
        default=True,
    ).ask()
    if not ok:
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 7. Anvend og skriv ────────────────────────────────────────────────────
    for i, z in enumerate(alle_zoner):
        z["bredde"] = bredder[i]
    for z in nye_zoner:
        zoner.append(z)

    with open(DATA_MAPPE / valgt_fil, "w", encoding="utf-8") as fh:
        ry.dump(zone_data, fh)

    print(f"✅ '{valgt_bed.get('navn', valgt_bed_id)}' opdateret")
    if nye_zoner:
        print(f"   {len(nye_zoner)} ny{'e' if len(nye_zoner) > 1 else ''} zone{'r' if len(nye_zoner) > 1 else ''} tilføjet")
