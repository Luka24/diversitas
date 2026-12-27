# Ali kateri alt zaostaja za BTC, in ali se to da uporabiti

Vprašanje: ali SOL, ETH, BNB, HYPE ali LINK statistično značilno zaostajajo za
BTC, za katerim drugim kovancem ali za kakšnim makro kazalnikom, in ali bi to
lahko uporabili v strategiji.

**Kratek odgovor: ne.** Uporabnega zamika ni nikjer, ne na dnevnih ne na urnih
svečah. Edino, kar se je ob tem pokazalo, je, da alt po **BTC-jevem** Lean
signalu trguje bolje kot po svojem. Na ravni knjige to ne prestane vnaprej
zapisanega merila.

Skripte:
- `testing/scripts/lead_lag_podatki.py`: urne sveče
- `testing/scripts/lead_lag.py`: statistični del
- `testing/scripts/alti_po_btc_signalu.py`: test na knjigi

Rezultati so v `testing/data/lead_lag.json` in `testing/data/alti_po_btc_signalu.json`.

---

## Podatki in metoda

| | vir | obdobje |
|---|---|---|
| dnevno | `cene_alti.pkl` (Coinbase, Hyperliquid, BNB Binance) | BTC od 2015, HYPE od 2024-12, do 2026-08-30 |
| urno | Binance USDT, HYPE Hyperliquid | 2023-11 do 2026-11-22 (HYPE samo zadnjih 208 dni, API vrne največ 5000 sveč) |
| knjiga | sveže dnevne sveče, isti viri kot dashboard sestave | do 2026-11-21 |

- **Test:** Granger z robustnimi napakami HAC (Newey-West). Donosi kripta imajo
  debele repe in grozdenje volatilnosti, navadni F-test bi zato dajal lažne
  zadetke.
- **Popravek za število testov:** Benjamini-Hochberg, posebej za vsako družino
  30 urejenih parov.
- **Okna:** vsak test teče posebej na načrtovalnem oknu (do 2025-03-31) in na
  hold-outu (od 2025-04-01).

---

## 1. Dnevno: zamika ni

Korelacija istega dne je 0,53 (HYPE) do 0,71 (ETH). Pri zamiku enega dne je med
−0,02 in −0,09, pri vseh petih altih **rahlo negativna**. Alt torej ne dohiti
včerajšnjega gibanja BTC, prej se zanj malenkost popravi nazaj.

BTC → alt, en dan zamika:

| alt | b | t | p | hold-out t |
|---|---|---|---|---|
| ETH | −0,03 | −0,8 | 0,44 | −0,2 |
| SOL | −0,08 | −1,1 | 0,29 | −1,2 |
| BNB | −0,09 | −1,9 | 0,06 | −0,7 |
| LINK | −0,07 | −1,1 | 0,26 | +0,6 |
| HYPE | −0,12 | −1,0 | 0,33 | −0,4 |

Po letih predznak skače, na primer LINK: −1,9, −2,3, +2,2, −1,3 itd. Stalnega
učinka ni.

**Ostali pari.** Pomemben je en sam par: ETH včeraj → BTC danes, b = −0,08,
q < 0,10. Gre za rahel povratek, ne za vodenje. Na hold-outu izgine. Pari, ki se
pojavijo samo v enem oknu, se na drugem ne ponovijo.

**Tedensko.** Nič ni značilno. Najbližje je LINK, p = 0,09, kar je pri petih
testih naključje.

**Dohitevanje ostanka.** Beta proti BTC je ocenjena iz preteklih 90 dni.
Ostanek alta se pri ETH in SOL rahlo nadaljuje v naslednji dan (t ≈ 2,2) samo
v načrtovalnem oknu. Na hold-outu ni značilen, za napoved donosa pa ni
uporaben v nobenem oknu.

## 2. Urno: vse se zgodi v isti uri

Navzkrižna korelacija alta z BTC, ki ga zamikamo za −6 do +6 ur:

| zamik | ETH | SOL | BNB | LINK | HYPE |
|---|---|---|---|---|---|
| 0 ur | **0,82** | **0,76** | **0,71** | **0,72** | **0,59** |
| BTC 1 uro prej | +0,002 | −0,015 | −0,017 | −0,006 | −0,036 |

