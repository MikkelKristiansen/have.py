# Årsskiftet, trin for trin

Fra det gamle år til en ny plan. Alt kan gøres i terminalen uden hjælp.
Eksemplet går fra 2027 til 2028.

## 1. Se tilbage (november-december)

```bash
have gennemgang opret       # laver en fil pr. bed og pr. sort
have gennemgang             # hvad mangler, og hvad er det næste?
have gennemgang vis nantes  # alt, hvad data ved om en sort eller et bed
have gennemgang dom nantes  # gentag, skift sort, drop eller flyt
```

Skriv det, der stadig er rigtigt om fem år, i `data/erfaringer.md`.

## 2. Opret det nye år

```bash
have nyt-år 2028
```

Bedene kopieres, som de stod. Til sidst vises, hvor kål og kartofler/tomater
stod, så du kan flytte dem. Siden viser stadig 2027.

## 3. Læg planen

Sæt `HAVEN_AAR=2028` foran, så retter kommandoerne det nye år i stedet for det
gamle:

```bash
HAVEN_AAR=2028 have riv-en-plante-op    # fjern det, der ikke skal igen
HAVEN_AAR=2028 have plant-en-plante     # sæt det nye ind
HAVEN_AAR=2028 have ret-bed             # fordel pladsen
HAVEN_AAR=2028 have check               # sædskifte og stavefejl
```

En ny sort skal først findes i kataloget: `have ny-plante`.

## 4. Frø

Se frølageret på siden, og sammenlign med planen. Når de nye frø er kommet:

```bash
have ny-frø
```

## 5. Skift år

Ret `aktivt_år: 2028` i `haven.yaml`. Så skifter siden af sig selv, og 2027
flytter i arkivet. Dagbogsindlæg gemmes under det år, de er dateret, også hvis
de først kommer med efter skiftet.

```bash
have gem-data "2028: planen er klar"
have hent-vejr --år 2027      # i januar: resten af det gamle års vejr
```
