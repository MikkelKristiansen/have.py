"""Wizards — skift foto på en plante eller høne (have ret-foto)."""

import os
import sys
from pathlib import Path

from ..indlaes import _dyr_label, byg_dyr_db, byg_plante_db
from ..kontekst import DYR_FIL, FOTOS_MAPPE, PLANTER_FIL
from ..soeg import _plante_label, _søg_planter


def ret_foto():
    """Interaktiv wizard: ret foto for en plante (planter.yaml) eller høne (dyr.yaml).

    Kan importere en lokal billedfil (kopieres til fotos/planter/ hhv. fotos/dyr/,
    optimeres til ≤1200px JPEG + thumbnail via optimer_foto) og/eller rette
    foto-metadata (kilde/url/licens/forfatter). Skriver tilbage med ruamel.yaml så
    øvrig struktur og kommentarer bevares.
    """
    import io as _io
    import shutil as _shutil
    import questionary
    from ruamel.yaml import YAML as RuamelYAML
    from ruamel.yaml.comments import CommentedMap

    ry = RuamelYAML()
    ry.preserve_quotes = True
    ry.default_flow_style = False
    ry.width = 120

    # ── 1. Plante eller høne? ──────────────────────────────────────────────────
    slags = questionary.select(
        "Hvad vil du rette foto for?",
        choices=[
            questionary.Choice(title="🌿 Plante (planter.yaml)", value="plante"),
            questionary.Choice(title="🐔 Høne/dyr (dyr.yaml)", value="dyr"),
        ],
    ).ask()
    if not slags:
        sys.exit(0)

    if slags == "plante":
        fil        = PLANTER_FIL
        db         = byg_plante_db(PLANTER_FIL)
        foto_mappe = FOTOS_MAPPE / "planter"
        label_fn   = _plante_label
        data_nøgle = "planter"
    else:
        fil        = DYR_FIL
        db         = byg_dyr_db(DYR_FIL)
        foto_mappe = FOTOS_MAPPE / "dyr"
        label_fn   = lambda d: f"{_dyr_label(d)} [{d.get('id', '?')}]"
        data_nøgle = "dyr"

    if not db:
        print(f"❌ Ingen poster fundet i {fil}")
        sys.exit(1)

    # ── 2. Vælg post ───────────────────────────────────────────────────────────
    if slags == "plante":
        valgt = None
        while valgt is None:
            søg = questionary.text("Søg efter plante (navn, sort eller id):").ask()
            if søg is None:
                sys.exit(0)
            hits = _søg_planter(søg, db)
            if not hits:
                print(f"  Ingen planter matcher '{søg}'. Prøv igen.")
                continue
            if len(hits) == 1:
                valgt = hits[0]
            else:
                valgt = questionary.select(
                    "Vælg plante:",
                    choices=[questionary.Choice(title=_plante_label(p), value=p) for p in hits],
                ).ask()
                if valgt is None:
                    sys.exit(0)
    else:
        valgt = questionary.select(
            "Vælg høne:",
            choices=[
                questionary.Choice(title=label_fn(d), value=d)
                for d in sorted(db.values(), key=lambda d: _dyr_label(d).lower())
            ],
        ).ask()
        if valgt is None:
            sys.exit(0)

    post_id = valgt["id"]
    print(f"\n  Redigerer foto for: {label_fn(valgt)}")

    nuværende = valgt.get("foto") if isinstance(valgt.get("foto"), dict) else {}
    if nuværende:
        print("  Nuværende foto:")
        for k in ("fil", "kilde", "url", "licens", "forfatter"):
            if nuværende.get(k):
                print(f"    {k}: {nuværende[k]}")
    else:
        print("  (intet foto sat)")
    print()

    # ── 3. Importér evt. ny billedfil ──────────────────────────────────────────
    nyt_filnavn = nuværende.get("fil") or ""
    kilde_sti = (questionary.text(
        f"Sti til ny billedfil (Enter = behold '{nyt_filnavn or '—'}'):",
    ).ask() or "").strip()

    if kilde_sti:
        kilde_path = Path(os.path.expanduser(kilde_sti))
        if not kilde_path.is_file():
            print(f"❌ Filen eksisterer ikke: {kilde_sti!r}")
            sys.exit(1)
        foto_mappe.mkdir(parents=True, exist_ok=True)
        dest = foto_mappe / f"{post_id}{kilde_path.suffix.lower()}"
        _shutil.copy2(kilde_path, dest)
        try:
            from ..fotos import optimer_foto
            gem_sti = optimer_foto(dest)
        except Exception as e:
            print(f"⚠️  Kunne ikke optimere billedet ({e}) — beholder original.")
            gem_sti = dest
        nyt_filnavn = gem_sti.name
        print(f"  💾 Gemt: {foto_mappe.name}/{nyt_filnavn}")

    if not nyt_filnavn:
        print("❌ Intet filnavn — afbrudt.")
        sys.exit(0)

    # ── 4. Ret metadata ────────────────────────────────────────────────────────
    print("  Metadata (Enter = behold; mellemrum + Enter = fjern feltet):")

    def _meta(prompt: str, felt: str):
        svar = questionary.text(f"  {prompt}:", default=nuværende.get(felt, "") or "").ask()
        if svar is None:
            sys.exit(0)
        return svar.strip()

    forfatter = _meta("Forfatter", "forfatter")
    licens    = _meta("Licens (fx 'eget værk', 'CC BY-SA 4.0')", "licens")
    kilde     = _meta("Kilde-URL", "kilde")
    url       = _meta("Direkte billed-URL (url)", "url")

    # ── 5. Byg foto-dict i FotoModel-feltrækkefølge ────────────────────────────
    nyt_foto = CommentedMap()
    nyt_foto["fil"] = nyt_filnavn
    if kilde:
        nyt_foto["kilde"] = kilde
    if url:
        nyt_foto["url"] = url
    if licens:
        nyt_foto["licens"] = licens
    if forfatter:
        nyt_foto["forfatter"] = forfatter

    buf = _io.StringIO()
    ry.dump({"foto": nyt_foto}, buf)
    print("\n── Nyt foto ──────────────────────────────────────────────")
    print(buf.getvalue().rstrip())
    print("──────────────────────────────────────────────────────────\n")
    if not questionary.confirm(f"Gem til {fil.name}?", default=True).ask():
        print("Afbrudt — ingen ændringer gemt.")
        sys.exit(0)

    # ── 6. Skriv tilbage med ruamel.yaml (bevarer struktur) ────────────────────
    with open(fil, encoding="utf-8") as fh:
        rå_data = ry.load(fh)

    poster = rå_data if isinstance(rå_data, list) else rå_data.get(data_nøgle, [])
    post = next((p for p in poster if p.get("id") == post_id), None)
    if post is None:
        print(f"❌ Kunne ikke finde {post_id!r} i {fil.name} — afbrudt.")
        sys.exit(1)
    post["foto"] = nyt_foto

    buf = _io.StringIO()
    ry.dump(rå_data, buf)
    fil.write_text(buf.getvalue(), encoding="utf-8")

    print(f"\n✓ Foto opdateret for {label_fn(valgt)} i {fil.name}")
    print("  Kør 'have' for at opdatere sitet, eller 'have check' for at validere.")
