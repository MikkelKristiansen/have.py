"""haven.byg_aar — alle sider for ét år (out/<år>/).

Aktivt år og arkivår bygges af præcis den samme kode. Tidligere havde
arkivårene deres egen, kortere udgave, som krævede, at out/<år>/ fandtes i
forvejen, og som tegnede hønsesiden med planteskabelonen. Nu kan hele sitet
altid bygges fra en tom mappe.

Kaldes kun af byg.generer_alle, som har indlæst databaserne først. Det, der er
fælles for alle år (planteoversigt, frø, søgning), bor i byg.
"""

import os
import shutil
import sys
from pathlib import Path

from .almanak import generer_samlet_almanak
from .feeds import generer_ics, generer_rss_almanak, generer_rss_dagbog
from .generering import _sync_mappe, generer_html, generer_index, projekt_info
from .hoens import generer_hons_html, generer_hons_ics
from .indlaes import load_yaml, skriv_hvis_ændret
from .kontekst import BASE_URL, FOTOS_MAPPE, PLANTER_FIL

__all__ = ["byg_år", "find_område_filer", "nav_for_år", "kopiér_statisk"]

# Filer i data/<år>/, der ikke er et område.
_IKKE_OMRÅDER = ("almanak.yaml", "entries.yaml")


def find_område_filer(data_mappe: Path) -> list[str]:
    """Årets områdefiler (højbedshaven, drivhus, hons …) i fast rækkefølge."""
    return sorted(str(f) for f in Path(data_mappe).glob("*.yaml")
                  if not f.name.startswith(".") and f.name not in _IKKE_OMRÅDER)


def nav_for_år(yaml_filer: list) -> dict:
    """Menupunkterne for ét års områder: plantezoner og husdyr hver for sig."""
    nav = {"nav_bede": [], "nav_dyr": []}
    for yaml_sti in yaml_filer:
        if not os.path.isfile(yaml_sti):
            continue
        meta = load_yaml(yaml_sti).get("meta", {})
        html_navn = meta.get("html_navn")
        if not html_navn:
            continue
        liste = nav["nav_dyr"] if meta.get("type") == "husdyr" else nav["nav_bede"]
        liste.append({"ikon": meta.get("ikon", "🌿"),
                      "titel": meta.get("titel", html_navn),
                      "html_navn": html_navn})
    return nav


def kopiér_statisk(dest: Path, *navne: str) -> None:
    """Kopiér css/ikon/js til en mappe. En fil i projektets static/ vinder over pakkens."""
    for navn in navne:
        lokal = Path.cwd() / "static" / navn
        kilde = lokal if lokal.exists() else Path(__file__).parent / "static" / navn
        mål = Path(dest) / navn
        if not mål.exists() or mål.read_bytes() != kilde.read_bytes():
            mål.write_bytes(kilde.read_bytes())
            os.chmod(mål, 0o644)
            print(f"✅ Kopieret: {mål}")


def _byg_område(yaml_sti: str, år: int, data_mappe: Path, ud: Path, env,
                alle_planter: list, nav) -> dict | None:
    """Byg siden for ét område. Returnerer kortet til forsiden (None: sprunget over)."""
    if not os.path.isfile(yaml_sti):
        print(f"❌ {yaml_sti} mangler — springer over "
              f"(ret bede-listen i haven.yaml)", file=sys.stderr)
        return None
    meta = load_yaml(yaml_sti).get("meta", {})
    html_navn = meta.get("html_navn")
    if not html_navn:
        print(f"❌ {yaml_sti}: meta.html_navn mangler — siden springes over; "
              f"tilføj fx 'html_navn: hoejbede'", file=sys.stderr)
        return None
    if meta.get("år") and meta["år"] != år:
        print(f"⚠️  {yaml_sti}: meta.år={meta['år']}, men filen ligger under {år}")

    html_sti = str(ud / f"{html_navn}.html")
    if meta.get("type") == "husdyr":
        entries = generer_hons_html(yaml_sti, html_sti, env, nav_context=nav(html_navn),
                                    data_mappe_sti=str(data_mappe), år=år)
        generer_hons_ics(entries, str(ud / f"{html_navn}-{år}.ics"), år)
    else:
        generer_html(yaml_sti, html_sti, env, alle_planter, nav_context=nav(html_navn),
                     almanak_fil=str(data_mappe / "almanak.yaml"),
                     entries_fil=str(data_mappe / "entries.yaml"),
                     data_mappe_sti=str(data_mappe))
    return projekt_info(yaml_sti)


def _byg_feeds(år: int, data_mappe: Path, ud: Path, yaml_filer: list) -> None:
    almanak, entries = data_mappe / "almanak.yaml", data_mappe / "entries.yaml"
    if almanak.exists():
        generer_ics(almanak, str(ud / f"have-{år}.ics"), år, yaml_filer)
        generer_rss_almanak(almanak, str(ud / "have-almanak.rss"), år, BASE_URL, yaml_filer)
    if entries.exists():
        generer_rss_dagbog(entries, str(ud / "have-dagbog.rss"), år, BASE_URL)


def byg_år(år: int, data_mappe: Path, ud: Path, yaml_filer: list, env,
           alle_planter: list, nav, hero_billede: str = "") -> None:
    """Byg alt i out/<år>/.

    nav(aktiv_side) giver skabelonernes navigations-kontekst for netop dette år.
    """
    data_mappe, ud = Path(data_mappe), Path(ud)
    ud.mkdir(parents=True, exist_ok=True)
    almanak = data_mappe / "almanak.yaml"

    kort = [_byg_område(str(y), år, data_mappe, ud, env, alle_planter, nav)
            for y in yaml_filer]
    kort = [k for k in kort if k]

    generer_samlet_almanak(yaml_filer, str(ud / "almanak.html"), env, alle_planter,
                           nav_context=nav("almanak"), almanak_fil=str(almanak),
                           entries_fil=str(data_mappe / "entries.yaml"), år=år)
    if almanak.exists():
        kort.append(projekt_info(str(almanak)))

    planter = projekt_info(str(PLANTER_FIL))
    planter["undertitel"] = f"{len(alle_planter)} sorter med kalender og noter"
    planter["html_navn"] = "../planter"
    kort.append(planter)
    generer_index(kort, str(ud / "index.html"), env, nav_context=nav("hjem"),
                  hero_billede=hero_billede, år=år)

    kopiér_statisk(ud, "style.css", "favicon.png", "almanak-filter.js")

    fotos = FOTOS_MAPPE / "entries" / str(år)
    if fotos.is_dir():
        n = _sync_mappe(fotos, ud / "fotos" / "entries")
        print(f"✅ Årsfotos {år}: {n} nye")

    _byg_feeds(år, data_mappe, ud, yaml_filer)