Granger po urah: 0 od 30 parov pri 1 uri zamika in 1 od 30 pri 6 urah (ETH ←
LINK, R² = 0,002). Kolikor zamika obstaja, je krajši od ure, in tega izkoristijo
arbitražni boti, ne dnevna strategija.

**Ekonomika.** Najbolj neposredno pravilo je: ko BTC v zadnji uri zraste nad
svoj 99. percentil, kupi alt za naslednjo uro. Bruto zasluži 4 do 15 bp na
posel. Obrat stane 60 bp, neto je zato pri vseh petih altih od −26 % do −154 %.

## 3. Makro: nič, kar bi preživelo popravek

Napovedniki: SPX, DXY, VIX, HYG in kreditni razmik s trgovalnega dne d na
kripto dan d+1, ter sprememba volumna BTC. Po Benjamini-Hochbergu ni značilen
noben od 36 testov, ne v celem oknu ne na hold-outu.

*Popravljeno v reviziji:* prva različica je makro serije zamaknila dvakrat in
je merila zamik dveh dni (glej spodaj). Številke tu so po popravku. Sklep je
isti.

Poravnava je preverjena. Korelacija napovednika z BTC istega dne je očiten vrh
(SPX +0,27, VIX −0,27, HYG +0,19). Na dan prej in dan pozneje je pod ±0,05.

Edini dosleden vzorec je **povratek**. Po dobrem delniškem dnevu (SPX gor, VIX
dol) je kripto naslednji dan malo slabši, in obratno. To velja pri vseh šestih
kovancih in v obeh oknih: t za SPX od −0,7 do −2,6, za VIX od +0,5 do +2,9.

Razlaga: kripto se na New York odzove že isti večer, ker se dnevna sveča zapre
ob 24:00 UTC, in se naslednji dan malo popravi nazaj. Učinek je šibek, po
popravku za število testov ni značilen (holdout: najmanjši q ≈ 0,11) in se med
kovanci podvaja, ker so ti močno korelirani. Za trgovanje je premajhen.

## 4. Kar se je pokazalo ob strani: BTC signal je za alte čistejši

BTC signal ne pride prej. ETH vstopi v BULL v mediani 10 dni za BTC, SOL 12,
BNB 21 in LINK 23 dni. Navzkrižna korelacija stanj je skoraj ploska čez ±10
dni. Signal ne vodi, je pa manj hrupen: BTC je najmirnejša serija v skupini, alt
pa isti trend kaže z več lažnimi preboji.

Vsak alt sam, 100 % rokav, Sortino po lastnem signalu → po BTC signalu:

| alt | načrt | hold-out |
|---|---|---|
| ETH | 2,22 → 2,46 | 0,69 → 1,16 |
| SOL | 1,27 → 1,97 | −0,02 → 0,39 |
| BNB | 1,25 → 2,26 | 1,05 → 1,43 |
| LINK | 0,44 → 1,21 | 0,54 → 0,54 |
| HYPE | (premalo) | 1,08 → 0,95 |

Smer je dosledna, značilen pa ni noben posamezen alt. Vsi intervali po parnem
blok-bootstrapu (90 %) vsebujejo ničlo.

### Na knjigi (BTC 50 %, pet altov po 10 %)

| | Sortino celo | CAGR | MaxDD | hold-out Sortino | zadnji 3 meseci |
|---|---|---|---|---|---|
| A danes (lastni signali) | 1,96 | 42 % | −40,5 % | 0,30 | −0,71 |
| **B alti po BTC signalu** | 2,01 | 51 % | −38,0 % | 0,79 | −0,80 |
| D lasten ALI BTC | 2,02 | 56 % | −38,8 % | 0,74 | −0,86 |
| C 100 % BTC | 1,95 | 48 % | −51,3 % | 0,12 | −0,48 |

Razlika B − A v Sortinu:

| okno | d | 90 % IZ |
|---|---|---|
| celo | +0,05 | [−0,30, +0,39] |
| načrt | +0,00 | [−0,40, +0,39] |
| hold-out | +0,48 | [−0,19, +1,19] |
| zadnji 3 meseci (od 2026-08-31) | −0,10 | |

Sodba po vnaprej zapisanem merilu je **ZAVRNJENA**.

