"""Fælles for testene: en lille prøvehave og en måde at køre have på.

haven.config læser HAVEN_ROOTDIR, når det importeres. Derfor køres alt i en ny
proces mod en frisk kopi af tests/prøvehave.
"""
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

_ROD = Path(__file__).parent.parent
_PRØVEHAVE = Path(__file__).parent / "prøvehave"

# Tests, der importerer haven direkte, skal heller aldrig ramme den rigtige have.
os.environ["HAVEN_ROOTDIR"] = str(_PRØVEHAVE)

# En falsk questionary: svarene slås op på en bid af spørgsmålet. Et spørgsmål uden
# svar får standardværdien; har det ingen, fejler testen. Valg og validering tjekkes
# som i den rigtige, så en test ikke kan svare noget, brugeren ikke kunne.
_FALSK_QUESTIONARY = textwrap.dedent('''
    import json, sys, types
    _svar = {k: list(v) if isinstance(v, list) else [v] for k, v in json.loads(sys.argv[1]).items()}

    class Choice:
        def __init__(self, title, value=None, checked=False, **_):
            self.title, self.value, self.checked = title, title if value is None else value, checked

    class _Spørgsmål:
        def __init__(self, svar): self._svar = svar
        def ask(self): return self._svar

    _MANGLER = object()

    def _slå_op(tekst, standard):
        for bid, liste in _svar.items():
            if bid in tekst and liste:
                return liste.pop(0)
        if standard is _MANGLER:
            raise AssertionError(f"Testen har intet svar til: {tekst!r}")
        return standard

    def text(tekst, default="", validate=None, **_):
        svar = _slå_op(tekst, default)
        if validate and validate(svar) is not True:
            raise AssertionError(f"{svar!r} afvist til {tekst!r}: {validate(svar)}")
        return _Spørgsmål(svar)

    def confirm(tekst, default=True, **_):
        return _Spørgsmål(_slå_op(tekst, default))

    def _værdier(choices):
        return [(c.title, c.value) if isinstance(c, Choice) else (c, c) for c in choices]

    def _vælg(tekst, choices, svar):
        for titel, værdi in _værdier(choices):
            if svar == værdi or (isinstance(svar, str) and svar in str(titel)):
                return værdi
        raise AssertionError(f"{svar!r} kan ikke vælges i {tekst!r}: {_værdier(choices)}")

    def select(tekst, choices, **_):
        return _Spørgsmål(_vælg(tekst, choices, _slå_op(tekst, _MANGLER)))

    def checkbox(tekst, choices, **_):
        svar = _slå_op(tekst, None)
        if svar is None:
            return _Spørgsmål([c.value for c in choices if getattr(c, "checked", False)])
        return _Spørgsmål([_vælg(tekst, choices, s) for s in svar])

    def autocomplete(tekst, choices, default="", validate=None, **_):
        return text(tekst, default, validate)

    _m = types.ModuleType("questionary")
    _m.__dict__.update(Choice=Choice, text=text, confirm=confirm, select=select,
                       checkbox=checkbox, autocomplete=autocomplete)
    sys.modules["questionary"] = _m
    sys.argv = ["have", *sys.argv[2:]]
    from haven.cli import main
    main()
''')


class Have:
    """En midlertidig kopi af prøvehaven."""

    def __init__(self, rod: Path):
        self.rod = rod
        self.data = rod / "data"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("HAVEN_")}
        self.env.update(HAVEN_ROOTDIR=str(rod), PYTHONPATH=str(_ROD))

    def kør(self, *args, svar: dict | None = None, forventet: int = 0,
            cwd: Path | None = None, **env):
        """Kør 'have <args>'. Med svar={bid af spørgsmål: svar} besvares wizarden."""
        cmd = ([sys.executable, "-m", "haven.cli"] if svar is None
               else [sys.executable, "-c", _FALSK_QUESTIONARY, json.dumps(svar)])
        r = subprocess.run([*cmd, *map(str, args)], cwd=cwd or self.rod,
                           env={**self.env, **env}, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL)
        assert r.returncode == forventet, (
            f"have {' '.join(map(str, args))} gav {r.returncode}:\n{r.stdout}\n{r.stderr}")
        return r.stdout

    def yaml(self, sti: str):
        return yaml.safe_load((self.data / sti).read_text(encoding="utf-8"))

    def bed(self, bed_id: str, år: int = 2026) -> dict:
        return next(b for b in self.yaml(f"{år}/højbedshaven.yaml")["bede"] if b["id"] == bed_id)

    def plante(self, plante_id: str) -> dict:
        return next(p for p in self.yaml("planter.yaml")["planter"] if p["id"] == plante_id)


@pytest.fixture
def have(tmp_path) -> Have:
    rod = tmp_path / "haven"
    shutil.copytree(_PRØVEHAVE, rod)
    for mappe in ("planter", "dyr", "frø", "entries/2026"):
        (rod / "fotos" / mappe).mkdir(parents=True)
    return Have(rod)


@pytest.fixture
def billede(tmp_path) -> Path:
    from PIL import Image
    sti = tmp_path / "foto.jpg"
    Image.new("RGB", (900, 600), "green").save(sti)
    return sti
