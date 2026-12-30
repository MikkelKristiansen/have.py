#!/usr/bin/env python3
# PYTHON_ARGCOMPLETE_OK
"""
haven — Generer HTML-plan for køkkenhaven via Jinja2-skabeloner.
Læser YAML-filer og producerer HTML til webbrug og print via browser.

Brug:
  have build                         # generer HTML lokalt
  have check                         # find fejl i dine filer
"""

import sys
import argparse
import argcomplete
import subprocess
import datetime

# ── Imports ──────────────────────────────────────────────────────────────────────
#
# cli.py er kun entry point: argparse-opsætning + main()-dispatch. Al
# logik bor i de udskilte moduler (se briefs/cli-opdeling.md). Importerne herunder
# er bevidst eksplicitte og afspejler præcis hvad dispatchen kalder.

from . import __version__
from .kontekst import (
    PLANTE_DB, PLANTER_FIL,
)
from .indlaes import byg_plante_db, _find_yaml_filer
from .validering import check, opdater_schema_plante_ids, opdater_schema_planter
from .byg import generer_alle
from .gem_data import gem_data
from .gennemgang import kommando as gennemgang
from .nyt_aar import nyt_år
from .vejr import hent_vejr
from .wizards import (
    ny_entry, ret_entry, ny_plante, ret_i_plante_yaml,
    ret_foto, nyt_bed, plant_en_plante, riv_en_plante_op, ret_en_plante, ret_bed,
    hons_ny_høne, hons_ny_obs, wizard_ny_frø,
)


class GrupperetHelp(argparse.RawDescriptionHelpFormatter):
    """Skjuler argparses auto-genererede subkommando-dump i top-niveau-hjælpen.

    Den flade liste erstattes af den grupperede oversigt i `epilog` (KOMMANDO_OVERSIGT),
    så `have --help` bliver til at overskue. Per-kommando-hjælp (`have <kmd> --help`)
    bruger argparses standard og er upåvirket.
    """
    def _format_action(self, action):
        if isinstance(action, argparse._SubParsersAction):
            return ""
        return super()._format_action(action)


