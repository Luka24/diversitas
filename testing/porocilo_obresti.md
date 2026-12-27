# Odziv kripta na odločitve Fed-a (2017–2026)

Skripte:
- `obresti_podatki.py` (dogodki, presenečenja, cene),
- `obresti_analiza.py` (testi po merilih),
- `obresti_hitrost.py` (opisni profil hitrosti).

Merila so bila zapisana vnaprej v `testing/predreg_obresti.md`. Rezultati so
v `testing/data/obresti_analiza.json`, `testing/data/obresti_hitrost.json` in
`testing/data/obresti/okna.csv`.

## Podatki

**Dogodki.** 80 izjav FOMC od 2017-02-01 do 2026-10-28. To je 78 rednih sej
in dve izredni odločitvi (2020-03-03 ob 10:00 ET in 2020-03-15 ob 17:00 ET).
Izredna izjava brez spremembe (2020-03-23) je izločena. Ura je prebrana iz
izjave same.

Primeri:

| primer | dogodkov |
|---|---|
| D25 | 13 |
| D50+ | 6 |
| Z25 | 8 |
| Z50+ | 3 |
| brez spremembe | 50 |

**Presenečenja.** Vir je SF Fed USMPD (posodobljen 2026-10-30), ki pokriva
vse dogodke.
- Skupno presenečenje je sprememba UST2Y v oknu izjave in konference;
  standardni odklon 7,0 bt.
- Cilj je `MP1`, pot je ostanek UST2Y na `MP1`.
- Od 30 sprememb mere jih je bilo 20 vnaprej napovedanih (|MP1| < 2,5 bt).

**Cene**
- Binance spot, 1 s v oknu ±3 h in 1 min za celo zgodovino: BTC, ETH, BNB,
  SOL, LINK.
- 2017 pred Binance: BTC z Bitstampa, ETH s Coinbase, samo minutno.
- HYPE: Bybit linear perp, minutno, od 2024-12-02 (16 dogodkov).

Število dogodkov po kovancih:

| BTC | ETH | BNB | SOL | LINK | HYPE |
|---|---|---|---|---|---|
| 80 | 80 | 73 | 50 | 64 | 16 |

**Okolje.** Pomnilnik je bil skoraj poln (0,7 GB prostega od 7,9 GB), zato
se minutne cene pišejo na disk sproti po mesecih, sekundna okna pa po letih.

## Rezultati po hipotezah

### H1 nemir po objavi: DA

Mediana razmerja |r| proti običajnemu:

| | S10 | S60 | M5 | M30 | PK | DAN |
|---|---|---|---|---|---|---|
| BTC | 3,6 | 3,1 | 2,9 | 1,15 | 1,9 | 1,3 |
| ETH | 3,2 | 2,8 | 2,1 | 1,1 | 1,6 | 1,3 |
| SOL | 4,4 | 3,4 | 2,9 | 1,4 | 2,0 | 1,15 |

q < 0,05 velja za M5 pri vseh šestih kovancih in za PK pri vseh razen LINK.
Okno M30 ni značilno nikjer.

### Hitrost (opisno, `obresti_hitrost.py`)

Vnaprej zapisana mera t50/t90 je neinformativna. Mediana t50 je 45 min, ker
urni donos vsebuje tiskovno konferenco in "ostane nad 50 %" dosežemo šele
proti koncu ure. Namesto nje je tu povprečni |sekundni premik| po intervalih,
deljen z običajnim. Mediana čez dogodke, BTC:

| interval po objavi | razmerje |
|---|---|
| 0–1 s | 2,2 |
| 1–5 s | 3,1 |
| 5–10 s | 3,7 |
| 30–60 s | 4,1 |
| 1–2 min | 3,8 |
| 2–5 min | 3,4 |
| 5–10 min | 2,4 |
| 10–20 min | 2,0 |
| 20–30 min | 1,4 |
| 30–35 min (začetek konference) | 1,7 |
| 35–45 min | 2,4 |
| 45–60 min | 1,8 |
| 1–1,5 h | 1,6 |
| 1,5–3 h | 1,1 |

Odziv začne v prvi sekundi in je najmočnejši od 30 s do 2 min. V 20 do
30 minutah se umiri, ob tiskovni konferenci znova poskoči in je po približno
1,5 ure skoraj normalen. Ostali kovanci imajo enak profil. Pri SOL je nekoliko
močnejši, pri BNB šibkejši.

### H2 smer sledi presenečenju: DA

Jastrebje presenečenje (višji UST2Y) pomeni, da kripto pade. Rezultat za
r[0, 60 min), b = sprememba v % na 1 bt:

| | BTC | ETH | BNB | SOL | LINK | HYPE |
|---|---|---|---|---|---|---|
| b | −0,13 | −0,15 | −0,11 | −0,15 | −0,20 | −0,19 |
| t | −2,4 | −3,7 | −2,5 | −4,3 | −3,0 | −2,5 |
| q | 0,022 | 0,001 | 0,021 | 0,0005 | 0,009 | 0,027 |

- Pri vseh je predznak isti v načrtu in hold-outu. V hold-outu je učinek
  približno polovico manjši: BTC −0,14 → −0,06.
- Brez marca 2020 in leta 2022 ostane značilen pri vseh kovancih (t −2,7 do
  −3,4), b pri BTC pade na −0,06.
- Z Bauer–Swansonovo mero (`mps.csv`, ME) je t od −2,6 do −4,5. Brez
  2020-03 in 2022 je t od −3,3 do −3,5.
- **Velikost:** 1 standardni odklon presenečenja (7 bt) pomeni pri BTC
  okoli 0,9 % v eni uri, po izločitvi 2020 in 2022 okoli 0,4 %.
- **Kje nastane:** smer se nabira čez celo uro, največ v oknu tiskovne
  konference. Pri M5 ni značilna. Nadaljuje se do konca dneva (DAN: BTC
  t −2,4, ETH t −2,6), naslednji dan (D1) pa ne več.

### H3 asimetrija: NE

Naklona za pozitivna in negativna presenečenja se ne razlikujeta (vsi
q = 0,86).

### H4 odziv se ne obdrži: DA (ni dolgoročnega učinka)

Nenormalni donos D1, D3, D7 in D30 ni značilen nikjer (vsi q ≥ 0,86).

### H5 rast pred objavo: NE

PRE24 in P60 nista značilna (najmanjši q 0,27, SOL P60).

### H6 alti zamujajo v sekundah: komaj, za eno sekundo

Korelacija alt(t) z BTC(t−k) v 5 minutah po objavi, v oklepaju v mirnih
urah pred tem:

| | k = 0 | k = 1 s | k ≥ 2 s |
|---|---|---|---|
| ETH | 0,59 (0,16) | 0,06 (0,03) | ≈ 0 |
| BNB | 0,43 (0,07) | 0,13 (0,04) | ≈ 0 |
| SOL | 0,53 (0,24) | 0,15 (0,07) | ≈ 0 |
| LINK | 0,45 (0,19) | 0,15 (0,08) | ≈ 0 |

Po objavi se alti z BTC premikajo močneje kot sicer. Del premika sledi z
zamudo ene sekunde, kar za dnevno strategijo ni uporabno.

### H7 posli Lean na dan objave: premalo primerov

Na dan objave ali dan po njem sta bila samo 2 vstopa in 3 izstopi (vsi
kovanci skupaj), kar je opis, ne test.

### H8 napovedi vnaprej (guidance)

**H8a, napovedane spremembe proti nenapovedanim:** razlike niso značilne
(najmanjši q 0,44). V oknu M30 je nemir pri nenapovedanih spremembah večji
pri 5 od 6 kovancev, pri BTC 2,1-krat proti 1,0-krat.

**H8b, odločitev proti napovedi poti:**

| | b_cilj (t) | b_pot (t) |
|---|---|---|
| BTC | −0,17 (−1,2) | −0,11 (−3,3) |
| ETH | −0,11 (−1,2) | −0,15 (−4,3) |
| SOL | −0,17 (−1,8) | −0,15 (−4,3) |
| LINK | −0,20 (−1,3) | −0,18 (−3,8) |

Kripto zanesljivo reagira na **napoved prihodnjih obresti**, na samo
odločitev pa ne zanesljivo. Ocena za cilj je podobne velikosti, a zelo
nenatančna, ker je presenečenj pri sami odločitvi malo. Razlika med
naklonoma ni značilna.

**H8c, zapisniki sej:** nemir in smer večinoma nista značilna. Izjema je
LINK M30 (1,9-krat, q 0,013), kar je posamezen rezultat brez para pri drugih
kovancih. Pri HYPE je t −8,5, a ga nosi en sam dogodek: zapisnik 2025-04-09
je izšel 40 minut po napovedi 90-dnevnega odloga carin (UST2Y +7,7 bt, HYPE
−5,2 %). To ni odziv na Fed.

## Po primerih (BTC)