- Na celem oknu interval vsebuje ničlo.
- Na hold-outu je posamezno boljši le 3 od 5 altov (LINK izenačen, HYPE slabši).
- Na knjigi se korist skoraj razblini. BTC nosi pol knjige, alti po BTC signalu
  pa vstopajo in izstopajo vsi hkrati z njim, zato se izgubi še tisto malo
  časovne razpršitve, ki jo je knjiga imela.

**Kaj ostane.** Če bi alt imel v knjigi večjo utež ali bi bil trgovan sam, je
BTC signal za ETH, SOL, BNB in LINK skoraj gotovo vsaj enako dober kot lastni,
in to brez novega parametra. V sedanji knjigi ne prinese ničesar dokazljivega.

---

## Revizija (`testing/scripts/lead_lag_revizija.py`)

### Najdene napake

| | kaj | vpliv |
|---|---|---|
| 1 | `macro.parquet` je že ob gradnji zamaknjen za 1 dan (`macro_data.py:92`), test ga je zamaknil še enkrat | makro je bil testiran pri zamiku 2 dni. Popravljeno v `lead_lag.py`. Sklep se ne spremeni: 0 od 36 značilnih |
| 2 | "vnaprej zapisano" merilo za B je bilo zapisano **po** tem, ko je del 5 že pokazal hold-out | hold-out za B ni več čist. Čistih je le zadnjih 82 dni (od 2026-08-31), in tam je B malo slabši (−0,10) |
| 3 | privzeti parametri Lean so bili nastavljeni na BTC v načrtovalnem oknu | BTC signal je tam znotraj vzorca, kar B v načrtu pomaga. Za alte po lastnem signalu velja isto, a v manjši meri |
| 4 | prvi nakup alta, ki pride v knjigo sredi okna, ni zaračunan | enako v A in B, okoli 0,03 % knjige, zanemarljivo |
| 5 | `cene_alti.pkl` je bil shranjen 2026-08-30 ob 13:35, zato je zadnji bar **nezaprta sveča**. Proti pozneje prenesenemu zaprtju odstopa za 0,7 % (BTC) do 4,1 % (HYPE). Vsi drugi dnevi se z urnimi podatki ujemajo na 0,00 % (HYPE, BNB) oziroma 0,04 % (Coinbase proti Binance) | izločen v `lead_lag.py` in v reviziji. Številke se premaknejo šele na tretji decimalki. **Obstoječa napaka:** isto datoteko bere `graded_alti.py`, ki je nisem spreminjal |

### Kontrole, ki so zdržale

| kontrola | rezultat |
|---|---|
| poravnava dnevnih sveč: `cene_alti` proti dnevnim iz urnih, 1010 skupnih dni | isti dan in lag-1 se ujemata na tri decimalke (ETH 0,819 / −0,018 proti 0,818 / −0,017) |
| HYPE na zadnjih 123 dneh | lag-1 z BTC je +0,15 v obeh virih, torej ni napaka vira. Pri n = 123 to pomeni t ≈ 1,6, kar ni značilno. Na celem hold-outu (515 dni) je b = −0,05 |
| luknje v podatkih | dnevno manjkata 2 dneva ETH v maju 2016, urno nič |
| navaden F-test namesto HAC | BNB ← BTC da p = 0,006, HAC pa 0,06. Razlika je heteroskedastičnost, HAC je pravi |
| pogled v prihodnost v BTC signalu | 40 naključnih rezov, signal na zadnjem baru odrezanih podatkov je vedno enak polnemu |
| bootstrap: dolžina bloka 5, 20, 60 | interval B − A se skoraj ne premakne |

### Dodatni testi

**Prelivanje volatilnosti |r|.** Značilno je, a v obe smeri (ETH, LINK
p ≈ 0,01–0,03 oboje). To je skupno grozdenje volatilnosti, ne vodenje, in o
smeri ne pove ničesar.

**Po ekstremnem dnevu BTC** (zgornjih in spodnjih 5 %, prag iz preteklih 365
dni): nobena reakcija alta naslednji dan ni značilna. Edini |t| > 2 je HYPE z
n = 20.

**Po režimu** (BTC nad ali pod 200 SMA): 1 od 10 z |t| > 2 (LINK pod SMA,
t = −2,1, povratek). To je pričakovano naključje.

**5-minutne sveče**, zadnjih 30 dni, Binance: korelacija isti interval je 0,81
do 0,90. Ko je BTC 5 minut prej, je 0,01 do 0,035, in Granger ni značilen
(t ≤ 1,3). Zamik je torej krajši od 5 minut.

