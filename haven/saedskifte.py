"""haven.saedskifte — hvilke tunge plantefamilier stod i hvilket bed?

Sædskifte handler om jorden, og jorden hører til det enkelte bed. Står kålen i
Højbed 4 det ene år og i Højbed 3 det næste, er alt i orden, selv om begge
ligger i filen højbedshaven.yaml. Derfor sammenlignes bed for bed.

Bruges af have check (advarsler), have nyt-år (overblik) og have gennemgang vis.
"""

from dataclasses import dataclass

from .indlaes import load_bed_yaml
from .kontekst import DATA_MAPPE, PLANTE_DB, TUNGE_FAMILIER

__all__ = ["Bedfamilier", "tunge_familier", "gengangere"]


@dataclass(frozen=True)
class Bedfamilier:
    navn: str                  # fx "Højbed 4"
    familier: frozenset[str]   # kun de tunge, fx {"Brassicaceae"}

    @property
    def etiketter(self) -> list[str]:
        return [TUNGE_FAMILIER[f] for f in sorted(self.familier)]


def tunge_familier(år: int) -> dict[tuple[str, str], Bedfamilier]:
    """Alle bede i data/<år>/ med deres tunge familier.

    Nøglen er (områdets html_navn, bedets id): id'et er det samme fra år til
    år, og "bed-1" kan findes i flere områder. Forudsætter, at PLANTE_DB er fyldt.
    """
    resultat = {}
    for sti in sorted((DATA_MAPPE.parent / str(år)).glob("*.yaml")):
        data = load_bed_yaml(sti)
        område = (data.get("meta") or {}).get("html_navn", sti.stem)
        for bed in data.get("bede") or []:
            familier = {(PLANTE_DB.get(a.get("plante_id")) or {}).get("familie")
                        for zone in bed.get("zoner") or []
                        for a in zone.get("afgrøder") or []}
            bed_id = bed.get("id", "")
            resultat[(område, bed_id)] = Bedfamilier(bed.get("navn", bed_id),
                                                     frozenset(familier & set(TUNGE_FAMILIER)))
    return resultat


def gengangere(forrige_år: int, år: int) -> list[Bedfamilier]:
    """Bede, hvor samme tunge familie står begge år."""
    før = tunge_familier(forrige_år)
    fund = []
    for nøgle, bed in tunge_familier(år).items():
        fælles = bed.familier & før[nøgle].familier if nøgle in før else frozenset()
        if fælles:
            fund.append(Bedfamilier(bed.navn, fælles))
    return fund
