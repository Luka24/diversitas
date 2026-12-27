# Načrt: vse možnosti še enkrat, ocenjene na zadnjih petih letih

Zapisano 2026-12-14, PRED prvim zagonom. Merila v delu 4 se po pogledu na
rezultate ne spreminjajo.

## 0. Zakaj na novo

Trg se je spremenil. Ocene na celi zgodovini nosita dve epizodi (kripto zima
2018, bikovski leti 2020–21). Po juniju 2023 je MIX+V90 enak današnji
strategiji, razvrstitev kandidatov iz starejših let pa ne napove razvrstitve v
novejših (Spearman okoli 0).

Še en razlog: cilj volatilnosti 90 % je bil umerjen na nekdanjo volatilnost.
Od decembra 2021 je mediana 60-dnevne volatilnosti BTC 47 %, ETH 65 %, BNB 51 %,
SOL 84 %, LINK 82 %, HYPE 98 %. V90 v teh letih pri BTC, ETH in BNB ni posegel
niti en dan, pri SOL, LINK in HYPE v 18–36 % dni v trendu.

## 1. Okna

Signal se računa na celi zgodovini (ogrevanje), ocenjuje pa samo na oknu.

| okno | od | do | namen |
|---|---|---|---|
| **glavno, 5 let** | 2021-12-01 | 2026-11-21 | odločitev |
| prva polovica | 2021-12-01 | 2024-05-31 | izbira |
| druga polovica | 2024-06-01 | 2026-11-21 | preverba izbire |
| svež | 2026-11-22 | danes | samo poročano |

Pet let vsebuje en medvedji trg (2022), en bikovski (2023–24) in eno padajoče
obdobje (2025–26). Faze znotraj okna datiram z isto metodo kot prej
(Bry-Boschan na BTC) in jih poročam posebej.

## 2. Možnosti

Vse na isti knjigi (BTC 50 %, alti po 10 %, 0,30 % na stran), isti motor.

| skupina | različice |
|---|---|
| A osnova | današnja (binarna, lastni signal) |
| B velikost pozicije | ciljanje volatilnosti 40, 50, 60, 70, 90 %; relativno ciljanje: vsak kovanec na svojo dolgoročno mediano volatilnosti (brez prostega parametra) |
| C vir signala za alte | lasten, BTC, lasten ALI BTC, lasten IN BTC, MIX (povprečje), H5 |
| D vstopi | H1–H4 (HEDGED 50 %), H5v (zgodnji vstop po BTC), premor 0 / 15 dni, potrditev 1 / 3 dni |
| E izstopi | dni pod pasom 1–5, dno 0 / 5 / 10 % |
| F knjiga | uteži 50/10 proti enakim proti trem sredstvom; mesečno uravnavanje proti nikoli |
| G kombinacije | najboljša iz B z najboljšo iz C, samo če sta obe posamič sprejemljivi |

Skupaj okoli 35 različic. Vse štejem kot preizkuse.

## 3. Merila in preverjanja

**Merila na vsakem oknu:** letni donos, najhujši padec, Calmar, Sortino, Ulcer,
najslabših 12 mesecev, najdlje pod vrhom, promet in stroški, izpostavljenost.
Plus vsako leto posebej in vsaka faza posebej.

**Preverjanja:**

1. **Izbira v prvi polovici, preverba v drugi.** Ali kar je najboljše v prvi
   polovici, ostane nad osnovo v drugi.
2. **Drseča izbira.** Vsako leto izberem najboljšo možnost po zadnjih dveh letih
   in jo uporabim naslednje leto. Ali ta postopek premaga osnovo. To je
   najbližje temu, kar bi počeli v živo.
3. **Kovanci izven knjige** (43, tudi propadli), samo zadnjih pet let, s skupnim
   bootstrapom po času.
4. **Popravek za iskanje** (test resničnosti) čez vse različice.
5. **Enaka izpostavljenost**: vsaka možnost, ki poveča ali zmanjša čas v trgu,
   se primerja tudi z osnovo, skalirano na enako izpostavljenost.

## 4. Merilo za odločitev, zapisano vnaprej

Možnost se priporoči, če na glavnem oknu velja vse:

1. Calmar višji od osnove in najhujši padec ni globlji,
2. letni donos ni nižji za več kot 2 točki,
3. v obeh polovicah ista smer (Calmar višji ali enak),
4. na kovancih izven knjige v isti smeri pri večini,
5. ni bistveno bolj zapletena: med možnostmi, ki so si v Calmarju bližje kot
   0,10, se izbere preprostejša.

Če nobena ne izpolni, ostane današnja strategija brez dodatkov.

## 5. Kaj je z že uvedenim MIX+V90

Do konca tega testa ostane v kodi, kot je, s pravilom za umik. Če test pokaže
drugo možnost, se zamenja z isto metodo: vnaprej zapisano pravilo za umik.

## 6. Izdelki

`testing/scripts/zadnjih5.py`, `testing/data/zadnjih5.json`,
`testing/porocilo_zadnjih_5_let.md`. Produkcijske kode med testom ne spreminjam.
