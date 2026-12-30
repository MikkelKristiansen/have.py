"""have check — dens exitkode bestemmer, om apps-mk må udgive."""


def test_en_have_uden_fejl_giver_0(have):
    have.kør("check")


def test_fejl_giver_exitkode_1(have):
    sti = have.data / "planter.yaml"
    sti.write_text(sti.read_text("utf-8").replace("- id: aebletrae", "- xid: aebletrae"), "utf-8")
    have.kør("check", forventet=1)


def test_sædskifte_regnes_pr_bed(have):
    """Kål i Højbed 1 og derefter i Højbed 2 er i orden, selv om filen er den samme."""
    have.kør("nyt-år", 2027, svar={"Er du sikker": True})
    advarsel = "både i 2026 og 2027"
    ud = have.kør("check", HAVEN_AAR="2027")
    assert f"Højbed 1: kål {advarsel}" in ud
    assert f"Højbed 2: kartofler/tomater {advarsel}" in ud

    sti = have.data / "2027/højbedshaven.yaml"
    tekst = sti.read_text("utf-8")
    tekst = (tekst.replace("groenkaal-scarlet", "X").replace("kartoffel-sava", "groenkaal-scarlet")
             .replace("X", "kartoffel-sava"))
    sti.write_text(tekst, "utf-8")
    assert advarsel not in have.kør("check", HAVEN_AAR="2027")