**Urno pravilo z Binance provizijo 0,10 %:** bruto t največ 1,8 (ETH), neto
negativno pri vseh.

**Skupni test čez ETH, SOL, BNB, LINK** (povprečni d Sortino, BTC signal proti
lastnemu, vzorčeno skupaj):

| okno | d | 90 % IZ | delež bootstrapov ≤ 0 |
|---|---|---|---|
| od 2022 | +0,40 | [−0,25, +1,04] | 17 % |
| hold-out | +0,32 | [−0,69, +1,32] | 36 % |

Ni značilno. Sklep ostane: nagib v prid BTC signalu je, dokaza ni.

---

## Opomba o obstoječem orodju

`blok_bootstrap` v `alti_parametri2.py` ne računa intervala za razliko dveh
Sortinov. Računa Sortino serije razlik `a − b`, torej dolge pozicije v a in
kratke v b. To je drugačna količina z drugačnim merilom.

Na tem testu je dala d = +0,05 z intervalom [+0,10, +1,96], ki ne vsebuje niti
točkovne ocene. Predznak spodnje meje je še vedno smiseln test, ali ima a višji
povprečni donos od b, intervali pa niso intervali za "d Sortino".

Funkcijo uporabljajo `alti_knjiga.py`, `alti_parametri2.py` in
`knjizno_stikalo.py`, zato so intervali "d Sortino [..]" v poročilih iz teh
skript verjetno označeni napačno. `alti_po_btc_signalu.py` ima svoj parni
bootstrap.

## Razširitev (2026-11-26): izvedeni instrumenti, objave v ZDA, razmerja med kovanci

Skripte: `celovita_podatki.py` (zamrzne v `testing/data/celovita/`),
`celovita_analiza.py`, `coinbase_premija.py` in `spremljanje.py`. Pravila so
ista kot zgoraj: načrt do 2025-03-31, hold-out od 2025-04-01, HAC napake,
BH q po družini znotraj okna in 0,30 % na stran.

statsmodels se v tem okolju ne naloži več (scipy 1.16.3 z statsmodels 0.14.4
vrne `ImportError: _lazywhere`). Zato je HAC regresija napisana v
`celovita_analiza.py`. Kontrola na R1, SPX → BTC, celo okno: t = −1,4557
proti −1,4566 iz statsmodels, n 2598 v obeh primerih.

**Ni bilo mogoče pridobiti:**
- Prilivi v BTC ETF-je: Farside in SoSoValue zavrneta avtomatski dostop.
- Zgodovina likvidacij: brezplačno je ni. Kot približek je uporabljen dan,
  ko odprte pozicije padejo bolj kot v 95 % dni zadnjega leta in cena pade.
- Datumi objav CPI: bls.gov zavrne avtomatski dostop. Pridobivanja prek
  arhiva nisem uporabil, ker bi obšlo njihovo zavrnitev. Če datume dobiš
  ročno, jih lahko dodam kot `testing/data/celovita/cpi.csv`.

Odprte pozicije so vzete z Bybita, ker Binance javno da samo 30 dni. Vrednost
z oznako D se konzervativno šteje za znano šele ob koncu dneva D.

### A. Izvedeni instrumenti in stablecoini

Napovedniki:
- funding: dnevna vsota in sprememba proti 7-dnevnemu povprečju, od 2019-09,
- odprte pozicije: sprememba v 1 in v 7 dneh, od 2020-08,
- stablecoini: sprememba v 7 dneh, od 2017-12,
- Coinbase premija: raven in sprememba, od 2021-05.

Cilji so BTC, ETH, SOL, BNB in LINK, z donosom naslednji dan in naslednjih
7 dni. To je 35 testov na okno in horizont.

- Funding, odprte pozicije in stablecoini: posamezni q < 0,10 se pojavijo,
  a nikoli v obeh oknih z istim predznakom. Pri stablecoinih → BNB (7 dni)
  je t v načrtu −3,77, v hold-outu +3,64, torej je predznak obrnjen.
  Desetine funding rate prav tako menjajo smer med okni.
- Približek likvidacij: 12 do 36 dogodkov na kovanec in okno. Noben
  |t| ni nad 1,8.
