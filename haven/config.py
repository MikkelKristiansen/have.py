"""Config-loader for haven.

Stiller load_config() til rådighed for både have.py og scripts/.
Finder haven.yaml relativt til denne fils placering, ikke til cwd.
"""

from pathlib import Path
import os
import yaml

PROJECT_ROOT = Path(os.environ.get("HAVEN_ROOTDIR", str(Path(__file__).parent.parent))).resolve()
CONFIG_FIL = PROJECT_ROOT / "haven.yaml"


def load_config() -> dict:
    if not CONFIG_FIL.exists():
        raise FileNotFoundError(
            f"haven.yaml ikke fundet på {CONFIG_FIL}. "
            f"Opret den i projektroden — se README.md for skema."
        )
    with open(CONFIG_FIL, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    # HAVEN_AAR=2028 have plant-en-plante: arbejd på et kommende år, uden at
    # siden skifter (det gør aktivt_år i haven.yaml, som alle maskiner deler).
    if os.environ.get("HAVEN_AAR"):
        config["aktivt_år"] = int(os.environ["HAVEN_AAR"])
    return config


def data_mappe(config: dict) -> Path:
    return PROJECT_ROOT / config["stier"]["data"] / str(config["aktivt_år"])


def out_rod(config: dict) -> Path:
    """Mappen, sitet bygges i. HAVEN_UD vinder over stier.out i haven.yaml, så
    apps-mk kan bygge direkte til den mappe, have.mkuv.dk vises fra."""
    ud = os.environ.get("HAVEN_UD")
    return Path(ud).resolve() if ud else PROJECT_ROOT / config["stier"]["out"]


def out_mappe(config: dict) -> Path:
    return out_rod(config) / str(config["aktivt_år"])


def sti(config: dict, navn: str) -> Path:
    return PROJECT_ROOT / config["stier"][navn]
