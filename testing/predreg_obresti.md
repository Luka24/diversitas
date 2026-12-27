# Obrestne mere in kripto: vnaprej zapisana vprašanja in merila (2026-11-26)

Zapisano, preden je bil izračunan kateri koli odziv kripta na odločitve Fed-a.
Edini že znani rezultat je iz `celovita_analiza.py`, del B: v uri objave je
|premik| BTC 3,1-krat večji kot običajno (24 odločitev, dec 2023 – okt 2026),
smer prvih 2 ur ne napove naslednjih (najmanjši q 0,14). Te dogodke ta
analiza vsebuje, zato za H1 niso čist dokaz.

## Dogodki

- Vse redne seje FOMC od 2017-01 do 2026-10 in obe izredni odločitvi
  (2020-03-03, 2020-03-15). Seje z "notation vote" niso vključene.
- Čas objave je ura izjave na strani Fed-a, pretvorjena v UTC
  (America/New_York). Redne seje so ob 14:00 ET.
- Primer je določen po spremembi zgornje meje ciljnega razpona:
  - **D25**: dvig 0,25,
  - **D50+**: dvig 0,50 ali več,
  - **Z25**: znižanje 0,25,
  - **Z50+**: znižanje 0,50 ali več,
  - **0**: brez spremembe.
- Presenečenje (primarno): "raw" mera iz baze SF Fed (Bauer–Swanson
  oziroma U.S. Monetary Policy Event-Study Database), v bazičnih točkah.
- Presenečenje (rezervno, samo za dogodke, ki jih baza ne pokriva): dnevna
  sprememba donosnosti 2-letne zakladne menice na dan odločitve, preračunana
  z regresijo na dogodkih, kjer obstajata obe meri. Dogodki z rezervno mero
  so v rezultatih označeni.
- Skupine po presenečenju: **jastrebje**, če je presenečenje v zgornji
  tretjini vseh dogodkov, **golobje**, če je v spodnji tretjini, sicer
  **kot pričakovano**. Tretjine so izračunane enkrat na dogodkih do
  2025-03-31.

## Okna (čas od objave t0)

| oznaka | okno |
|---|---|
| P60 | [−60 min, 0) |
| S1 | [0, 1 s) |
| S10 | [1 s, 10 s) |
| S60 | [10 s, 60 s) |
| M5 | [1 min, 5 min) |
| M30 | [5 min, 30 min) |
| PK | [30 min, 90 min) (tiskovna konferenca) |
| DAN | [90 min, naslednja polnoč UTC) |
| D1 | [polnoč, +1 dan) |
| D3 | [polnoč, +3 dni) |
| D7 | [polnoč, +7 dni) |
| D30 | [polnoč, +30 dni) |
| PRE24 | [−24 h, −60 min) |

Kovanci: BTC, ETH, BNB, SOL in LINK prek Binance spot, v sekundah. HYPE prek
Bybit linear perp, samo v minutah, zato samo okna od M5 naprej.

## Mere

- r: log donos v oknu.
- Razmerje |r| proti običajnemu: isto okno, ista ura UTC, isti dan v tednu,
  4 tedne pred dogodkom in 4 tedne po njem. Izločeni so dnevi, ki so sami
  dogodki. Za okna do PK se razmerje računa na minutni ločljivosti; za S1,
  S10 in S60 je običajno okno isti čas v urah [−3 h, −1 h) istega dne.
- t50 in t90: prva sekunda, ko kumulativni donos od t0 doseže 50 % oziroma
  90 % donosa [0, 60 min) in tam ostane, če je |r[0,60)| večji od mediane
  običajnega.

## Hipoteze in testi

| | hipoteza | primarni test |
|---|---|---|
| **H1** | nemir po objavi | mediana razmerja |r| v M5 > 1 za BTC; enostranski test s permutacijo predznaka log razmerja |
| **H2** | smer sledi presenečenju | regresija r[0, 60 min) na presenečenje, BTC, vsi dogodki; pričakovan predznak negativen; HAC ni potreben (en dogodek = ena točka), napake po White |
| **H3** | asimetrija | v isti regresiji ločena naklona za pozitivna in negativna presenečenja; test enakosti |
| **H4** | odziv se ne obdrži | r v D7 in D30 se ne razlikuje od običajnega; test z mešanjem |
| **H5** | rast pred objavo | r v PRE24 > običajno, BTC |
| **H6** | alti zamujajo v sekundah | korelacija r_alt(s) z r_BTC(s−k), k = 1..10 s, v [0, 5 min) po objavi, nad isto mero v [−3 h, −1 h) |
| **H7** | posli Lean na dan odločitve so slabši | 20-dnevni donos po vstopih in izstopih Lean z datumom t0 ali t0+1 dan proti ostalim |