| primer | n | nemir M5 | r 60 min (povp. / med.) | r 7 dni (povp.) |
|---|---|---|---|---|
| brez spremembe | 50 | 2,3× | +0,31 / +0,04 % | +0,6 % |
| D25 | 13 | 3,0× | −0,01 / −0,15 % | +0,1 % |
| D50+ | 6 | 9,7× | +0,73 / +0,85 % | −11,3 % |
| Z25 | 8 | 2,5× | −0,34 / −0,17 % | −0,1 % |
| Z50+ | 3 | | 2020-03-03: +0,2 %; 2020-03-15: +13,0 %; 2024-09-18: +1,0 % | |

Po presenečenju, r 60 min:
- jastrebje: povprečje −0,47 %, mediana −0,46 %,
- kot pričakovano: +0,46 %, +0,04 %,
- golobje: +1,23 %, +0,43 %.

Pri velikih dvigih leta 2022 je bil nemir največji (9,7-krat), cena pa je v
prvi uri v povprečju **zrasla**. Ti dvigi so bili napovedani vnaprej, zato je
padec prišel prej in kasneje: −11 % v naslednjem tednu sovpada z medvedjim
trgom 2022 (Terra, FTX). Primerov je 6, vsi iz istega leta, zato je to opis.

## Sklep

- Kripto se na Fed odzove **v sekundah**. Nemir je največji v prvih 2
  minutah, ob tiskovni konferenci se ponovi, po približno 1,5 ure je
  normalen.
- **Smer določa presenečenje, ne sprememba mere.** Šteje predvsem
  presenečenje pri napovedi prihodnjih obresti. Jastrebje presenečenje znižuje
  ceno v uri po objavi in do konca dneva, naslednji dan učinka ni več.
- Dvig ali znižanje samo po sebi, napovedano vnaprej, ne pove nič o smeri.
- Za Lean, ki odloča enkrat na dan s stroški 0,6 % na posel, iz tega ne
  sledi nobeno pravilo. Odziv je kratek, smer je znana šele po objavi, učinek
  1 standardnega odklona pa je pod 1 % in se ne obdrži.
- Ugotovitev se ujema z NY Fed (staff report 1052), da bitcoin ne reagira
  zanesljivo na presenečenje pri sami meri. Dodaja pa, da na napoved
  prihodnjih obresti reagira, kar pri njih ni bilo robustno.

## Revizija (`obresti_revizija.py`)

**R1, čas.** Pri 41 od 75 dogodkov je največji |1 s premik| BTC v oknu
[−10, +10 min] v prvih 120 s po objavi. Po naključju bi pričakovali okoli 7.
Čas je torej pravilen. Pri 10 dogodkih je največji skok pred objavo. Šest od
teh je okoli 8 minut pred objavo (−446 do −509 s), kar ni napaka ure: pri
napačni uri bi bil premik okoli −3600 s.

**R2, luknje.** Binance ima sekundno svečo za vsako sekundo, v nobenem oknu
ne manjka nobena.

**R3, H2 po obdobjih** (BTC, b in t):

| obdobje | b | t | n |
|---|---|---|---|
| 2017–19 | −0,006 | −0,3 | 24 |
| 2020–22 | −0,28 | −2,3 | 25 |
| 2023–26 | −0,07 | −3,0 | 31 |
| samo hold-out | −0,058 | −3,2 | 13 |

Pred letom 2020 kripto na Fed ni reagiral. Pri ostalih kovancih je vzorec
enak.

**R4, robustnost H2.**
- Spearman od −0,47 do −0,55, vsi p < 0,001.
- Brez 5 najvplivnejših dogodkov po Cooku je t od −4,3 do −6,6.
- Mediana regresija: BTC −0,07, ostali od −0,06 do −0,15.

Učinka ne nosi nekaj skrajnih dni.

**R5, hitrost proti isti uri na običajne dni** (minutno, BTC):

| interval | razmerje |
|---|---|
| 0–1 min | 2,2 |
| 1–2 min | 4,5 |
| 2–5 min | 3,0 |
| 5–10 min | 1,9 |
| 10–20 min | 1,6 |
| 20–30 min | 1,5 |
| 30–60 min | 1,8 |
| 1–1,5 h | 1,6 |
| 1,5–3 h | 1,4 |

Primerjava z [−3 h, −1 h) istega dne je umiritev precenila. Nemir je po 3 urah
še vedno okoli 1,4-krat večji, kar se ujema z urnim testom v
`celovita_analiza.py`, kjer je po 4 urah normalen.

**R6, kripto in delnice.** Brez marca 2020; nedelja 2020-03-15 je bila edini
dogodek z obratnim predznakom delnic in obresti.