# Håndkurateret, grupperet kommandooversigt vist i `have --help`. Rækkefølge og
# gruppering afspejler arbejdsgangen, ikke tilføjelsesrækkefølgen i koden. Interne
# vedligeholdskommandoer (fx opdater-schema) udelades bevidst — de virker stadig.
KOMMANDO_OVERSIGT = """\
Kommandoer:

  Sæson
    nyt-år              Klargør ny sæson (fx: have nyt-år 2027)
    gennemgang          Årsgennemgang: status, opret, vis <navn>, vejr

  Plantekatalog
    ny-plante           Opret ny plante i planter.yaml
    ret-i-plante-yaml   Ret en eksisterende plante i planter.yaml
    ret-foto            Ret foto for en plante (planter.yaml) eller høne (dyr.yaml)
    ny-frø              Tilføj ny frøpost til frø.yaml

  Bede & placering
    nyt-bed             Tilføj nyt bed til en zone-YAML-fil
    plant-en-plante     Plant en plante i et eksisterende bed
    ret-en-plante       Ret en zone/plante i et bed
    riv-en-plante-op    Fjern en zone/plante fra et bed
    ret-bed             Omfordel zone-bredder og tilføj nye zoner

  Dagbog & data
    ny-entry            Opret ny dagbogsentry
    ret-entry           Ret en eksisterende dagbogs- eller hønse-entry
    hent-inbox          Importér dagbogsindlæg (kører af sig selv på apps-mk)
    hent-havefotos      Tjek og synkronisér almanakfotos i entries
    hent-fotos          Hent plantefotos fra Wikimedia
    hent-vejr           Hent historisk vejrdata fra Open-Meteo

  Høns
    hons                Hønsemodul — observationer og dyreregister (se: have hons --help)

  Byg & gem
    build               Generer alle HTML-sider (alias for: have uden argumenter)
    watch               Filwatcher der genbygger ved ændringer (livereload)
    check               Validér planter.yaml og krydsreferencér mod bede
    gem-data            Commit + push af havedata-repoet (data/ → origin)

Kør 'have <kommando> --help' for detaljer om en enkelt kommando.

Eksempler:
  have build
  have check
  HAVEN_AAR=2028 have plant-en-plante    # planlæg et kommende år
  have nyt-år 2027
"""


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    # hent-fotos delegerer til haven.fotos inkl. alle dens flags
    if len(sys.argv) >= 2 and sys.argv[1] == "hent-fotos":
        subprocess.run([sys.executable, "-m", "haven.fotos"] + sys.argv[2:])
        sys.exit(0)

    # hent-havefotos delegerer til haven.havefotos inkl. alle dens flags
    if len(sys.argv) >= 2 and sys.argv[1] == "hent-havefotos":
        subprocess.run([sys.executable, "-m", "haven.havefotos"] + sys.argv[2:])
        sys.exit(0)

    # hent-inbox delegerer til haven.inbox inkl. alle dens flags
    if len(sys.argv) >= 2 and sys.argv[1] == "hent-inbox":
        r = subprocess.run([sys.executable, "-m", "haven.inbox"] + sys.argv[2:])
        sys.exit(r.returncode)

    parser = argparse.ArgumentParser(
        description="have — generer HTML + indeks for hele haven.",
        formatter_class=GrupperetHelp,
        epilog=KOMMANDO_OVERSIGT,
    )
    parser.add_argument("--version", action="version",
                        version=f"have {__version__}")
    subparsers = parser.add_subparsers(dest="kommando", metavar="<kommando>")

    # Subkommando: check
    subparsers.add_parser("opdater-schema", help="Opdater plante_id-enum i bed.schema.json fra planter.yaml")
    check_parser = subparsers.add_parser("check", help="Validér planter.yaml og krydsreferencér mod bede")
    check_parser.add_argument("--strict", action="store_true",
                              help="Behandl advarsler som fejl (nyttigt inden upload)")
    check_parser.add_argument("--farver", action="store_true",
                              help="Vis farvetabel for alle planter")

    # Subkommando: nyt-år
    nyt_år_parser = subparsers.add_parser("nyt-år", help="Klargør ny sæson (fx: have nyt-år 2027)")
    nyt_år_parser.add_argument("år", type=int, help="Det nye år (fx 2027)")
    gennemgang.tilføj_parser(subparsers)

    # Subkommando: ny-plante
    subparsers.add_parser("ny-plante", help="Opret ny plante i planter.yaml (interaktiv wizard)")

    subparsers.add_parser("ret-i-plante-yaml", help="Ret en eksisterende plante i planter.yaml (interaktiv wizard)")

    subparsers.add_parser("ret-foto", help="Ret foto for en plante (planter.yaml) eller høne (dyr.yaml) (interaktiv wizard)")

    # Subkommando: hent-fotos
    subparsers.add_parser("hent-fotos", help="Hent plantefotos fra Wikimedia")

    # Subkommando: hent-havefotos
    subparsers.add_parser("hent-havefotos", help="Tjek og synkronisér almanakfotos i entries")

    # Subkommando: hent-inbox (delegeres til haven.inbox; her kun for --help-synlighed)
    subparsers.add_parser("hent-inbox", help="Importér dagbogsindlæg fra have-inbox-webappen (kører på apps-mk)")

    # Subkommando: nyt-bed
    subparsers.add_parser("nyt-bed", help="Tilføj nyt bed til en zone-YAML-fil (interaktiv wizard)")

    # Subkommando: ny-entry
    subparsers.add_parser("ny-entry", help="Opret ny dagbogsentry (interaktiv wizard)")

    # Subkommando: ret-entry
    subparsers.add_parser("ret-entry", help="Ret en eksisterende dagbogs- eller hønse-entry (interaktiv wizard)")

    # Subkommando: plant-en-plante
    subparsers.add_parser("plant-en-plante", help="Plant en plante i et eksisterende bed (interaktiv wizard)")

    subparsers.add_parser("riv-en-plante-op", help="Fjern en zone/plante fra et eksisterende bed (interaktiv wizard)")

    subparsers.add_parser("ret-en-plante", help="Ret en eksisterende zone/plante i et bed (interaktiv wizard)")

    subparsers.add_parser("ret-bed", help="Omfordel zone-bredder og tilføj nye zoner med ratio (interaktiv wizard)")

    # Subkommando: ny-frø
    subparsers.add_parser("ny-frø", help="Tilføj ny frøpost til data/frø.yaml (interaktiv wizard)")

    # Subkommando: hons — hønsemodul med underkommandoer
    hons_parser = subparsers.add_parser("hons", help="Hønsemodul — observationer og dyreregister")
    hons_sub = hons_parser.add_subparsers(dest="hons_kommando")
    hons_sub.add_parser("ny-obs", help="Registrér en hønse-observation (interaktiv wizard)")
    hons_sub.add_parser("ny-høne", help="Tilføj ny høne til dyr.yaml (interaktiv wizard)")

    # Subkommando: build (alias for default)
    subparsers.add_parser("build", help="Generer alle HTML-sider (alias for: have uden argumenter)")

    # Subkommando: gem-data
    _p_gem = subparsers.add_parser("gem-data", help="Commit + push af havedata-repoet (data/)")
    _p_gem.add_argument("besked", nargs="?", metavar="BESKED",
                        help="Valgfri commit-besked (standard: 'opdater havedata <dato>')")

    # Subkommando: hent-vejr
    hent_vejr_parser = subparsers.add_parser("hent-vejr", help="Hent historisk vejrdata fra Open-Meteo og skriv til almanak.yaml")
    hent_vejr_parser.add_argument("--år", type=int, default=datetime.date.today().year,
                                  help="Årstal der hentes for (standard: indeværende år)")
    hent_vejr_parser.add_argument("--force", action="store_true",
                                  help="Overskriv eksisterende måneder og inkludér indeværende måned")

    # Subkommando: watch
    watch_parser = subparsers.add_parser("watch", help="Filwatcher der genbygger ved ændringer (livereload)")
    watch_parser.add_argument("--port", type=int, default=5500, help="Port til livereload-server (standard: 5500)")

    # Standard: generer (skjult fra --help; oversigten ligger i KOMMANDO_OVERSIGT)
    parser.add_argument("yaml", nargs="*", default=None, help=argparse.SUPPRESS)
    argcomplete.autocomplete(parser)
    args = parser.parse_args()

    yaml_filer = args.yaml if args.yaml else _find_yaml_filer()

    if args.kommando == "opdater-schema":
        PLANTE_DB.update(byg_plante_db(PLANTER_FIL))
        opdater_schema_plante_ids(PLANTE_DB)
        opdater_schema_planter()
        sys.exit(0)

    if args.kommando == "check":
        fejl = check(yaml_filer, strict=getattr(args, "strict", False),
                     farver=getattr(args, "farver", False))
        sys.exit(1 if fejl else 0)

    if args.kommando == "gennemgang":
        gennemgang.kør(args)
        sys.exit(0)

    if args.kommando == "nyt-år":
        nyt_år(args.år)
        sys.exit(0)

    if args.kommando == "ny-plante":
        ny_plante()
        sys.exit(0)

    if args.kommando == "ret-i-plante-yaml":
        ret_i_plante_yaml()
        sys.exit(0)

    if args.kommando == "ret-foto":
        ret_foto()
        sys.exit(0)

    if args.kommando == "ny-frø":
        wizard_ny_frø()
        sys.exit(0)

    if args.kommando == "nyt-bed":
        nyt_bed()
        sys.exit(0)

    if args.kommando == "ny-entry":
        ny_entry()
        sys.exit(0)

    if args.kommando == "ret-entry":
        ret_entry()
        sys.exit(0)

    if args.kommando == "plant-en-plante":
        plant_en_plante()
        sys.exit(0)

    if args.kommando == "riv-en-plante-op":
        riv_en_plante_op()
        sys.exit(0)

    if args.kommando == "ret-en-plante":
        ret_en_plante()
        sys.exit(0)

    if args.kommando == "ret-bed":
        ret_bed()
        sys.exit(0)

    if args.kommando == "hons":
        hk = getattr(args, "hons_kommando", None)
        if hk == "ny-obs":
            hons_ny_obs()
        elif hk == "ny-høne":
            hons_ny_høne()
        else:
            hons_parser.print_help()
        sys.exit(0)

    if args.kommando == "gem-data":
        gem_data(args.besked)
        sys.exit(0)

    if args.kommando == "hent-vejr":
        hent_vejr(args.år, force=args.force)
        sys.exit(0)

    if args.kommando == "watch":
        from livereload import Server
        import subprocess as _sp

        def _byg():
            _sp.run(["have", "build"])

        _server = Server()
        _server.watch("data/**/*.yaml", _byg)
        _server.watch("data/*.yaml", _byg)
        _server.watch("out/**/*.html")
        _server.serve(root="out/", port=args.port, open_url_delay=1)
        sys.exit(0)

    generer_alle(yaml_filer)



if __name__ == "__main__":
    main()