Sekundarno: isti testi za ETH, BNB, SOL, LINK in HYPE (kjer okno obstaja)
ter po primerih D25 / D50+ / Z25 / Z50+ / 0 in po skupinah presenečenja.

## Merila

- Družina testov je ena hipoteza × vsi kovanci × okna. Znotraj družine se
  uporabi Benjamini–Hochberg; ugotovitev velja pri q < 0,05.
- Za vsako ugotovitev, ki bi vplivala na strategijo, mora imeti učinek isti
  predznak na dogodkih do 2025-03-31 in na dogodkih od 2025-04-01.
- Skupine z manj kot 5 dogodki: samo posamezni dogodki, brez povprečij,
  testov in sklepov.
- Pravilo za strategijo se predlaga samo, če H7 ali drug test pokaže učinek,
  ki po stroških 0,30 % na stran izboljša Sortino BTC rokava Lean v obeh
  obdobjih.

## Kar je znano, da bo motilo

- **Marec 2020** (pandemija) in **2022** (Terra, FTX): rezultati so
  prikazani tudi brez teh dogodkov.
- **Datumi CPI niso na voljo**, ker bls.gov zavrne avtomatski dostop. Dneva
  z objavo CPI in FOMC hkrati (npr. 2024-06-12) zato ni mogoče sistematično
  izločiti; znani primeri so označeni ročno.

## Dopolnitev 2026-11-26 (pred prenosom cen kripta): napovedi vnaprej (forward guidance)

Uporabnik je vprašal, kako je, ko Fed spremembo napove vnaprej. Dopolnitev je
zapisana po pregledu baze presenečenj, a preden je bila prenesena ali
izračunana katera koli cena kripta.

**Vir presenečenj.** Ob zapisu baze SF Fed še nisem poznal. Zdaj vem, da je
to SF Fed U.S. Monetary Policy Event-Study Database (`USMPD.xlsx`, zadnja
posodobitev 2026-10-30). Pokriva vse dogodke do 2026-10-28, zato rezervna
mera iz 2-letne menice ni potrebna. Bauer–Swansonov `mps.csv` je preverba
robustnosti.

**Presenečenje razstavim na dva dela** (po Gürkaynak, Sack in Swanson):
- **cilj** = `MP1`: presenečenje pri meri za to sejo,
- **pot** = ostanek regresije `UST2Y` na `MP1` čez vse dogodke 2017+. To je
  presenečenje glede prihodnjih obresti, torej napoved vnaprej.

Za okna do M30 se uporabi list `Statements`, za okno [0, 60 min), ki vsebuje
tiskovno konferenco, pa list `Monetary Events`.

**Vnaprej napovedana sprememba** je sprememba mere z |MP1| < 2,5 bazične
točke. Sprememba z |MP1| ≥ 2,5 bt je **nenapovedana**.

| | hipoteza | test |
|---|---|---|
| **H8a** | pri vnaprej napovedanih spremembah je nemir po objavi manjši kot pri nenapovedanih | razmerje \|r\| v M5, M30 in PK; Mann–Whitney; pri manj kot 5 dogodkih v skupini samo opis |
| **H8b** | smer odziva bolj sledi napovedi (pot) kot sami odločitvi (cilj) | r[0, 60 min) = a + b1·cilj + b2·pot, BTC, napake po White; poročam b1, b2 in razliko |
| **H8c** | zapisniki sej, ki so glavni kanal napovedi za naprej | isti testi kot H1 in H2 na listu `Minutes` (objava ob 14:00 ET), 2017+, samo na minutnih podatkih |

Merila (BH q < 0,05, isti predznak pred in po 2025-04-01, pri manj kot 5
dogodkih samo opis) veljajo enako.
