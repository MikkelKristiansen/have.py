"""Wizards — planterne i et bed: plant, ret og riv op."""

import os
import sys

from ..indlaes import byg_plante_db
from ..kontekst import DATA_MAPPE, MÅNEDER, PLANTER_FIL
from ..soeg import _plante_label, _søg_planter


def plant_en_plante():
    """Interaktiv wizard til at plante en plante i et eksisterende bed."""
    import io
    import questionary
    from ruamel.yaml import YAML as RuamelYAML
    from ruamel.yaml.comments import CommentedSeq, CommentedMap

    ry = RuamelYAML()
    ry.preserve_quotes  = True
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

    valgt_fil = questionary.select(
        "Hvilket område vil du plante i?",
        choices=fil_valg,
    ).ask()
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
        optaget = sum(z.get("bredde", 0) for z in bed.get("zoner", []))
        ledig_pct = round((1.0 - optaget) * 100)
        bed_valg.append(questionary.Choice(
            title=f"{bnavn}  [{bcm}×{dcm} cm — {ledig_pct}% ledig]",
            value=bid,
        ))

    valgt_bed_id = questionary.select(
        "Hvilket bed vil du plante i?",
        choices=bed_valg,
    ).ask()
    if not valgt_bed_id:
        sys.exit(0)

    valgt_bed  = next(b for b in bede if b.get("id") == valgt_bed_id)
    optaget    = sum(z.get("bredde", 0) for z in valgt_bed.get("zoner", []))
    ledig      = round(1.0 - optaget, 4)

    # ── 3. Vælg plante ────────────────────────────────────────────────────────
    if not plante_db:
        print(f"❌ Ingen planter fundet i {PLANTER_FIL}")
        sys.exit(1)

    valgt_plante = None
    print()
    while valgt_plante is None:
        søg = questionary.text("Søg efter plante (navn, sort eller id):").ask()
        if søg is None:
            sys.exit(0)
        hits = _søg_planter(søg, plante_db)
        if not hits:
            print(f"  Ingen planter matcher '{søg}'. Prøv igen.")
            continue
        if len(hits) == 1:
            valgt_plante = hits[0]
        else:
            labels = [_plante_label(p) for p in hits]
            valgt_label = questionary.select("Vælg plante:", choices=labels).ask()
            if not valgt_label:
                sys.exit(0)
            valgt_plante = hits[labels.index(valgt_label)]

    zone_navn = valgt_plante.get("sort") or valgt_plante.get("navn", "")

    def _valider_måned(v):
        try:
            m = int(v)
        except ValueError:
            return "Indtast et tal fra 1 til 12"
        if m < 1 or m > 12:
            return "Måneden skal være mellem 1 og 12"
        return True

    # ── 4. Efterafgrøde? ──────────────────────────────────────────────────────
    # Udled forslag til fra/til fra planter.yaml-kalenderdata
    _fra_forslag = valgt_plante.get("udplantning") or valgt_plante.get("direkte") or valgt_plante.get("indendørs")
    _til_forslag = valgt_plante.get("høst_til") or valgt_plante.get("høst_fra")

    er_efterafgrøde = questionary.confirm(
        "Er dette en efterafgrøde med en bestemt periode (fra/til måneder)?",
        default=False,
    ).ask()
    if er_efterafgrøde is None:
        sys.exit(0)

    fra_måned = None
    til_måned = None
    afløser_zone_idx = None
    eksisterende_zoner = valgt_bed.get("zoner", []) or []

    if er_efterafgrøde:
        fra_kwargs = {"default": str(_fra_forslag)} if _fra_forslag else {}
        fra_str = questionary.text(
            f"Fra hvilken måned plantes {zone_navn}? (1–12):",
            validate=_valider_måned,
            **fra_kwargs,
        ).ask()
        if fra_str is None:
            sys.exit(0)
        fra_måned = int(fra_str)

        til_kwargs = {"default": str(_til_forslag)} if _til_forslag else {}
        til_str = questionary.text(
            f"Til hvilken måned er {zone_navn} i jorden? (1–12):",
            validate=_valider_måned,
            **til_kwargs,
        ).ask()
        if til_str is None:
            sys.exit(0)
        til_måned = int(til_str)

        if eksisterende_zoner:
            afløser = questionary.confirm(
                "Afløser den en eksisterende zone i dette bed?",
                default=True,
            ).ask()
            if afløser is None:
                sys.exit(0)

            if afløser:
                zone_valg = []
                for i, z in enumerate(eksisterende_zoner):
                    znavn = z.get("navn", f"Zone {i+1}")
                    if "plante_id" in z:
                        p = plante_db.get(z["plante_id"], {})
                        pnavn = p.get("sort") or p.get("navn", z["plante_id"])
                        label = f"{znavn}  [{pnavn}]"
                    elif "afgrøder" in z:
                        navne = []
                        for a in z.get("afgrøder", []):
                            p = plante_db.get(a.get("plante_id", ""), {})
                            navne.append(p.get("sort") or p.get("navn", a.get("plante_id", "?")))
                        label = f"{znavn}  [{' → '.join(navne)}]"
                    else:
                        label = znavn
                    zone_valg.append(questionary.Choice(title=label, value=i))

                afløser_zone_idx = questionary.select(
                    "Hvilken zone afløser den?",
                    choices=zone_valg,
                ).ask()
                if afløser_zone_idx is None:
                    sys.exit(0)

    # ── 5. Bredde (kun ny zone) ───────────────────────────────────────────────
    zone_bredde = None
    if afløser_zone_idx is None:
        def _valider_bredde(v):
            try:
                f = float(v.replace(",", "."))
            except ValueError:
                return "Indtast et tal, fx 0.25"
            if f <= 0 or f > 1.0:
                return "Bredden skal være et tal mellem 0 og 1"
            return True

        bredde_hint = (f"ledig: {ledig:.2f} ({ledig*100:.0f}%)"
                       if ledig > 0 else "bedet er fuldt optaget")
        bredde_str = questionary.text(
            f"Bredde 0–1  [{bredde_hint}]:",
            validate=_valider_bredde,
        ).ask()
        if bredde_str is None:
            sys.exit(0)
        zone_bredde = round(float(bredde_str.replace(",", ".")), 4)

        if zone_bredde > ledig + 0.001:
            ny_total = round(optaget + zone_bredde, 4)
            ok = questionary.confirm(
                f"⚠️  Zonen ({zone_bredde}) overstiger den ledige plads ({ledig:.2f}). "
                f"Total bliver {ny_total}. Vil du fortsætte?",
                default=False,
            ).ask()
            if not ok:
                sys.exit(0)

    # ── 6. Byg zone eller modificér eksisterende ─────────────────────────────
    ny_zone = None

    if afløser_zone_idx is not None:
        eks_zone = eksisterende_zoner[afløser_zone_idx]

        if "plante_id" in eks_zone:
            eks_pid   = eks_zone["plante_id"]
            eks_p     = plante_db.get(eks_pid, {})
            eks_navn  = eks_p.get("sort") or eks_p.get("navn", eks_pid)

            _eks_fra_forslag = eks_p.get("udplantning") or eks_p.get("direkte") or eks_p.get("indendørs")
            _eks_til_forslag = eks_p.get("høst_til") or eks_p.get("høst_fra")
            print(f"\nFor at konvertere til sædskifte skal vi vide perioden for '{eks_navn}'.")
            eks_fra_str = questionary.text(
                f"Fra hvilken måned er '{eks_navn}' i jorden? (1–12):",
                validate=_valider_måned,
                **( {"default": str(_eks_fra_forslag)} if _eks_fra_forslag else {} ),
            ).ask()
            if eks_fra_str is None:
                sys.exit(0)
            eks_til_str = questionary.text(
                f"Til hvilken måned er '{eks_navn}' i jorden? (1–12):",
                validate=_valider_måned,
                **( {"default": str(_eks_til_forslag)} if _eks_til_forslag else {} ),
            ).ask()
            if eks_til_str is None:
                sys.exit(0)

            a1 = CommentedMap()
            a1["plante_id"] = eks_pid
            a1["fra"]       = int(eks_fra_str)
            a1["til"]       = int(eks_til_str)
            a2 = CommentedMap()
            a2["plante_id"] = valgt_plante["id"]
            a2["fra"]       = fra_måned
            a2["til"]       = til_måned
            ny_afgrøder = CommentedSeq()
            ny_afgrøder.extend([a1, a2])

            del eks_zone["plante_id"]
            if "antal" in eks_zone:
                del eks_zone["antal"]
            eks_zone["afgrøder"] = ny_afgrøder
            old_navn = eks_zone.get("navn", eks_navn)
            eks_zone["navn"] = f"{old_navn} → {zone_navn}"

        else:
            ny_afgrøde = CommentedMap()
            ny_afgrøde["plante_id"] = valgt_plante["id"]
            ny_afgrøde["fra"]       = fra_måned
            ny_afgrøde["til"]       = til_måned
            eks_zone["afgrøder"].append(ny_afgrøde)
            eks_zone["navn"] = f"{eks_zone.get('navn', '')} → {zone_navn}"

        preview_obj = eks_zone
        bekræft_tekst = (
            f"Tilføj '{zone_navn}' ({MÅNEDER[fra_måned-1]}–{MÅNEDER[til_måned-1]}) "
            f"til zone '{eks_zone.get('navn', '?')}' i bed '{valgt_bed.get('navn', valgt_bed_id)}'?"
        )
    else:
        ny_zone = CommentedMap()
        ny_zone["navn"]   = zone_navn
        ny_zone["bredde"] = zone_bredde

        if er_efterafgrøde:
            a = CommentedMap()
            a["plante_id"] = valgt_plante["id"]
            a["fra"]       = fra_måned
            a["til"]       = til_måned
            ny_afgrøder = CommentedSeq()
            ny_afgrøder.append(a)
            ny_zone["afgrøder"] = ny_afgrøder
            periode = f" ({MÅNEDER[fra_måned-1]}–{MÅNEDER[til_måned-1]})"
        else:
            ny_zone["plante_id"] = valgt_plante["id"]
            periode = ""

        preview_obj   = ny_zone
        bekræft_tekst = (
            f"Plant '{zone_navn}'{periode} i bed '{valgt_bed.get('navn', valgt_bed_id)}'?"
        )

    # ── 7. Preview og bekræft ─────────────────────────────────────────────────
    buf = io.StringIO()
    ry.dump({"__z__": preview_obj}, buf)
    zone_lines = [
        (l[2:] if l.startswith("  ") else l)
        for l in buf.getvalue().splitlines()
        if not l.startswith("__z__:")
    ]
    print("\n── YAML-preview ──────────────────────────────────────────")
    print("\n".join(zone_lines))
    print("──────────────────────────────────────────────────────────\n")

    ok = questionary.confirm(bekræft_tekst, default=True).ask()
    if not ok:
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 8. Skriv til YAML-fil ─────────────────────────────────────────────────
    if ny_zone is not None:
        for bed in zone_data["bede"]:
            if bed.get("id") == valgt_bed_id:
                if "zoner" not in bed or bed["zoner"] is None:
                    bed["zoner"] = CommentedSeq()
                bed["zoner"].append(ny_zone)
                break

    with open(DATA_MAPPE / valgt_fil, "w", encoding="utf-8") as fh:
        ry.dump(zone_data, fh)

    if afløser_zone_idx is not None:
        print(f"✅ '{zone_navn}' ({valgt_plante['id']}) tilføjet som efterafgrøde i "
              f"'{valgt_bed.get('navn', valgt_bed_id)}'")
    else:
        print(f"✅ '{zone_navn}' ({valgt_plante['id']}) plantet i "
              f"'{valgt_bed.get('navn', valgt_bed_id)}'")
    print("   Kør 'have build' for at opdatere sitet.")


