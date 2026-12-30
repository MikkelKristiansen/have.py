"""Bygget: alle år, altid fra bunden."""


def _skift_år(have, år):
    sti = have.rod / "haven.yaml"
    sti.write_text(sti.read_text("utf-8").replace("aktivt_år: 2026", f"aktivt_år: {år}"), "utf-8")


def _to_år(have):
    have.kør("nyt-år", 2027, svar={"Er du sikker": True})
    _skift_år(have, 2027)


def test_arkivår_bygges_fra_en_tom_mappe(have, tmp_path):
    """out/ er aldrig en kilde: et nyt sted skal have samme sider som det gamle."""
    _to_år(have)
    have.kør("build")
    have.kør("build", HAVEN_UD=str(tmp_path / "andet"))

    def sider(rod):
        return {str(p.relative_to(rod)): p.read_text("utf-8") for p in rod.rglob("*.html")}
    første = sider(have.rod / "out")
    assert første == sider(tmp_path / "andet")
    assert {"2026/index.html", "2027/index.html", "planter.html"} <= set(første)


def test_hønsesiden_ser_ens_ud_i_arkivet(have):
    """Arkivet tegnede engang hønsesiden med planteskabelonen."""
    mappe = have.data / "2026/entries/hons"
    mappe.mkdir(parents=True)
    (mappe / "2026-08-04-aeglaegning.yaml").write_text(
        "dato: '2026-08-04'\ntype: æglægning\næg: 7\n", "utf-8")
    _to_år(have)
    have.kør("build")
    assert "7 æg i 2026" in (have.rod / "out/2026/hons.html").read_text("utf-8")


def test_planlagt_år_vises_ikke_på_sitet(have):
    """Et nyt år er kun en plan, indtil aktivt_år skiftes — ingen døde links i menuen."""
    have.kør("nyt-år", 2027, svar={"Er du sikker": True})
    have.kør("build")
    assert not (have.rod / "out/2027").exists()
    for side in (have.rod / "out").rglob("*.html"):
        assert "/2027/" not in side.read_text("utf-8"), side
