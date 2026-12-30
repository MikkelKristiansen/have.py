"""haven.byg — bygger hele sitet (generer_alle).

Indlæser databaserne, validerer, bygger hvert år med byg_aar.byg_år og laver
til sidst det, der er fælles for alle år: planteoversigt, hønseregister,
frøsamling, arkiv, søgning og tidløse fotos.

Bygger altid alle år, også fra en tom mappe. Intet i out/ er en kilde.

Kaldes af cli (have build) og — via lazy import — af entries.opret_*.
Importerer aldrig cli eller wizards (de ligger over byg i DAG'en).
"""

import json
import sys
from pathlib import Path

from .byg_aar import byg_år, find_område_filer, kopiér_statisk, nav_for_år
from .config import PROJECT_ROOT
from .generering import (
    _generer_manglende_thumbnails, _sync_mappe, generer_frø_oversigt,
    generer_hoenseregisteret_oversigt, generer_info_side, generer_planter_oversigt,
    generer_redirect_index, generer_samlet_arkiv,
)
from .indlaes import (
    _find_yaml_filer, byg_dyr_db, byg_plante_db, byg_skadedyr_db, load_yaml,
    skriv_hvis_ændret,
)
from .kontekst import (
    AKTIVT_ÅR, ALMANAK_FIL, DATA_MAPPE, DYR_DB, FRØ_FIL, OUT_MAPPE, PLANTE_DB,
    PLANTER_FIL, SKADEDYR_DB, _config,
)
from .skabeloner import lav_jinja_env
from .soeg import generer_søg_json
from .validering import (
    opdater_schema_plante_ids, valider_hoenser, valider_planter, valider_referencer,
)

__all__ = ["generer_alle"]

# Fotos, der ikke hører til et bestemt år: mappe i fotos/ → skal den have thumbnails?
_TIDLØSE_FOTOS = {"planter": True, "frø": True, "dyr": True, "baggrunde": False}


def _indlæs(yaml_filer: list) -> list:
    """Fyld PLANTE_DB/DYR_DB/SKADEDYR_DB, validér, og returnér alle planter."""
    if not DATA_MAPPE.is_dir():
        print(f"❌ {DATA_MAPPE}/ eksisterer ikke — kør: have nyt-år {AKTIVT_ÅR}")
        sys.exit(1)
    if not PLANTER_FIL.is_file():
        print(f"❌ {PLANTER_FIL} mangler")
        sys.exit(1)

    planter_data = load_yaml(PLANTER_FIL)
    alle_planter = (planter_data if isinstance(planter_data, list)
                    else planter_data.get("planter", []))
    PLANTE_DB.update(byg_plante_db(PLANTER_FIL))
    DYR_DB.clear()
    DYR_DB.update(byg_dyr_db())
    byg_skadedyr_db()
    print(f"✅ Indlæst: {len(alle_planter)} planter, {len(DYR_DB)} dyr, "
          f"{len(SKADEDYR_DB)} skadedyr")

    valider_planter(PLANTE_DB)
    valider_referencer(PLANTE_DB, yaml_filer)
    if DYR_DB:
        valider_hoenser(DYR_DB)
    return alle_planter


def _år_på_sitet() -> list[int]:
    """År efter aktivt_år er under planlægning ('have nyt-år') og har ingen sider endnu."""
    return sorted(int(p.name) for p in DATA_MAPPE.parent.iterdir()
                  if p.is_dir() and p.name.isdigit() and int(p.name) <= AKTIVT_ÅR)


def _have_navn() -> str:
    navn = _config.get("navn", "")
    if not navn and ALMANAK_FIL.is_file():
        navn = load_yaml(ALMANAK_FIL).get("meta", {}).get("undertitel", "")
    return navn or "Haven"


def _byg_fælles_sider(rod: Path, env, alle_planter: list, yaml_filer: list,
                      år_liste: list, nav) -> None:
    """Siderne i roden af out/, som er delt mellem alle år."""
    generer_planter_oversigt(alle_planter, yaml_filer, str(rod / "planter.html"), env,
                             nav_context=nav("planter"))
    if DYR_DB:
        generer_hoenseregisteret_oversigt(list(DYR_DB.values()),
                                          str(rod / "hoenseregisteret.html"), env,
                                          nav_context=nav("hoenseregisteret"))
    if FRØ_FIL.exists():
        generer_frø_oversigt(str(rod / "frø.html"), env, nav_context=nav("frø"))
    generer_samlet_arkiv(år_liste, rod / "arkiv-samlet.html", env, plante_db=PLANTE_DB,
                         nav_context=nav("arkiv-samlet"))
    for navn in ("om", "kontakt"):
        kilde = PROJECT_ROOT / "data" / f"{navn}.yaml"
        if kilde.exists():
            generer_info_side(str(kilde), str(rod / f"{navn}.html"), env,
                              nav_context=nav(""))

    _, søg_data = generer_søg_json(rod, PROJECT_ROOT / "data", PLANTE_DB)
    skriv_hvis_ændret(rod / "søg.html", env.get_template("søg.html").render(
        år=AKTIVT_ÅR,
        søg_data_json=json.dumps(søg_data, ensure_ascii=False, separators=(",", ":")),
        **nav("søg"),
    ))
    kopiér_statisk(rod, "style.css", "favicon.png")
    generer_redirect_index(str(rod), AKTIVT_ÅR)


def _kopiér_tidløse_fotos(rod: Path) -> None:
    for navn, thumbnails in _TIDLØSE_FOTOS.items():
        kilde = PROJECT_ROOT / "fotos" / navn
        if not kilde.is_dir():
            continue
        if thumbnails:
            _generer_manglende_thumbnails(kilde)
        n = _sync_mappe(kilde, rod / "fotos" / navn)
        print(f"✅ Fotos/{navn}: {n} nye")


def generer_alle(yaml_filer=None) -> None:
    """Byg hele sitet i OUT_MAPPE's rod."""
    yaml_filer = yaml_filer or _find_yaml_filer()
    alle_planter = _indlæs(yaml_filer)

    rod = OUT_MAPPE.parent
    rod.mkdir(parents=True, exist_ok=True)
    env = lav_jinja_env()
    år_liste = _år_på_sitet()
    fælles = {"have_navn": _have_navn(), "features": _config.get("features", {}),
              "år_liste": år_liste, "aktivt_år": AKTIVT_ÅR,
              "har_høns": bool(DYR_DB), "har_frø": FRØ_FIL.exists()}

    def lav_nav(filer, **stier):
        """nav(aktiv_side) for ét års menu. stier: hvor siden ligger i forhold til roden."""
        kontekst = {**fælles, **nav_for_år(filer), **stier}
        return lambda aktiv_side="": {**kontekst, "aktiv_side": aktiv_side}

    for år in år_liste:
        data_mappe = DATA_MAPPE.parent / str(år)
        filer = yaml_filer if år == AKTIVT_ÅR else find_område_filer(data_mappe)
        byg_år(år, data_mappe, rod / str(år), filer, env, alle_planter,
               lav_nav(filer, op_sti="../", jaar_sti=""),
               hero_billede=_config.get("hero_billede", ""))

    _byg_fælles_sider(rod, env, alle_planter, yaml_filer, år_liste,
                      lav_nav(yaml_filer, op_sti="", jaar_sti=f"{AKTIVT_ÅR}/"))
    _kopiér_tidløse_fotos(rod)
    opdater_schema_plante_ids(PLANTE_DB)
