"""Hver wizard køres én gang fra start til slut, og filen læses bagefter.

Formålet er at opdage en wizard, der er gået i stykker, fordi noget andet er
ændret. De bruges sjældent, så ellers opdages det først, når man står i haven.
"""


def test_ny_plante(have):
    have.kør("ny-plante", svar={
        "Navn (fx": "Spinat", "Sort/Kultivar": "Matador", "Placering": "Sol",
        "Farve:": "#", "Foto:": "Placeholder"})
    p = have.plante("spinat-matador")
    assert (p["navn"], p["sort"]) == ("Spinat", "Matador")


def test_ret_i_plante_yaml(have):
    have.kør("ret-i-plante-yaml", svar={
        "Søg efter plante": "nantes", "elter": [["noter"]], "oter": "Sås i sand"})
    assert have.plante("guleroedder-nantes")["noter"] == "Sås i sand"


def test_ret_foto(have, billede):
    have.kør("ret-foto", svar={
        "Hvad": "plante", "Søg efter plante": "nantes", "Sti": str(billede),
        "sti": str(billede), "icens": "eget værk", "orfatter": "Prøve"})
    foto = have.plante("guleroedder-nantes")["foto"]
    assert (have.rod / "fotos" / "planter" / foto["fil"]).exists()


def test_ny_frø(have):
    have.kør("ny-frø", svar={
        "Plante-id": "groenkaal-scarlet", "Hvorfra": "Firma", "Firmanavn": "Prøvefrø",
        "Bedst før": "2028", "Restmængde": "fuld"})
    frø = have.yaml("frø.yaml")["frø"]
    assert len(frø) == 1
    assert (frø[0]["navn"], frø[0]["firma"], frø[0]["bedst_før"]) == ("Grønkål", "Prøvefrø", 2028)


def test_nyt_bed(have):
    have.kør("nyt-bed", svar={
        "Hvilken zone-fil": "højbedshaven.yaml", "Bed-id": "bed-3", "Navn (vises": "Højbed 3",
        "navn (Enter": ["Rødder", ""], "Relativ bredde": "1.0", "Zonetype": "Simpel",
        "Søg plante": "nantes"})
    bed = have.bed("bed-3")
    assert bed["navn"] == "Højbed 3"
    assert bed["zoner"][0]["plante_id"] == "guleroedder-nantes"


def test_ret_bed_fordeler_pladsen_og_bevarer_kommentarer(have):
    have.kør("ret-bed", svar={"Hvilket område": "højbedshaven", "Hvilket bed": "bed-1",
                              "Ratio": "1:1"})
    assert [z["bredde"] for z in have.bed("bed-1")["zoner"]] == [0.5, 0.5]
    assert "skal overleve" in (have.data / "2026/højbedshaven.yaml").read_text("utf-8")


def test_plant_en_plante(have):
    have.kør("plant-en-plante", svar={
        "Hvilket område": "højbedshaven", "Hvilket bed": "bed-1",
        "Søg efter plante": "sava", "Bredde": "0.2"})
    assert have.bed("bed-1")["zoner"][-1]["plante_id"] == "kartoffel-sava"


def test_plant_en_efterafgrøde(have):
    have.kør("plant-en-plante", svar={
        "Hvilket område": "højbedshaven", "Hvilket bed": "bed-2", "Søg efter plante": "scarlet",
        "Er dette en efterafgrøde": True, "Fra hvilken måned plantes": "8",
        "Hvilken zone": "Kartofler"})
    afgrøder = have.bed("bed-2")["zoner"][0]["afgrøder"]
    assert [a["plante_id"] for a in afgrøder] == ["kartoffel-sava", "groenkaal-scarlet"]


def test_ret_en_plante(have):
    have.kør("ret-en-plante", svar={
        "Hvilket område": "højbedshaven", "Hvilket bed": "bed-1", "Hvilken zone": "Gulerødder",
        "Zone-navn": "Rødder", "Skift plante": True, "Søg efter plante": "sava"})
    zone = have.bed("bed-1")["zoner"][1]
    assert (zone["navn"], zone["plante_id"]) == ("Rødder", "kartoffel-sava")


def test_riv_en_plante_op(have):
    have.kør("riv-en-plante-op", svar={
        "Hvilket område": "højbedshaven", "Hvilket bed": "bed-1", "Hvilken zone": "Gulerødder",
        "?": True})
    assert [z["navn"] for z in have.bed("bed-1")["zoner"]] == ["Kål"]


def test_ny_entry_og_ret_entry(have, billede):
    have.kør("ny-entry", svar={
        "Dato": "2026-07-04", "Zone:": "hoejbede", "Planter": [["guleroedder-nantes"]],
        "Tekst:": "Første gulerødder", "Foto": str(billede)})
    sti = have.data / "2026/entries/sektioner/2026-07-04-hoejbede.md"
    assert "Første gulerødder" in sti.read_text("utf-8")
    assert (have.rod / "fotos/entries/2026/thumbs/2026-07-04-hoejbede.jpg").exists()
    assert "Første gulerødder" in (have.rod / "out/2026/hoejbede.html").read_text("utf-8")

    have.kør("ret-entry", svar={"ype": "dagbog", "Hvad": "dagbog", "Vælg entry": "2026-07-04",
                                "ekst": "Store gulerødder"})
    assert "Store gulerødder" in sti.read_text("utf-8")


def test_ny_høne_og_observationer(have):
    have.kør("hons", "ny-høne", svar={"Navn": "Nyx", "Race": "Araucana", "Farve": "grå"})
    assert "Nyx" in [d.get("navn") for d in have.yaml("dyr.yaml")]

    have.kør("hons", "ny-obs", svar={"Hvilken type": "æglægning", "Dato": "2026-08-04",
                                     "Antal æg": "3"})
    sti = next((have.data / "2026/entries/hons").glob("2026-08-04-*.yaml"))
    assert "æg: 3" in sti.read_text("utf-8")

    have.kør("ret-entry", svar={"ype": "hons", "Hvad": "hons", "Vælg entry": "2026-08-04",
                                "Antal æg": "4"})
    assert "æg: 4" in sti.read_text("utf-8")


def test_wizard_kan_arbejde_på_et_kommende_år(have):
    """HAVEN_AAR: planlæg næste år, uden at siden skifter."""
    have.kør("nyt-år", 2027, svar={"Er du sikker": True})
    have.kør("riv-en-plante-op", HAVEN_AAR="2027", svar={
        "Hvilket område": "højbedshaven", "Hvilket bed": "bed-1", "Hvilken zone": "Gulerødder",
        "?": True})
    assert len(have.bed("bed-1", 2027)["zoner"]) == 1
    assert len(have.bed("bed-1", 2026)["zoner"]) == 2