| | r[0,60) na S&P 500 | skupaj: S&P 500 | skupaj: UST2Y |
|---|---|---|---|
| BTC | b +0,82 (t 4,7) | +0,69 (2,8) | −0,025 (−1,0) |
| ETH | +1,24 (5,8) | +0,99 (3,6) | −0,048 (−1,6) |
| BNB | +0,65 (3,8) | +0,49 (2,3) | −0,031 (−1,6) |
| SOL | +1,47 (5,0) | +1,17 (2,9) | −0,052 (−1,2) |
| LINK | +1,34 (4,3) | +0,95 (2,3) | −0,065 (−1,8) |

Delnice in obresti se gibljeta skupaj: S&P 500 na UST2Y ima t −6,4. Ko sta v
regresiji obe spremenljivki, presenečenje v obrestih ni več značilno. **Kripto
se na Fed odzove kot tvegana naložba, skupaj z delnicami**, ne po posebni
poti. Odziv BTC je okoli 0,8-kratnik odziva S&P 500, pri altih od 1,2- do
1,5-kratnik.

**R6u, isto okno za kripto in delnice** (popravek 2026-12-01). Zgornja tabela
primerja kripto v [0, 60 min) z delnicami v oknu USMPD Monetary Events, ki je
od 10 min pred izjavo do 60 min po začetku konference (izjava +90 min; brez
konference +20 min). Z enakim oknom za kripto (`r6_usklajeno`):

| | na S&P 500 | skupaj: S&P 500 | skupaj: UST2Y |
|---|---|---|---|
| BTC (n 78) | +1,25 (t 5,4) | +1,21 (3,7) | −0,009 (−0,2) |
| ETH (78) | +1,81 (6,0) | +1,60 (4,4) | −0,040 (−0,9) |
| BNB (71) | +1,23 (6,0) | +1,18 (5,1) | −0,009 (−0,3) |
| SOL (50) | +2,42 (6,6) | +2,21 (4,6) | −0,035 (−0,5) |
| LINK (62) | +2,07 (4,8) | +2,00 (3,9) | −0,012 (−0,2) |

Sklep ostane in je močnejši: vsi kovanci se premaknejo bolj kot S&P 500.
Z marcem 2020 (nedelja 2020-03-15, S&P −8 %, BTC +13 %) naklon BTC pade na
+0,32 (t 0,7), zato je izpust tega dne ključen in ga je treba povedati.

### Popravljeni sklep

- Smer: strožje od pričakovanj pomeni dol, mehkeje pomeni gor. Velja od
  leta 2020, prej ne.
- Kripto se premika skupaj z delnicami, zato je njegov odziv na Fed v veliki
  meri odziv delnic. V enakem oknu je BTC okoli 1,25-kratnik premika S&P 500,
  alti 1,2- do 2,4-kratnik.
- Nemir je najmočnejši v 1 do 2 minutah, ob konferenci se ponovi in je po
  3 urah še rahlo povišan.
- Strategije to ne spremeni.

## Dodatno (`obresti_dodatno.py`, opisno)

### A. Faze obrestne mere in Lean

Faze so določene iz zaporedja sprememb. Dve spremembi v isto smer z razmikom
največ 120 dni pomenita cikel; obdobje od 2020-03-16 do 2022-03-15 je ničla.

| faza | dni | BTC Lean letno | BTC držanje letno | Lean v trgu |
|---|---|---|---|---|
| dvigovanje | 1033 | +4,6 % | −28,1 % | 27,5 % |
| zniževanje | 278 | +0,9 % | −36,2 % | 25,9 % |
| pavza | 1571 | +68,4 % | +120,5 % | 42,5 % |
| ničla | 730 | +91,0 % | +171,1 % | 41,6 % |

Knjiga (BTC 50 %, alti po 10 %), Lean proti držanju, letno:

| faza | Lean | držanje |
|---|---|---|
| dvigovanje | +3,8 % | −8,6 % |
| zniževanje | −3,7 % | −45,3 % |
| pavza | +57,5 % | +71,4 % |
| ničla | +97,3 % | +242,4 % |

Faze sovpadajo s kripto cikli (2018, 2022), zato to ni vzročna povezava.

### B. Powell v Jackson Holu

Govori 2018–2025, ura 10:00 ET (2020 ob 9:10 ET). Pri 5 od 8 govorov je
največji minutni premik BTC v 0–16 min po začetku. Leta 2018, 2019 in 2024
reakcije ob tej uri ni bilo.

Največja dneva:
- **2022-08-26**: BTC −2,8 % v 1 h in −7,2 % tisti dan; ETH −11,4 % tisti
  dan.
