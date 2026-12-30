# have.py

Et personligt haveprogram. Planter, bede, dagbog og høns står i tekstfiler, og
programmet laver dem om til en hjemmeside. Skrevet til én have og én bruger;
koden ligger frit fremme, men der er ingen vejledning til at sætte den op hos
andre.

## Daglig brug

Siden opdaterer sig selv. Ret en fil, eller skriv i dagbogen på telefonen, så er
det på siden kort efter (se [docs/sync.md](docs/sync.md)).

```bash
have build              # byg siden på laptoppen, så du kan se den i out/
have watch              # byg automatisk, hver gang du gemmer
have check              # find fejl i filerne
have gem-data           # gem havens data i git
```

## Kommandoer, der spørger sig frem

```bash
have ny-plante          have ret-i-plante-yaml   have ret-foto     have ny-frø
have nyt-bed            have ret-bed
have plant-en-plante    have ret-en-plante       have riv-en-plante-op
have ny-entry           have ret-entry
have hons ny-høne       have hons ny-obs
```

De viser altid, hvad de vil skrive, før de gemmer. `have --help` viser resten.

## Når året er gået

[docs/aarsskifte.md](docs/aarsskifte.md): fra gennemgang til ny plan, trin for trin.

## Filerne

| Fil | Indhold |
|-----|-------------|
| `data/planter.yaml` | alle sorter med kalender, afstand og foto |
| `data/{år}/{område}.yaml` | bedene i et område, og hvad der står i dem |
| `data/{år}/almanak.yaml` | årets opgaver og vejr |
| `data/{år}/entries/` | dagbogen |
| `data/{år}/gennemgang/`, `data/erfaringer.md` | årsgennemgangen |
| `data/frø.yaml`, `data/dyr.yaml` | frølager og hønseregister |
| `haven.yaml` | indstillinger, bl.a. `aktivt_år` |

Alle felter står i [docs/skema.md](docs/skema.md).

## Udvikling

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

Testene bruger en lille prøvehave i `tests/prøvehave/` og rører aldrig den rigtige.

## Licens

`LICENSE` (kode, MIT) og `LICENSE-INDHOLD.md` (indhold, CC BY 4.0).