def riv_en_plante_op():
    """Interaktiv wizard til at fjerne en zone fra et eksisterende bed."""
    import io
    import questionary
    from ruamel.yaml import YAML as RuamelYAML

    ry = RuamelYAML()
    ry.preserve_quotes  = True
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

    valgt_fil = questionary.select(
        "Hvilket område vil du rive op i?",
        choices=fil_valg,
    ).ask()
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
        antal = len(bed.get("zoner") or [])
        bed_valg.append(questionary.Choice(
            title=f"{bnavn}  [{antal} zone{'r' if antal != 1 else ''}]",
            value=bid,
        ))

    valgt_bed_id = questionary.select(
        "Hvilket bed vil du rive op i?",
        choices=bed_valg,
    ).ask()
    if not valgt_bed_id:
        sys.exit(0)

    valgt_bed = next(b for b in bede if b.get("id") == valgt_bed_id)
    zoner = valgt_bed.get("zoner") or []
    if not zoner:
        print(f"❌ Bedet '{valgt_bed.get('navn', valgt_bed_id)}' har ingen zoner.")
        sys.exit(1)

    # ── 3. Vælg zone ──────────────────────────────────────────────────────────
    def _zone_label(z):
        zone_navn = z.get("navn", "?")
        pid = z.get("plante_id")
        if pid:
            p = plante_db.get(pid, {})
            plante_navn = p.get("sort") or p.get("navn") or pid
            return f"{zone_navn}  ({plante_navn})"
        if z.get("afgrøder"):
            navne = []
            for a in z.get("afgrøder", []):
                p = plante_db.get(a.get("plante_id", ""), {})
                navne.append(p.get("sort") or p.get("navn", a.get("plante_id", "?")))
            return f"{zone_navn}  ({' → '.join(navne)})"
        return zone_navn

    zone_valg = [
        questionary.Choice(title=_zone_label(z), value=i)
        for i, z in enumerate(zoner)
    ]

    valgt_idx = questionary.select(
        "Hvilken zone vil du rive op?",
        choices=zone_valg,
    ).ask()
    if valgt_idx is None:
        sys.exit(0)

    valgt_zone = zoner[valgt_idx]

    # ── 4. Enkelt afgrøde eller hele zonen? (kun ved sædskifte) ──────────────
    afgrøder = valgt_zone.get("afgrøder") or []
    fjern_afgrøde_idx = None

    if afgrøder:
        fjern_hvad = questionary.select(
            "Zonen er et sædskifte. Hvad vil du fjerne?",
            choices=[
                questionary.Choice(title="Kun én bestemt afgrøde", value="afgrøde"),
                questionary.Choice(title="Hele zonen", value="zone"),
            ],
        ).ask()
        if fjern_hvad is None:
            sys.exit(0)

        if fjern_hvad == "afgrøde":
            afgrøde_valg = []
            for i, a in enumerate(afgrøder):
                pid   = a.get("plante_id", "?")
                p     = plante_db.get(pid, {})
                pnavn = p.get("sort") or p.get("navn", pid)
                fra   = a.get("fra")
                til   = a.get("til")
                if fra and til:
                    label = f"{pnavn}  ({MÅNEDER[fra-1]}–{MÅNEDER[til-1]})"
                else:
                    label = pnavn
                afgrøde_valg.append(questionary.Choice(title=label, value=i))

            fjern_afgrøde_idx = questionary.select(
                "Hvilken afgrøde vil du fjerne?",
                choices=afgrøde_valg,
            ).ask()
            if fjern_afgrøde_idx is None:
                sys.exit(0)

    # ── 5. Preview og bekræft ─────────────────────────────────────────────────
    if fjern_afgrøde_idx is not None:
        preview_obj   = afgrøder[fjern_afgrøde_idx]
        overskrift    = "── Fjerner denne afgrøde ────────────────────────────────"
        a             = afgrøder[fjern_afgrøde_idx]
        pid           = a.get("plante_id", "?")
        p             = plante_db.get(pid, {})
        pnavn         = p.get("sort") or p.get("navn", pid)
        fra, til      = a.get("fra"), a.get("til")
        periode       = f" ({MÅNEDER[fra-1]}–{MÅNEDER[til-1]})" if fra and til else ""
        bekræft_tekst = (
            f"Fjern '{pnavn}'{periode} fra zone "
            f"'{valgt_zone.get('navn', '?')}' i bed '{valgt_bed.get('navn', valgt_bed_id)}'?"
        )
    else:
        preview_obj   = valgt_zone
        overskrift    = "── Fjerner denne zone ────────────────────────────────────"
        bekræft_tekst = (
            f"Fjern '{_zone_label(valgt_zone)}' fra bed '{valgt_bed.get('navn', valgt_bed_id)}'?"
        )

    buf = io.StringIO()
    ry.dump({"__z__": preview_obj}, buf)
    zone_lines = [
        (l[2:] if l.startswith("  ") else l)
        for l in buf.getvalue().splitlines()
        if not l.startswith("__z__:")
    ]
    print(f"\n{overskrift}")
    print("\n".join(zone_lines))
    print("──────────────────────────────────────────────────────────\n")

    ok = questionary.confirm(bekræft_tekst, default=False).ask()
    if not ok:
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 6. Skriv til YAML-fil ─────────────────────────────────────────────────
    for bed in zone_data["bede"]:
        if bed.get("id") == valgt_bed_id:
            if fjern_afgrøde_idx is not None:
                resterende = [a for i, a in enumerate(afgrøder) if i != fjern_afgrøde_idx]
                if len(resterende) == 0:
                    bed["zoner"].pop(valgt_idx)
                elif len(resterende) == 1:
                    del valgt_zone["afgrøder"]
                    valgt_zone["plante_id"] = resterende[0]["plante_id"]
                else:
                    valgt_zone["afgrøder"].pop(fjern_afgrøde_idx)
            else:
                bed["zoner"].pop(valgt_idx)
            break

    with open(DATA_MAPPE / valgt_fil, "w", encoding="utf-8") as fh:
        ry.dump(zone_data, fh)

    if fjern_afgrøde_idx is not None:
        print(f"✅ '{pnavn}'{periode} fjernet fra zone '{valgt_zone.get('navn', '?')}' "
              f"i '{valgt_bed.get('navn', valgt_bed_id)}'")
    else:
        print(f"✅ '{_zone_label(valgt_zone)}' fjernet fra '{valgt_bed.get('navn', valgt_bed_id)}'")
    print("   Kør 'have build' for at opdatere sitet.")