- **2025-08-22**: ETH +7,3 % v 1 h in +11,9 % tisti dan; BTC +2,9 % v 1 h.

### C. Japonska centralna banka, 2024-07-31

Od zaprtja 2024-07-30 do 2024-08-05:

| | sprememba |
|---|---|
| BTC | −18 % |
| ETH | −26 % |
| SOL | −28 % |
| S&P 500 | −4,6 % |

Vmes je 2024-08-02 izšel šibek ameriški podatek o zaposlenosti, zato padca
ni mogoče pripisati samo Japonski.

### D. DVOL (Deribit, urno, 45 sej od 2021)

| | BTC | ETH |
|---|---|---|
| sprememba v 24 h pred objavo (točke, mediana) | +0,2 | 0,0 |
| sprememba 2 h po objavi | −0,7 | −1,1 |
| sprememba 24 h po objavi | −1,75 | −1,4 |
| delež sej, kjer DVOL v 2 h pade | 71 % | 78 % |

Pričakovano nihanje se pred sejo ne nabira, po njej pa pade. 1-urni premik
iz DVOL (DVOL / √8760) je pri BTC mediana 0,58 %, dejanski |r[0,60)| pa
0,89 %. Ura objave niha bolj kot povprečna ura.

## Predstavitev

Predstavitev je deck z 11 prosojnicami v Artifact Slides, z govornimi
opombami.

## Ali sklepi pomagajo strategiji (`obresti_strategija.py`, 2026-12-01)

Vsaka različica spremeni le končni dnevni signal; pozicija, posli in strošek
0,3 % na stran so iz Lean. Notranje stanje avtomata se ne računa znova.
Osnova: BTC Sortino 1,96, CAGR 47,9 %, MaxDD −51,3 %; knjiga 1,96 / 42,3 % / −40,5 %.
90-% intervali so parni blok-bootstrap razlike Sortinov.

| različica | BTC Sortino | knjiga ΔSortino [90 %] | opomba |
|---|---|---|---|
| A zamik preklopa na dan seje | 1,96 | 0 | BTC v 10 letih ni nikoli preklopil na dan seje (58 preklopov) |
| B blokada vstopov po jastrebjem (1/3/7 dni) | 1,96 | 0 do +0,01 | prizadene 0–2 dni |
| B izstop za 3 dni po jastrebjem ≥5 / ≥10 bt | 1,95 | −0,01 / −0,02 | |
| C brez vstopov, ko je Fed dvignil v 120 dneh | 2,23 | +0,09 [−0,47, +0,74] | ves dobiček iz 2018 (+25 o. t.); 2017 −170, 2023 −43 o. t. |
| C isto, okno 60 / 90 / 180 / brez meje | 2,28 / 2,35 / 1,83 / 1,57 | | zelo občutljivo na okno |
| C kumulativno presenečenje 90–365 dni | 1,83–1,96 | −0,03 do +0,05 | nič |
| D S&P 500 pod MA200 (brez vstopov / izven) | 1,89 / 1,90 | −0,04 | slabše |
| E izven trga na dan seje | 1,87 | −0,09 [−0,21, +0,02] | slabše, strošek |

Sklep: nobena različica ne izboljša strategije zanesljivo. Edina z vidnim
učinkom (C, režim dvigovanja) stoji na enem samem obdobju, 2018, in je zelo
občutljiva na izbiro okna; leta 2022 je bila strategija že zunaj. Strategije ne
spreminjamo.

### Od 2020 in druge metrike (`obresti_strategija2.py`)

Pozicija na celotni zgodovini, metrike od 2020-01-01. BTC rokav, Sortino / Calmar:

| | vse obdobje | od 2020 |
|---|---|---|
| strategija | 1,96 / 0,93 | 1,71 / 1,14 |
| + izven na dan seje | 1,87 / 0,82 | 1,66 / 1,10 |
| + 3 dni izven po strogem | 1,95 / 0,92 | 1,72 / 1,15 |
| + izven 120 dni po dvigu | 2,26 / 1,39 | 1,59 / 1,00 |
| + 3 mesece strožje ≥10 bt | 1,96 / 0,92 | 1,70 / 0,92 |
| + S&P pod MA200 | 1,90 / 0,88 | 1,52 / 0,73 |

Od 2020 pravilo »120 dni po dvigu« strategijo poslabša, edina prednost je bila
leto 2018. Na knjigi ima »3 mesece strožje« od 2020 Sortino 1,82 proti 1,74
(Δ +0,08, 90 % [−0,07, +0,26]), na BTC rokavu nič in večji padec; šibko in
neskladno. Sklep ostane.
