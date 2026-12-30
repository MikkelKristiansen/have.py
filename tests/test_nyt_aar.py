"""Tests af 'have nyt-år' — det, der kun kører én gang om året.

Fejl her opdages ellers først i januar, og så på de rigtige data.
"""
from ruamel.yaml import YAML

JA = {"Er du sikker": True}


def test_nyt_år_fra_anden_mappe_skriver_i_projektet(have, tmp_path):
    """Det nye år skal lande i projektets data/, uanset hvor man står."""
    andet_sted = tmp_path / "andet-sted"
    andet_sted.mkdir()

    have.kør("nyt-år", 2027, svar=JA, cwd=andet_sted)

    assert have.yaml("2027/almanak.yaml")["meta"]["år"] == 2027
    assert (have.rod / "fotos/entries/2027").is_dir()
    assert not list(andet_sted.iterdir())


def test_nyt_år_tager_ikke_vejret_med(have):
    """Ellers springer 'have hent-vejr' månederne over (de har jo 'daglige'),
    og det nye år viser det gamle års vejr — tavst.
    """
    ryaml = YAML()
    sti = have.data / "2026/almanak.yaml"
    alm = ryaml.load(sti.read_text("utf-8"))
    alm["temperatur"] = {"januar": {"middel": -0.5, "daglige": {"middel": [-0.5]}}}
    with open(sti, "w", encoding="utf-8") as f:
        ryaml.dump(alm, f)

    have.kør("nyt-år", 2027, svar=JA)

    assert "temperatur" not in have.yaml("2027/almanak.yaml")
    assert "temperatur" in have.yaml("2026/almanak.yaml")


def test_nyt_år_afviser_eksisterende_år_før_spørgsmålet(have):
    (have.data / "2027").mkdir()
    ud = have.kør("nyt-år", 2027, svar={}, forventet=1)
    assert "findes allerede" in ud


def test_nyt_år_viser_hvor_de_tunge_familier_stod(have):
    ud = have.kør("nyt-år", 2027, svar=JA)
    assert "Højbed 1: kål" in ud
    assert "Højbed 2: kartofler/tomater" in ud
