"""Tests af 'have gennemgang' — årsgennemgangen, der kører over flere uger.

Det vigtigste løfte er, at Mikkels tekst aldrig overskrives: 'opret' kan
køres igen og igen. Dernæst at status kun udledes af filernes indhold.
"""


def test_opret_overskriver_aldrig(have):
    rod, år = have.rod, 2026
    have.kør("gennemgang", "opret")

    mappe = rod / "data" / str(år) / "gennemgang"
    sorter = sorted((mappe / "sorter").glob("*.md"))
    bede = sorted((mappe / "bede").glob("*.md"))
    assert sorter and bede
    erfaringer = rod / "data" / "erfaringer.md"
    assert f"## {år}" in erfaringer.read_text(encoding="utf-8")

    egen_tekst = "---\nplante_id: x\ndom: gentag\n---\nMin egen tekst\n"
    sorter[0].write_text(egen_tekst, encoding="utf-8")
    erfaringer.write_text(f"# Erfaringer\n\n## {år}\n\nForspir i februar.\n",
                          encoding="utf-8")

    ud = have.kør("gennemgang", "opret")

    assert "intet oprettet" in ud
    assert sorter[0].read_text(encoding="utf-8") == egen_tekst
    assert erfaringer.read_text(encoding="utf-8").count(f"## {år}") == 1


def test_status_følger_filernes_indhold(have):
    rod, år = have.rod, 2026
    have.kør("gennemgang", "opret")
    mappe = rod / "data" / str(år) / "gennemgang"
    sort, anden = sorted((mappe / "sorter").glob("*.md"))[:2]
    bed = sorted((mappe / "bede").glob("*.md"))[0]

    sort.write_text(sort.read_text(encoding="utf-8").replace("dom:", "dom: gentag", 1),
                    encoding="utf-8")
    anden.write_text(anden.read_text(encoding="utf-8").replace("dom:", "dom: måske", 1),
                     encoding="utf-8")
    bed.write_text(bed.read_text(encoding="utf-8").replace("færdig: false", "færdig: true"),
                   encoding="utf-8")

    ud = have.kør("gennemgang")

    assert f"✅ {sort.stem}" in ud
    assert f"✅ {bed.stem}" in ud
    assert "ukendt dom: måske" in ud
    assert "Erfaringer: · ikke skrevet" in ud


def test_år_før_underkommandoen_gælder(have):
    """'--år' før 'opret' må ikke overskrives af underkommandoens standard."""
    rod, år = have.rod, 2026
    ud = have.kør("gennemgang", "--år", str(år + 5), "opret", forventet=1)
    assert f"ingen data for {år + 5}" in ud
    assert not (rod / "data" / str(år) / "gennemgang").exists()
    assert not (rod / "data" / "erfaringer.md").exists()


def test_vis_ukendt_navn_fejler(have):
    rod, år = have.rod, 2026
    ud = have.kør("gennemgang", "vis", "findes-ikke", forventet=1)
    assert "hverken et bed eller en sort" in ud


def test_dom_ukendt_sort_fejler(have):
    rod, år = have.rod, 2026
    ud = have.kør("gennemgang", "dom", "findes-ikke", forventet=1)
    assert "ikke en sort" in ud


_SKABELON = (
    "---\n"
    "plante_id: hvidloeg\n"
    "dom:              # gentag | skift-sort | drop | flyt\n"
    "                  # flerårige: behold | beskær | forny | fjern\n"
    "erstat_med:       # plante_id — kun ved skift-sort\n"
    "skadedyr: []      # id'er fra skadedyr.yaml\n"
    "køb: []\n"
    "---\n\n"
    "# Hvidløg 2026\n\n"
    "dom: dette er min tekst, ikke frontmatter\n"
)


def test_sæt_felter_rører_kun_feltet(tmp_path):
    """sæt_felter er ren filbehandling, så den testes i processen."""
    from haven.gennemgang.filer import læs, sæt_felter
    sti = tmp_path / "hvidloeg.md"
    sti.write_text(_SKABELON, encoding="utf-8")

    sæt_felter(sti, {"dom": "skift-sort", "erstat_med": "hvidloeg-thermidrome"})

    fm, tekst = læs(sti)
    assert fm["dom"] == "skift-sort"
    assert fm["erstat_med"] == "hvidloeg-thermidrome"
    assert fm["skadedyr"] == [] and fm["køb"] == []
    ny = sti.read_text(encoding="utf-8")
    assert "dom: skift-sort   # gentag | skift-sort | drop | flyt\n" in ny
    assert "# flerårige: behold" in ny
    assert tekst == _SKABELON.split("---\n", 2)[2]   # teksten er urørt

    # Ny dom rydder erstat_med igen.
    sæt_felter(sti, {"dom": "gentag", "erstat_med": None})
    fm, _ = læs(sti)
    assert fm["dom"] == "gentag" and fm["erstat_med"] is None
    assert "erstat_med:       # plante_id" in sti.read_text(encoding="utf-8")


def test_sæt_felter_tilføjer_manglende_felt(tmp_path):
    from haven.gennemgang.filer import læs, sæt_felter
    sti = tmp_path / "x.md"
    sti.write_text("---\nplante_id: x\n---\nTekst\n", encoding="utf-8")
    sæt_felter(sti, {"dom": "drop"})
    fm, tekst = læs(sti)
    assert fm == {"plante_id": "x", "dom": "drop"}
    assert tekst == "Tekst\n"
