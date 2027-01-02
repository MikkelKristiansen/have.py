"""have hent-vejr mod en falsk Open-Meteo, der svarer for præcis de dage, der bliver spurgt om."""
import os
import textwrap

from .conftest import _ROD

_FALSK_REQUESTS = textwrap.dedent('''
    import datetime

    class RequestException(Exception):
        pass

    class _Svar:
        ok = True
        def __init__(self, daily): self._daily = daily
        def json(self): return {"daily": self._daily}

    def get(url, params, timeout):
        fra = datetime.date.fromisoformat(params["start_date"])
        til = datetime.date.fromisoformat(params["end_date"])
        dage = [fra + datetime.timedelta(days=n) for n in range((til - fra).days + 1)]
        tal = [float(d.year) for d in dage]      # så man kan se, hvilket år en dag er fra
        return _Svar({"time": [d.isoformat() for d in dage], "temperature_2m_max": tal,
                      "temperature_2m_min": tal, "temperature_2m_mean": tal,
                      "precipitation_sum": tal})
''')


def test_force_for_et_gammelt_år_stopper_ved_årets_udgang(have, tmp_path):
    """Månederne samles efter navn. Hentes der dage fra året efter, havner de i
    det gamle års januar.
    """
    falsk = tmp_path / "falsk"
    falsk.mkdir()
    (falsk / "requests.py").write_text(_FALSK_REQUESTS, encoding="utf-8")

    with open(have.rod / "haven.yaml", "a", encoding="utf-8") as f:
        f.write("\nlokation: {breddegrad: 56.0, længdegrad: 10.0}\n")

    have.kør("hent-vejr", "--år", 2026, "--force",
             PYTHONPATH=os.pathsep.join([str(falsk), str(_ROD)]))

    vejr = have.yaml("2026/almanak.yaml")["temperatur"]
    assert len(vejr) == 12
    assert len(vejr["december"]["daglige"]["middel"]) == 31
    assert vejr["januar"]["daglige"]["middel"] == [2026.0] * 31