def ret_en_plante():
    """Interaktiv wizard til at rette en zone i et eksisterende bed."""
    import io
    import questionary
    from ruamel.yaml import YAML as RuamelYAML

    ry = RuamelYAML()
    ry.preserve_quotes  = True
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
        antal = len(bed.get("zoner") or [])
        bed_valg.append(questionary.Choice(
            title=f"{bnavn}  [{antal} zone{'r' if antal != 1 else ''}]",
            value=bid,
        ))

    valgt_bed_id = questionary.select("Hvilket bed vil du rette i?", choices=bed_valg).ask()
    if not valgt_bed_id:
        sys.exit(0)

    valgt_bed = next(b for b in bede if b.get("id") == valgt_bed_id)
    zoner = valgt_bed.get("zoner") or []
    if not zoner:
        print(f"❌ Bedet '{valgt_bed.get('navn', valgt_bed_id)}' har ingen zoner.")
        sys.exit(1)

    # ── 3. Vælg zone ──────────────────────────────────────────────────────────
    def _zone_label(z):
        znavn = z.get("navn", "?")
        pid   = z.get("plante_id")
        if pid:
            p = plante_db.get(pid, {})
            return f"{znavn}  ({p.get('sort') or p.get('navn') or pid})"
        afg = z.get("afgrøder")
        if afg:
            navne = []
            for a in afg:
                p = plante_db.get(a.get("plante_id", ""), {})
                navne.append(p.get("sort") or p.get("navn", a.get("plante_id", "?")))
            return f"{znavn}  ({' → '.join(navne)})"
        return znavn

    zone_valg = [
        questionary.Choice(title=_zone_label(z), value=i)
        for i, z in enumerate(zoner)
    ]

    valgt_idx = questionary.select("Hvilken zone vil du rette?", choices=zone_valg).ask()
    if valgt_idx is None:
        sys.exit(0)

    valgt_zone = zoner[valgt_idx]

    # ── 4. Indsaml ændringer ──────────────────────────────────────────────────
    def _valider_måned(v):
        try:
            m = int(v)
        except ValueError:
            return "Indtast et tal fra 1 til 12"
        return True if 1 <= m <= 12 else "Måneden skal være mellem 1 og 12"

    def _valider_bredde(v):
        try:
            f = float(v.replace(",", "."))
        except ValueError:
            return "Indtast et tal, fx 0.25"
        return True if 0 < f <= 1.0 else "Bredden skal være et tal mellem 0 og 1"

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

    from ruamel.yaml.comments import CommentedSeq, CommentedMap

    ændr_navn           = None
    ændr_bredde         = None
    ændr_pid            = None   # nyt plante_id (simpel zone, ingen datoer)
    ændr_konverter      = None   # {pid, fra, til} — konvertér simpel → afgrøde-format
    ændr_afgrøde        = None   # {idx, pid, fra, til} — ret én afgrøde i sædskifte

    # Navn
    gammelt_navn = valgt_zone.get("navn", "")
    nyt_navn = (questionary.text("Zone-navn:", default=gammelt_navn).ask() or "").strip()
    if nyt_navn is None:
        sys.exit(0)
    if nyt_navn and nyt_navn != gammelt_navn:
        ændr_navn = nyt_navn

    # Bredde
    gammel_bredde = valgt_zone.get("bredde", "")
    ny_bredde_str = questionary.text(
        "Bredde (0–1):",
        default=str(gammel_bredde),
        validate=_valider_bredde,
    ).ask()
    if ny_bredde_str is None:
        sys.exit(0)
    ny_bredde = round(float(ny_bredde_str.replace(",", ".")), 4)
    if ny_bredde != gammel_bredde:
        ændr_bredde = ny_bredde

    # ── Plante og datoer — simpel zone (plante_id) ───────────────────────────
    if valgt_zone.get("plante_id"):
        eks_p    = plante_db.get(valgt_zone["plante_id"], {})
        eks_navn = eks_p.get("sort") or eks_p.get("navn", valgt_zone["plante_id"])

        # Skift plante?
        ny_pid_til_brug = valgt_zone["plante_id"]
        if questionary.confirm(f"Skift plante (nu: {eks_navn})?", default=False).ask():
            ny_plante = _søg_og_vælg_plante()
            if ny_plante is None:
                sys.exit(0)
            ny_pid_til_brug = ny_plante["id"]
            ændr_pid = ny_pid_til_brug

        # Tilføj periode (fra/til)?
        har_periode = questionary.confirm(
            "Tilføj såtid/planteperiode (fra/til måneder)?",
            default=False,
        ).ask()
        if har_periode is None:
            sys.exit(0)
        if har_periode:
            fra_str = questionary.text(
                f"Fra hvilken måned er planten i jorden? (1–12):",
                validate=_valider_måned,
            ).ask()
            if fra_str is None:
                sys.exit(0)
            til_str = questionary.text(
                f"Til hvilken måned er planten i jorden? (1–12):",
                validate=_valider_måned,
            ).ask()
            if til_str is None:
                sys.exit(0)
            ændr_konverter = {"pid": ny_pid_til_brug, "fra": int(fra_str), "til": int(til_str)}
            ændr_pid = None  # håndteres via ændr_konverter

    # ── Afgrøde og datoer — sædskifte-zone (afgrøder) ───────────────────────
    elif valgt_zone.get("afgrøder"):
        afgrøder = valgt_zone["afgrøder"]

        afgrøde_valg = []
        for i, a in enumerate(afgrøder):
            ap     = plante_db.get(a.get("plante_id", ""), {})
            apnavn = ap.get("sort") or ap.get("navn", a.get("plante_id", "?"))
            fra, til = a.get("fra"), a.get("til")
            label  = f"{apnavn}  ({MÅNEDER[fra-1]}–{MÅNEDER[til-1]})" if fra and til else apnavn
            afgrøde_valg.append(questionary.Choice(title=label, value=i))

        afgrøde_idx = questionary.select(
            "Hvilken afgrøde vil du redigere?", choices=afgrøde_valg
        ).ask()
        if afgrøde_idx is None:
            sys.exit(0)

        afg        = afgrøder[afgrøde_idx]
        eks_ap     = plante_db.get(afg.get("plante_id", ""), {})
        eks_apnavn = eks_ap.get("sort") or eks_ap.get("navn", afg.get("plante_id", "?"))

        ny_apid = afg.get("plante_id")
        if questionary.confirm(f"Skift plante (nu: {eks_apnavn})?", default=False).ask():
            ny_plante = _søg_og_vælg_plante()
            if ny_plante is None:
                sys.exit(0)
            ny_apid = ny_plante["id"]

        fra_str = questionary.text(
            "Fra måned (1–12):",
            default=str(afg.get("fra", "")),
            validate=_valider_måned,
        ).ask()
        if fra_str is None:
            sys.exit(0)
        til_str = questionary.text(
            "Til måned (1–12):",
            default=str(afg.get("til", "")),
            validate=_valider_måned,
        ).ask()
        if til_str is None:
            sys.exit(0)

        ændr_afgrøde = {"idx": afgrøde_idx, "pid": ny_apid,
                        "fra": int(fra_str), "til": int(til_str)}

    # ── 5. Anvend ændringer på in-memory struktur ─────────────────────────────
    if ændr_navn   is not None: valgt_zone["navn"]      = ændr_navn
    if ændr_bredde is not None: valgt_zone["bredde"]    = ændr_bredde

    if ændr_konverter is not None:
        # Konvertér simpel plante_id → afgrøde-format med periode
        a = CommentedMap()
        a["plante_id"] = ændr_konverter["pid"]
        a["fra"]       = ændr_konverter["fra"]
        a["til"]       = ændr_konverter["til"]
        ny_afgrøder = CommentedSeq()
        ny_afgrøder.append(a)
        del valgt_zone["plante_id"]
        if "antal" in valgt_zone:
            del valgt_zone["antal"]
        valgt_zone["afgrøder"] = ny_afgrøder
    elif ændr_pid is not None:
        valgt_zone["plante_id"] = ændr_pid

    if ændr_afgrøde is not None:
        afg = valgt_zone["afgrøder"][ændr_afgrøde["idx"]]
        afg["plante_id"] = ændr_afgrøde["pid"]
        afg["fra"]       = ændr_afgrøde["fra"]
        afg["til"]       = ændr_afgrøde["til"]

    # ── 6. Preview og bekræft ─────────────────────────────────────────────────
    buf = io.StringIO()
    ry.dump({"__z__": valgt_zone}, buf)
    zone_lines = [
        (l[2:] if l.startswith("  ") else l)
        for l in buf.getvalue().splitlines()
        if not l.startswith("__z__:")
    ]
    print("\n── YAML-preview ──────────────────────────────────────────")
    print("\n".join(zone_lines))
    print("──────────────────────────────────────────────────────────\n")

    ok = questionary.confirm(
        f"Gem ændringer til zone '{valgt_zone.get('navn', '?')}' "
        f"i bed '{valgt_bed.get('navn', valgt_bed_id)}'?",
        default=True,
    ).ask()
    if not ok:
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 7. Skriv til YAML-fil ─────────────────────────────────────────────────
    with open(DATA_MAPPE / valgt_fil, "w", encoding="utf-8") as fh:
        ry.dump(zone_data, fh)

    print(f"✅ Zone '{valgt_zone.get('navn', '?')}' opdateret i '{valgt_bed.get('navn', valgt_bed_id)}'")
    print("   Kør 'have build' for at opdatere sitet.")