- **Coinbase premija → 7 dni** je edina, ki drži v obeh oknih z istim
  predznakom:

  | | BTC | ETH | SOL | BNB | LINK |
  |---|---|---|---|---|---|
  | t, načrt | 2,20 | 2,35 | 2,14 | 1,88 | 2,87 |
  | t, hold-out | 2,83 | 2,90 | 3,20 | 3,41 | 3,19 |

  Pozitivna premija pomeni, da v ZDA kupujejo bolj kot drugje. Kontrole
  (`coinbase_premija.py`):
  - **Nadzor trenda** (30-dnevni donos, BTC nad 200-dnevnim povprečjem):
    ostane, t 1,9 do 3,4.
  - **Cilj iz Binance cen**: ostane (BTC 2,29 / 2,87).
  - **Urno povprečje premije namesto posnetka ob polnoči** (od 2023-11):
    ostane, t 2,2 do 2,85.
  - **Neprekrivajoči se tedni**, povprečje 7 zamikov: v načrtu samo
    **0,8 do 1,1** (razpon od −2,0 do +2,9), v hold-outu 1,6 do 2,0.
    Prekrivajoči se cilji z obstojnim napovednikom t napihnejo tudi s HAC.
  - **Po letih**: v 2025 je t okoli 0,5, v 2026 2,0 do 3,1. Hold-out
    večinoma nosi padec 2026.
  - **Kot filter na Lean** (BTC rokav na dno, ko je 7-dnevno povprečje
    premije ≤ 0):
    - načrt: d Sortino −0,41 [−0,93, +0,12], torej slabše,
    - hold-out: +1,18 [−0,14, +2,90], torej bolje,
    - obdobji si nasprotujeta, zato filter ni uporaben.

  **Sodba:** zanimivo in ni videti kot napaka v podatkih, ni pa dovolj
  robustno za uporabo. Ker je bilo odkrito na obeh oknih hkrati, nima
  čistega okna. Uvrščeno je v spremljanje (glej spodaj).

### B. Objave v ZDA (urno, nov 2023 do nov 2026)

- **Profil po urah:** povprečen |premik| BTC je največji ob 14:00 in
  15:00 UTC (0,53 in 0,49 %, ponoči 0,25 %). Na ameriški delovni dan:
  - ameriška seja (9:30 do 16:00 ET) nosi 49 % kvadrata dnevnega premika,
  - čas pred sejo (13,5 ure) nosi 41 %,
  - čas po zaprtju do polnoči UTC nosi 10 %.
- **FOMC**, 24 odločitev: v uri objave je |premik| 3,1-krat večji kot
  običajno ob isti uri. Naslednjo uro je 2,1-krat, po 2 do 3 urah
  1,5-krat, po 4 urah pa se vrne na običajno. Odziv je skoraj ves v prvi
  uri.
- **Smer po FOMC:** ali premik v 2 urah objave napove naslednjih
  1/4/12/24 ur? t do 2,55 pri 24 ur za alte, a pri n = 24 in 20 testih je
  najmanjši BH q 0,14. Ni zanesljivo.
- **Ameriška seja → po zaprtju in naslednja azijska seja:** edini
  |t| > 2 je BTC po zaprtju v načrtu (−2,20, rahel popravek). V hold-outu
  je −1,30. Vse ostalo je |t| < 1,3.
- CPI ni vključen (glej zgoraj).

Trditev s strani je potrjena: kripto se na Ameriko odzove v istih urah.
Kar ostane naslednji dan, ni zanesljivo.

### C. Razmerja med kovanci

- **Vračanje razmerja alt/BTC po odmiku** (z-vrednost 30 in 90 dni,
  cilj 7 dni): vračanja ni. Koeficient je pozitiven, kar pomeni rahel
  momentum razmerja v načrtu (ETH 30 d t 2,10, BNB 2,01). V hold-outu je
  t ≤ 1,69, vsi q ≥ 0,18. Po z > 2 je ETH/BTC v načrtu naslednji teden
  +4,1 %, v hold-outu +0,1 %. Zamenjava BTC → alt in nazaj stane 1,2 %.
- **Tedenski momentum** med BTC, ETH, SOL, BNB in LINK (kupi 1 ali 2
  najmočnejša po 1, 4 ali 12 tednih), proti enakomerni razporeditvi:
  nobena različica ni boljša v obeh oknih. 12 tednov, top 2: v načrtu
  +0,16, v hold-outu **−0,83 [−1,51, −0,32]**, torej značilno slabše.
  1 teden, top 1: v načrtu −1,13 [−1,93, −0,42]. Samo BTC je v načrtu
  boljši od vseh rotacij (Sortino 0,82).

