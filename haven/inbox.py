"""have hent-inbox — importér dagbogsindlæg fra have-inbox-webappen.

have-inbox er en selvstændig Flask-app (på apps-mk), hvor man fra telefonen
opretter dagbogsindlæg med foto. Indlæggene gemmes råt i en inbox-mappe:

    inbox/{dato}_{tid}/entry.yaml   + 01.jpg

Dette modul gør hvert indlæg til en rigtig entry (navn, thumbnail, dubletter),
bygger sitet og rydder inboxen. Det køres på apps-mk af have-publicer.sh.

    have hent-inbox            # vis kun, hvad der ligger i inboxen
    have hent-inbox --skriv    # importér, byg site og ryd inboxen

Mappen står i haven.yaml under inbox.sti.
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

from .entries import opret_entry, opret_hons_entry
from .byg import generer_alle
from .indlaes import _find_yaml_filer, slugify
from .config import load_config, PROJECT_ROOT

_cfg = load_config()
_inbox = _cfg.get("inbox", {}) or {}
INBOX_STI = (_inbox.get("sti", "") or "").rstrip("/")


def kopiér_lokalt(kilde: Path, lokal: Path) -> None:
    """Kopiér indlæggene til arbejdsmappen, så inboxen ikke ændres, mens vi læser."""
    for d in sorted(kilde.iterdir()):
        if d.is_dir():
            shutil.copytree(d, lokal / d.name)


def ryd_lokalt(navne: list[str]) -> int:
    """Fjern de behandlede indlægs-mapper fra inboxen. Returnerer 1 ved fejl."""
    feil = 0
    for navn in navne:
        try:
            shutil.rmtree(Path(INBOX_STI) / navn)
        except OSError as e:
            print(f"  ⚠️  kunne ikke fjerne {navn}: {e}")
            feil += 1
    return 1 if feil else 0


def _find_foto(mappe: Path, data: dict):
    """Returnér sti til første foto i mappen, eller None (advarer hvis refereret men mangler)."""
    fotos = data.get("fotos") or []
    if not fotos:
        return None
    fp = mappe / fotos[0]
    if fp.exists():
        return str(fp)
    print(f"      ⚠️  foto {fotos[0]} mangler i mappen — gemmes uden foto")
    return None


def _læs_entry(mappe: Path):
    """Læs og valider ét indlæg. Returnér (felter, fejltekst-eller-None).

    felter['kind'] er 'dagbog' eller 'hons' og bestemmer hvordan det importeres.
    """
    ey = mappe / "entry.yaml"
    if not ey.exists():
        return None, "ingen entry.yaml"
    try:
        data = yaml.safe_load(ey.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        return None, f"ugyldig YAML ({e})"

    typ = data.get("type", "dagbog")
    dato = data.get("dato")
    if not dato:
        return None, "mangler dato"
    foto_kilde = _find_foto(mappe, data)

    if typ == "dagbog":
        zone = data.get("zone")
        tekst = (data.get("tekst") or "").strip()
        if not (zone and tekst):
            return None, "mangler zone eller tekst"
        plante_id = data.get("plante_id") or []
        if isinstance(plante_id, str):
            plante_id = [plante_id]
        return {"kind": "dagbog", "dato": str(dato), "zone": str(zone),
                "bed_id": str(data.get("bed_id") or ""),
                "tekst": tekst, "plante_id": plante_id, "foto_kilde": foto_kilde}, None

    if typ == "hons":
        hons_type = str(data.get("hons_type") or "note")
        tekst = (data.get("tekst") or "").strip()
        høne = data.get("høne") or None
        ekstra = {}
        if data.get("æg") not in (None, ""):
            ekstra["æg"] = data.get("æg")
        if not (tekst or høne or ekstra):
            return None, "tomt hønse-indlæg (hverken tekst, høne eller data)"
        return {"kind": "hons", "dato": str(dato), "hons_type": hons_type,
                "høne": høne, "noter": tekst, "ekstra": ekstra, "foto_kilde": foto_kilde}, None

    if typ == "plantefoto":
        plante_id = data.get("plante_id")
        if isinstance(plante_id, list):
            plante_id = plante_id[0] if plante_id else None
        plante_id = (str(plante_id).strip() if plante_id else "")
        if not plante_id:
            return None, "plantefoto mangler plante_id"
        if not foto_kilde:
            return None, "plantefoto mangler foto"
        return {"kind": "plantefoto", "dato": str(dato), "plante_id": plante_id,
                "forfatter": (data.get("forfatter") or "").strip() or None,
                "foto_kilde": foto_kilde}, None

    if typ == "dyrfoto":
        dyr_id = data.get("dyr_id")
        if isinstance(dyr_id, list):
            dyr_id = dyr_id[0] if dyr_id else None
        dyr_id = (str(dyr_id).strip() if dyr_id else "")
        if not dyr_id:
            return None, "dyrfoto mangler dyr_id"
        if not foto_kilde:
            return None, "dyrfoto mangler foto"
        return {"kind": "dyrfoto", "dato": str(dato), "dyr_id": dyr_id,
                "forfatter": (data.get("forfatter") or "").strip() or None,
                "foto_kilde": foto_kilde}, None

    if typ == "frøindkøb":
        navn = (data.get("navn") or "").strip()
        if not navn:
            return None, "frøindkøb mangler navn"
        return {"kind": "frø", "foto_kilde": foto_kilde,
                "navn": navn,
                "sort":      data.get("sort") or None,
                "plante_id": data.get("plante_id") or None,
                "firma":     data.get("firma") or None,
                "kilde":     data.get("kilde") or None,
                "år":        data.get("år") or None,
                "bedst_før": data.get("bedst_før") or None,
                "rest":      str(data.get("rest") or "fuld"),
                "pris":      data.get("pris") or None,
                "noter":     (data.get("noter") or "").strip() or None,
                }, None

    return None, f"type {typ!r} understøttes ikke"


def opret_frø_fra_inbox(felter: dict, mappe: Path) -> None:
    """Importér et frøindkøb fra inbox til data/frø.yaml.

    Kopierer første billede til fotos/frø/, optimerer det og sætter foto-feltet.
    Appender posten til data/frø.yaml via ruamel.yaml (bevarer kommentarer).
    """
    import shutil
    from ruamel.yaml import YAML
    from io import StringIO
    from .kontekst import FRØ_FIL

    frø_fotos = PROJECT_ROOT / "fotos" / "frø"
    foto_sti = None

    if felter.get("foto_kilde"):
        frø_fotos.mkdir(parents=True, exist_ok=True)
        navn_slug = slugify(felter.get("navn", "") or "")
        sort_slug = slugify(felter.get("sort", "") or "")
        basis = f"{navn_slug}-{sort_slug}" if sort_slug else navn_slug
        kilde = Path(felter["foto_kilde"])
        ext = kilde.suffix.lower() or ".jpg"
        foto_navn = f"{basis}{ext}"
        n = 2
        while (frø_fotos / foto_navn).exists():
            foto_navn = f"{basis}-{n}{ext}"
            n += 1
        dest = frø_fotos / foto_navn
        shutil.copy2(kilde, dest)
        try:
            from PIL import Image, ImageOps
            with Image.open(dest) as img:
                img = ImageOps.exif_transpose(img)
                img.thumbnail((1200, 1200))
                if dest.suffix.lower() in (".jpg", ".jpeg"):
                    img.save(dest, "JPEG", quality=85, optimize=True)
                else:
                    img.save(dest, optimize=True)
        except Exception as e:
            print(f"⚠️  Foto ikke optimeret: {e}")
        foto_sti = foto_navn   # kun filnavn — frø.html sætter selv fotos/frø/ (+thumbs/) foran

    post: dict = {"navn": felter["navn"]}
    if felter.get("plante_id"):
        post = {"plante_id": felter["plante_id"], **post}
    for felt in ("sort", "firma", "kilde", "år", "bedst_før", "rest", "pris", "noter"):
        v = felter.get(felt)
        if v is not None:
            post[felt] = v
    if foto_sti:
        post["foto"] = foto_sti

    ryaml = YAML()
    ryaml.preserve_quotes = True
    if FRØ_FIL.exists():
        data = ryaml.load(FRØ_FIL.read_text(encoding="utf-8")) or {}
    else:
        data = {}
    if "frø" not in data or data["frø"] is None:
        data["frø"] = []
    data["frø"].append(post)

    buf = StringIO()
    ryaml.dump(data, buf)
    FRØ_FIL.write_text(buf.getvalue(), encoding="utf-8")
    print(f"      → {_rel(FRØ_FIL)}")


def opdater_plantefoto_fra_inbox(felter: dict) -> None:
    """Erstat en eksisterende plantes foto med et eget billede fra inbox.

    Kopierer billedet til fotos/planter/{plante_id}.{ext}, optimerer det (1200px
    JPEG + thumbnail), sletter den gamle billedfil, og opdaterer foto-blokken i
    planter.yaml til eget værk. Wikimedia-kilden (foto.kilde) fjernes, så planten
    automatisk forsvinder fra Billedrettigheder-tabellen på planter-siden.

    Springer over (med advarsel) hvis planten ikke findes i planter.yaml.
    """
    import shutil
    from io import StringIO
    from ruamel.yaml import YAML
    from ruamel.yaml.comments import CommentedMap
    from .kontekst import PLANTER_FIL

    pid = felter["plante_id"]
    if not PLANTER_FIL.exists():
        print(f"      ⚠️  {PLANTER_FIL} findes ikke — springer over")
        return

    ryaml = YAML()
    ryaml.preserve_quotes = True
    data = ryaml.load(PLANTER_FIL.read_text(encoding="utf-8")) or {}
    planter = data if isinstance(data, list) else data.get("planter", [])
    post = next((p for p in (planter or []) if p.get("id") == pid), None)
    if post is None:
        print(f"      ⚠️  plante {pid!r} findes ikke i planter.yaml — springer over")
        return

    planter_fotos = PROJECT_ROOT / "fotos" / "planter"
    planter_fotos.mkdir(parents=True, exist_ok=True)
    kilde = Path(felter["foto_kilde"])
    ext = kilde.suffix.lower() or ".jpg"
    dest = planter_fotos / f"{pid}{ext}"
    shutil.copy2(kilde, dest)
    try:
        from .fotos import optimer_foto
        gem_sti = optimer_foto(dest)   # kan omdøbe .png/.heic → .jpg
    except Exception as e:
        print(f"      ⚠️  Foto ikke optimeret: {e}")
        gem_sti = dest
    nyt_filnavn = gem_sti.name

    # Ryd det gamle billede (+ thumbnail) hvis det havde et andet filnavn.
    gammel_foto = post.get("foto") if isinstance(post.get("foto"), dict) else {}
    gammelt = gammel_foto.get("fil")
    if gammelt and gammelt != nyt_filnavn and not str(gammelt).startswith("http"):
        for forældet in (planter_fotos / gammelt, planter_fotos / "thumbs" / gammelt):
            try:
                forældet.unlink()
            except OSError:
                pass

    # Skriv ny foto-blok: eget værk uden Wikimedia-kilde/url.
    nyt_foto = CommentedMap()
    nyt_foto["fil"] = nyt_filnavn
    nyt_foto["licens"] = "eget værk"
    if felter.get("forfatter"):
        nyt_foto["forfatter"] = felter["forfatter"]
    post["foto"] = nyt_foto

    buf = StringIO()
    ryaml.dump(data, buf)
    PLANTER_FIL.write_text(buf.getvalue(), encoding="utf-8")
    print(f"      → {_rel(PLANTER_FIL)} (foto: {nyt_filnavn})")


def opdater_dyrfoto_fra_inbox(felter: dict) -> None:
    """Erstat en eksisterende hønes foto med et eget billede fra inbox.

    Kopierer billedet til fotos/dyr/{dyr_id}.{ext}, optimerer det (1200px JPEG
    + thumbnail), sletter den gamle billedfil, og opdaterer foto-blokken i
    dyr.yaml. Springer over (med advarsel) hvis hønen ikke findes.
    """
    import shutil
    from io import StringIO
    from ruamel.yaml import YAML
    from ruamel.yaml.comments import CommentedMap
    from .kontekst import DYR_FIL

    did = felter["dyr_id"]
    if not DYR_FIL.exists():
        print(f"      ⚠️  {DYR_FIL} findes ikke — springer over")
        return

    ryaml = YAML()
    ryaml.preserve_quotes = True
    raw = ryaml.load(DYR_FIL.read_text(encoding="utf-8")) or {}
    dyr = raw if isinstance(raw, list) else raw.get("dyr", [])
    post = next((d for d in (dyr or []) if d.get("id") == did), None)
    if post is None:
        print(f"      ⚠️  dyr {did!r} findes ikke i dyr.yaml — springer over")
        return

    dyr_fotos = PROJECT_ROOT / "fotos" / "dyr"
    dyr_fotos.mkdir(parents=True, exist_ok=True)
    kilde = Path(felter["foto_kilde"])
    ext = kilde.suffix.lower() or ".jpg"
    dest = dyr_fotos / f"{did}{ext}"
    shutil.copy2(kilde, dest)
    try:
        from .fotos import optimer_foto
        gem_sti = optimer_foto(dest)
    except Exception as e:
        print(f"      ⚠️  Foto ikke optimeret: {e}")
        gem_sti = dest
    nyt_filnavn = gem_sti.name

    gammel_foto = post.get("foto") if isinstance(post.get("foto"), dict) else {}
    gammelt = gammel_foto.get("fil")
    if gammelt and gammelt != nyt_filnavn and not str(gammelt).startswith("http"):
        for forældet in (dyr_fotos / gammelt, dyr_fotos / "thumbs" / gammelt):
            try:
                forældet.unlink()
            except OSError:
                pass

    nyt_foto = CommentedMap()
    nyt_foto["fil"] = nyt_filnavn
    if felter.get("forfatter"):
        nyt_foto["forfatter"] = felter["forfatter"]
    post["foto"] = nyt_foto

    buf = StringIO()
    ryaml.dump(raw, buf)
    DYR_FIL.write_text(buf.getvalue(), encoding="utf-8")
    print(f"      → {_rel(DYR_FIL)} (foto: {nyt_filnavn})")


def _rel(sti) -> str:
    s = str(sti)
    return str(Path(s).relative_to(Path.cwd())) if s.startswith(str(Path.cwd())) else s


def behandl(lokal: Path, skriv: bool) -> list[str]:
    """Gennemgå (og evt. importér) alle indlæg i den nedhentede mappe.
    Returnér navnene på de mapper der blev behandlet succesfuldt."""
    mapper = sorted(d for d in lokal.iterdir() if d.is_dir())
    behandlede = []
    for mappe in mapper:
        felter, fejl = _læs_entry(mappe)
        if fejl:
            print(f"  ⚠️  {mappe.name}: {fejl} — springer over")
            continue
        flag = " + foto" if felter["foto_kilde"] else ""

        if felter["kind"] == "frø":
            display = felter["navn"]
            if felter.get("sort"):
                display += f" {felter['sort']}"
            flag = " + foto" if felter["foto_kilde"] else ""
            print(f"  • [frøindkøb] {display}{flag}")
            if skriv:
                opret_frø_fra_inbox(felter, mappe)
            behandlede.append(mappe.name)
            continue

        if felter["kind"] == "plantefoto":
            forf = f" af {felter['forfatter']}" if felter.get("forfatter") else ""
            print(f"  • [plantefoto] {felter['dato']} / {felter['plante_id']}{forf}")
            if skriv:
                opdater_plantefoto_fra_inbox(felter)
            behandlede.append(mappe.name)
            continue

        if felter["kind"] == "dyrfoto":
            forf = f" af {felter['forfatter']}" if felter.get("forfatter") else ""
            print(f"  • [dyrfoto] {felter['dato']} / {felter['dyr_id']}{forf}")
            if skriv:
                opdater_dyrfoto_fra_inbox(felter)
            behandlede.append(mappe.name)
            continue

        if felter["kind"] == "dagbog":
            uddrag = felter["tekst"].splitlines()[0][:60]
            sted = felter["zone"] + (f"/{felter['bed_id']}" if felter["bed_id"] else "")
            print(f"  • [dagbog] {felter['dato']} / {sted} / "
                  f"{len(felter['plante_id'])} plante(r){flag}: {uddrag}")
            if skriv:
                sti = opret_entry(
                    felter["dato"], felter["zone"], felter["tekst"],
                    plante_id=felter["plante_id"], foto_kilde=felter["foto_kilde"],
                    bed_id=felter["bed_id"] or None, _generer=False,
                )
                print(f"      → {_rel(sti)}")
        else:  # hons
            hl = felter["høne"] or "flokken"
            uddrag = felter["noter"].splitlines()[0][:50] if felter["noter"] else ""
            print(f"  • [høns/{felter['hons_type']}] {felter['dato']} / {hl}{flag}: {uddrag}")
            if skriv:
                sti = opret_hons_entry(
                    felter["dato"], felter["hons_type"], høne=felter["høne"],
                    noter=felter["noter"], foto_kilde=felter["foto_kilde"],
                    ekstra=felter["ekstra"], _generer=False,
                )
                print(f"      → {_rel(sti)}")
        behandlede.append(mappe.name)
    return behandlede


def main():
    ap = argparse.ArgumentParser(
        prog="have hent-inbox",
        description="Importér dagbogsindlæg fra have-inbox-webappen (køres på apps-mk).",
    )
    ap.add_argument("--skriv", action="store_true",
                    help="Importér til data/, byg site og ryd inboxen "
                         "(uden flaget: vis kun indholdet).")
    args = ap.parse_args()

    if not INBOX_STI or not Path(INBOX_STI).is_dir():
        print(f"❌ Inboxen findes ikke her ({INBOX_STI or 'inbox.sti er ikke sat'}). "
              f"Den ligger på apps-mk, som selv importerer hvert 10. minut.")
        sys.exit(1)

    with tempfile.TemporaryDirectory(prefix="have-inbox-") as tmp:
        kopi = Path(tmp)
        kopiér_lokalt(Path(INBOX_STI), kopi)
        antal = sum(1 for d in kopi.iterdir() if d.is_dir())
        if not antal:
            print("✅ Inboxen er tom — intet at hente.")
            sys.exit(0)

        print(f"\nFundet {antal} indlæg i inboxen:")
        behandlede = behandl(kopi, args.skriv)
        if not args.skriv:
            print("\nℹ️  Intet gemt. Kør 'have hent-inbox --skriv' for at importere.")
            sys.exit(0)
        if not behandlede:
            print("\n⚠️  Ingen indlæg kunne behandles — inboxen ryddes ikke.")
            sys.exit(1)

        print("\n🔨 Bygger site...")
        generer_alle(_find_yaml_filer())
        if ryd_lokalt(behandlede):
            print("\n⚠️  Indlæggene er importeret, men inboxen kunne ikke ryddes — "
                  "fjern mapperne manuelt.")
            sys.exit(1)
        print(f"\n✅ {len(behandlede)} indlæg importeret, site bygget og inbox ryddet.")


if __name__ == "__main__":
    main()
