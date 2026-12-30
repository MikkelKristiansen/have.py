"""Import af indlæg fra dagbog.mkuv.dk."""
import shutil


def _indlæg(have, navn, **felter):
    inbox = have.rod / "inbox"
    (inbox / navn).mkdir(parents=True)
    (inbox / navn / "entry.yaml").write_text(
        "".join(f'{k}: "{v}"\n' for k, v in felter.items()), "utf-8")
    with open(have.rod / "haven.yaml", "a", encoding="utf-8") as f:
        f.write(f"inbox: {{sti: '{inbox}'}}\n")
    return inbox


def test_indlæg_havner_i_datoens_år(have, billede):
    """Skrevet 30. december, importeret efter årsskiftet."""
    have.kør("nyt-år", 2027, svar={"Er du sikker": True})
    inbox = _indlæg(have, "2026-12-30_1200", type="dagbog", dato="2026-12-30",
                    zone="hoejbede", tekst="Sidste grønkål")
    shutil.copy(billede, inbox / "2026-12-30_1200" / "01.jpg")
    with open(inbox / "2026-12-30_1200" / "entry.yaml", "a", encoding="utf-8") as f:
        f.write("fotos: [01.jpg]\n")

    have.kør("hent-inbox", "--skriv", HAVEN_AAR="2027")

    navn = "2026-12-30-hoejbede"
    assert (have.data / f"2026/entries/sektioner/{navn}.md").exists()
    assert (have.rod / f"fotos/entries/2026/{navn}.jpg").exists()
    assert "Sidste grønkål" in (have.rod / "out/2026/hoejbede.html").read_text("utf-8")
    assert not list(inbox.iterdir())


def test_indlæg_før_nyt_år_er_kørt_bliver_i_det_aktive_år(have):
    _indlæg(have, "2027-01-02_0900", type="dagbog", dato="2027-01-02",
            zone="hoejbede", tekst="Frost")
    have.kør("hent-inbox", "--skriv")
    assert (have.data / "2026/entries/sektioner/2027-01-02-hoejbede.md").exists()


def test_ødelagt_indlæg_bliver_liggende_og_giver_fejl(have):
    inbox = _indlæg(have, "2026-06-01_0900", type="dagbog")
    have.kør("hent-inbox", "--skriv", forventet=1)
    assert len(list(inbox.iterdir())) == 1