### Spremljanje naprej (`testing/predreg_spremljanje.md`)

Merilo je zapisano 2026-11-26, pred kakršnim koli pogledom na podatke po
2026-11-21. `spremljanje.py` vsakič prenese sveže cene.

- **Alti po BTC signalu:** odločitev 2027-05-31. Izhodišče ob zapisu:
  okno E (od 2026-08-31, 86 dni) d −0,093, delež d ≤ 0 je 57 %.
- **Coinbase premija kot filter:** odločitev 2027-11-30, samo opazovanje.

### Coinbase premija, druga analiza (`coinbase_premija2.py`)

Premija v projektu prej ni bila testirana. Na spletu ni nobene študije, ki bi
njeno napovedno moč preverila na obdobju, ki ga raziskovalec ni videl. Obstajajo
le komentarji analitikov (CryptoQuant, CoinDesk). Ti opozarjajo na popravek za
USDT, ki je tu upoštevan.

**Meritev**
- Urne cene od 2021-05 so zamrznjene v `celovita/*_1h_od2021.parquet`
  (48.649 ur).
- Posnetek ob polnoči se z urnim povprečjem dneva ujema le s korelacijo 0,43.
  Prva analiza je torej uporabila hrupno meritev.

**Napoved, 7-dnevno povprečje premije → naslednjih 7 dni**

Kontrole so donos dneva, 7 in 30 dni ter BTC nad 200-dnevnim povprečjem.
Vrednosti so t, v obliki načrt / hold-out:

| meritev | BTC | ETH | SOL | BNB | LINK |
|---|---|---|---|---|---|
| ameriške ure (14–21 UTC), neprekrivajoče | 2,2 / 2,2 | 2,7 / 2,0 | 1,2 / 1,9 | 2,6 / 1,9 | 2,3 / 1,4 |
| povprečje 24 ur, neprekrivajoče | 1,1 / 2,6 | 1,0 / 2,5 | 0,8 / 2,7 | 1,2 / 2,3 | 1,5 / 2,3 |
| brez popravka za USDT, neprekrivajoče | −0,3 / 1,6 | 0,3 / 1,4 | −0,3 / 1,1 | −0,2 / 1,8 | −0,2 / 0,7 |

Vnaprej zapisani prag (povprečni neprekrivajoči t > 2 v obeh oknih) dosežeta
le BTC in na meji ETH, in to le pri meritvi v ameriških urah. To je ena od
osmih preizkušenih različic meritve, zato je treba upoštevati, da sem izbiral.

**Robustnost**
- Placebo s premešanimi tedni, 100 ponovitev: pravi t je 2,72, 95. centil
  placeba 2,10, nobena ponovitev ga ne doseže. Premija torej ni le
  posledica obstojnega napovednika.
- Po polletjih je povprečje pozitivno v 10 od 11, značilno pa predvsem v
  2023 H2 in 2026.
- BTC brez 2026: t 1,66, samo 2026: t 3,38.

**Pravila na BTC rokavu Lean**

Uporabljeno je 7-dnevno povprečje 24-urne premije. Vrednosti so d Sortino,
v oklepaju delež bootstrap ponovitev z d > 0:

| pravilo | načrt | hold-out |
|---|---|---|
| vstop šele pri premiji > 0 | +0,01 (60 %), 0 drugačnih dni | +0,01 (62 %), 0 drugačnih dni |
| izstop tudi pri premiji < 0 | −0,25 (1 %) | −0,22 (30 %) |
| oboje | −0,21 (11 %) | +0,01 (49 %) |

Samostojno pravilo (BTC samo pri premiji > 0) proti samemu držanju in Lean,
Sortino:

| | premija | držanje | Lean |
|---|---|---|---|
| načrt | 0,63 | 0,66 | 1,38 |
| hold-out | 1,12 | −0,35 | 0,12 |

**Sodba:** premija nosi nekaj prave informacije, ki je najjasnejša v
ameriških urah. Kot dodatek k Lean ne prinese nič: vstopni filter se nikoli
ne sproži, izstopni škodi v obeh oknih. Ostane v spremljanju, ne uvaja se.
