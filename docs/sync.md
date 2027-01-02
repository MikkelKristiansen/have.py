# Synkronisering og udgivelse

have-mappen (kode, `data/` og `fotos/`) holdes ens af **Syncthing**. Tre
maskiner bruger den:

| Maskine | Hvordan den ser mappen | Rolle |
|---|---|---|
| **x1** (laptop) | egen kopi via Syncthing | redigerer; committer kode **og** data |
| **x270** (laptop) | egen kopi via Syncthing | redigerer; committer kode |
| **apps-mk** (container på Proxmox) | Syncthing-knudens mappe direkte, som `/srv/have.py` | dagbogs-appen og udgivelsen |

En ændring ét sted dukker automatisk op de andre steder.

## Hvad der ikke synkes

| | Hvorfor |
|---|---|
| `out/` | hver maskine bygger sin egen; ellers skriver to i de samme filer |
| `.venv`, `__pycache__` | hører til den enkelte maskine |
| `.git` | hver maskine har sin egen; ellers skriver flere i den på én gang, og det giver konflikter |

Reglerne står i `.stignore-faelles` i roden af synosync.

## Udgivelsen

Siden ligger på **https://have.mkuv.dk** og kan ses hjemme og via VPN. Kun
apps-mk udgiver, og det sker af sig selv hvert 10. minut:

- **Nye indlæg** fra dagbog.mkuv.dk importeres og udgives med det samme.
- **Ændrede filer** udgives, når de har været i ro mellem to kørsler.
- **Finder `have check` en fejl**, bliver siden stående, og dagbog.mkuv.dk
  viser det øverst på forsiden.

På laptoppen bruges `have build` eller `have watch` til at se resultatet før
de andre. `have deploy` er ikke nødvendig.

Script og systemd-units ligger i have_inbox-repoet, mappen `deploy/`.

## Versionering

- **Kode:** egen git-server, spejlet til GitHub. Der pushes kun til egen server.
  Filerne synkes, men det gør commits ikke. Har den anden laptop committet og
  pushet, så kør `git fetch && git reset origin/main` (aldrig `--hard`), før du
  selv committer.
- **Data:** `data/` er sit eget, **private** git-repo. Gem med
  `have gem-data [besked]` på x1. Indlæg, som apps-mk har importeret, kommer
  med ved næste `gem-data`.
- **Fotos:** ikke i git. Sikres af backuppen af synosync.

## Flere skribenter på data

Både laptoppene og apps-mk skriver i `data/`. Retter to maskiner den *samme fil*,
før de har synket, laver Syncthing en kopi med `sync-conflict` i navnet i stedet
for at tabe noget.
