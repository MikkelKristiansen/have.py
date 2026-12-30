"""haven.wizards — de interaktive kommandoer, én fil pr. emne.

    planter.py      have ny-plante
    ret_plante.py   have ret-i-plante-yaml
    foto.py         have ret-foto
    froe.py         have ny-frø
    bede.py         have nyt-bed, have ret-bed
    plant_i_bed.py  have plant-en-plante, ret-en-plante, riv-en-plante-op
    dagbog.py       have ny-entry, have ret-entry
    hoens.py        have hons ny-høne, have hons ny-obs

En wizard spørger, viser hvad den vil skrive, og retter så én YAML-fil. Alt,
der skal kunne køre uden en person ved tastaturet, bor lavere nede (fx entries).
"""

from .bede import nyt_bed, ret_bed
from .dagbog import ny_entry, ret_entry
from .foto import ret_foto
from .froe import wizard_ny_frø
from .hoens import hons_ny_høne, hons_ny_obs
from .plant_i_bed import plant_en_plante, ret_en_plante, riv_en_plante_op
from .planter import ny_plante
from .ret_plante import ret_i_plante_yaml

__all__ = [
    "ny_plante", "ret_i_plante_yaml", "ret_foto", "wizard_ny_frø",
    "nyt_bed", "ret_bed", "plant_en_plante", "ret_en_plante", "riv_en_plante_op",
    "ny_entry", "ret_entry", "hons_ny_høne", "hons_ny_obs",
]
