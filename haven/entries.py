"""haven.entries — gem et dagbogsindlæg eller en hønse-observation.

De ikke-interaktive kerner: her bestemmes filnavn, mappe og foto. Både
wizards (have ny-entry) og importen fra dagbog.mkuv.dk (inbox) bruger dem.

Et indlæg hører til det år, det er dateret, ikke til aktivt_år. Et indlæg fra
den 30. december, der først importeres den 2. januar, skal stadig stå under
det gamle år.
"""

import shutil
from pathlib import Path

import yaml

from .kontekst import AKTIVT_ÅR, DATA_MAPPE, FOTOS_MAPPE

__all__ = ["opret_entry", "opret_hons_entry", "år_for_dato"]


def år_for_dato(dato: str) -> int:
    """Året, indlægget skal gemmes under.

    Findes årets mappe ikke endnu (indlæg i januar, før 'have nyt-år' er kørt),
    bruges aktivt_år, så indlægget er synligt på siden.
    """
    try:
        år = int(str(dato)[:4])
    except ValueError:
        return AKTIVT_ÅR
    if (DATA_MAPPE.parent / str(år)).is_dir():
        return år
    print(f"⚠️  data/{år}/ findes ikke — indlægget fra {dato} gemmes under {AKTIVT_ÅR}")
    return AKTIVT_ÅR


def _ledig_sti(mappe: Path, basis: str, endelse: str) -> Path:
    """mappe/basis.endelse — eller basis-2, basis-3 …, hvis navnet er taget."""
    mappe.mkdir(parents=True, exist_ok=True)
    sti, n = mappe / f"{basis}{endelse}", 2
    while sti.exists():
        sti = mappe / f"{basis}-{n}{endelse}"
        n += 1
    return sti


def _gem_foto(kilde: str, år: int, navn: str) -> str:
    """Kopiér fotoet til fotos/entries/<år>/ med thumbnail. Returnerer filnavnet."""
    mappe = FOTOS_MAPPE / "entries" / str(år)
    (mappe / "thumbs").mkdir(parents=True, exist_ok=True)
    mål = mappe / f"{navn}{Path(kilde).suffix}"
    shutil.copy2(kilde, mål)
    try:
        from PIL import Image, ImageOps
        with Image.open(mål) as img:
            img = ImageOps.exif_transpose(img)
            img.thumbnail((400, 400))
            if mål.suffix.lower() in (".jpg", ".jpeg"):
                img.save(mappe / "thumbs" / mål.name, "JPEG", quality=82, optimize=True)
            else:
                img.save(mappe / "thumbs" / mål.name, optimize=True)
    except Exception as e:
        print(f"⚠️  Thumbnail ikke genereret: {e}")
    return mål.name


def _byg_site() -> None:
    from .byg import generer_alle  # lazy: byg ligger over dette modul
    generer_alle()


def opret_entry(dato: str, zone: str, tekst: str,
                plante_id=None, foto_kilde: str = None,
                bed_id: str = None, _generer: bool = True) -> str:
    """Opretter en dagbogsentry som markdown-fil. Returnerer stien til filen.

    plante_id kan være en streng (enkelt plante) eller en liste af strenge.
    bed_id (valgfrit) er et bed inden for zonen, fx 'drivhus-nord'.
    """
    år = år_for_dato(dato)
    sti = _ledig_sti(DATA_MAPPE.parent / str(år) / "entries" / "sektioner",
                     f"{dato}-{zone}", ".md")
    foto = _gem_foto(foto_kilde, år, sti.stem) if foto_kilde else None

    plante_ids = [plante_id] if isinstance(plante_id, str) else list(plante_id or [])
    plante_ids = [p for p in plante_ids if p]

    linjer = ["---", f"dato: {dato}", f"zone: {zone}"]
    if bed_id:
        linjer.append(f"bed_id: {bed_id}")
    if len(plante_ids) == 1:
        linjer.append(f"plante_id: {plante_ids[0]}")
    elif plante_ids:
        linjer += ["plante_id:", *(f"  - {p}" for p in plante_ids)]
    if foto:
        linjer.append(f"foto: {foto}")
    linjer += ["---", "", tekst]
    sti.write_text("\n".join(linjer) + "\n", encoding="utf-8")

    if _generer:
        _byg_site()
    return str(sti)


def opret_hons_entry(dato: str, hons_type: str, høne=None, noter: str = "",
                     foto_kilde: str = None, ekstra: dict = None,
                     _generer: bool = True) -> str:
    """Opretter en hønse-entry som YAML i entries/hons/. Returnerer stien.

    ekstra = dict med type-specifikke felter (fx {'æg': 3}). Tomme værdier droppes.
    """
    år = år_for_dato(dato)
    sti = _ledig_sti(DATA_MAPPE.parent / str(år) / "entries" / "hons",
                     f"{dato}-{hons_type}", ".yaml")

    entry: dict = {"dato": dato, "type": hons_type}
    if høne:
        entry["høne"] = høne
    entry.update({k: v for k, v in (ekstra or {}).items() if v not in (None, "")})
    if noter:
        entry["noter"] = noter
    if foto_kilde:
        entry["foto"] = _gem_foto(foto_kilde, år, sti.stem)
    with open(sti, "w", encoding="utf-8") as f:
        yaml.dump(entry, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

    if _generer:
        _byg_site()
    return str(sti)
