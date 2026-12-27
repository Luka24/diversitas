# Načrt: tretje stanje HEDGED (50 %) za zgodnejši vstop na altcoinih

Stanje 14. decembra 2026. Zapisano PRED prvim zagonom. Merila v delu 5 se po
pogledu na rezultate ne spreminjajo.

## 0. Ideja, kot jo razumem

Danes ima Lean dve stanji: BULL (100 %) in BEAR (5 % dno). Predlog je tretje
stanje HEDGED s 50 % kapitala. Vanj bi šli, ko trend kaže prve znake obrata
navzgor, a polni vstopni pogoji še niso izpolnjeni. Izstopi ostanejo enaki.

Hipoteza: izstopi so dobri, vstopi zamujajo, zato bi delni zgodnejši vstop
pobral del rasti, ki jo danes zamudimo, tveganje pa bi ostalo omejeno, ker je
pozicija polovična.

## 1. Kaj že vemo iz repozitorija (ne ponavljam, gradim naprej)

| prejšnji test | ugotovitev | kaj pomeni za HEDGED |
|---|---|---|
| `nacrt_vstopi.txt`, diagnoza na BTC 2021–2026 | zajem rasti 40,0 % pri izpostavljenosti 39,9 %, zajem padcev 35,2 %. Zamuda vstopa povprečno 16 dni, mediana 3. BTC 20 dni pred vstopom +15,7 %, 20 dni po +7,4 % | podpira tvojo hipotezo na BTC. Na altih ni izmerjeno |
| premor 15 dni (`reentry_pause.py`) | različice brez premora boljše samo 2019–2020, potem enake ali slabše | samo odprava premora ne pomaga |
| stopnjevanje k≥2, pozicija k/4 (`graded_*`, del 4 poročila o altih) | BTC Sortino 2,54 proti 2,20, a interval vsebuje 0, prednost iz leta 2020, na validaciji 0 že pred stroški, provizije 3× | najbližji sorodnik ideje. HEDGED se mora razlikovati: ena vmesna stopnja, vezana na prehod v trend, ne na vsak premik pogojev |
| ciljanje volatilnosti | edini dokazan učinek, a le na padcu | delne pozicije same po sebi niso problem |
| alti po BTC signalu | zavrnjeno | za alte ostaja lasten signal |

Pomembno: v poročilu o altih je zapisana tvoja zahteva po binarnih pozicijah.
HEDGED jo opusti. Če to ni več omejitev, je smiselno ponovno pogledati tudi
ciljanje volatilnosti.

## 2. Pregled virov (korak 1)

Iščem, kar je objavljeno o delnih in zgodnjih vstopih pri sledenju trendu:

1. **Hitri in počasni signal, vmesna stanja.** Goulding, Harvey, Mazzoleni,
   *Momentum Turning Points*, in Garg in soavtorji, *Breaking Bad Trends*. Ko se
   hitri in počasni signal ne ujemata, držijo vmesno pozicijo. To je najbližje
   tvoji ideji.
2. **Zvezni signali namesto binarnih.** Baltas in Kosowski, Hurst, Ooi in
   Pedersen, Moskowitz, Ooi in Pedersen: kako velikost pozicije sledi moči
   trenda in kaj to stori prometu.
3. **Postopni vstop in dodajanje.** Turtle pravila in literatura CTA o
   razdelitvi vstopa na dele.
4. **Kripto posebej.** Študije trendnih strategij na altih: koliko je lažnih
   prebojev in kaj stane zgodnji vstop.

Iz virov vzamem samo definicije stanj, ki so tam že uporabljene. Ne izumljam
novih pragov, da ne dodam prostih parametrov.

## 3. Diagnoza na naših podatkih (korak 2), še brez nove strategije

Na vsakem sredstvu posebej (BTC, ETH, SOL, BNB, LINK, HYPE) in na knjigi:

1. **Ali je premisa sploh res na altih?** Zajem rasti in padcev glede na
   izpostavljenost, ločeno za vstope in izstope, kot v `nacrt_vstopi.txt`.
2. **Zamuda vstopa.** Koliko dni in koliko donosa mine od dna pred vstopom do
   vstopa, in od prvega znaka (vsak kandidat za HEDGED posebej) do vstopa.
3. **Lažni začetki.** Kolikokrat se kandidat za HEDGED vklopi in se ne nadaljuje
   v BULL, ter koliko to stane. To je cena ideje.
4. **Kateri pogoj zadnji pade na mesto.** Pri vsakem vstopu: ali je zadnji
   izpolnjen Donchian, naklon tracklina, režim 200 MA, potrditev 3 dni ali
   premor 15 dni. To pove, kje je zamuda.

Če premisa na altih ne drži (vstopi ne zamujajo bistveno bolj, kot je cena
lažnih začetkov), se ustavim in to poročam, brez optimiranja.

## 4. Različice HEDGED (korak 3), največ pet, vse brez novih parametrov

Izstopi iz BULL ostanejo nespremenjeni. Iz HEDGED se gre na 5 % dno, ko pogoj
za HEDGED ne drži več ali se sproži obstoječi izstop (3 dni pod pasom,
blow-off). Iz HEDGED v BULL po obstoječem vstopnem pravilu.

| oznaka | HEDGED velja, ko | od kod |
|---|---|---|
| H0 | nikoli | kontrola, mora reproducirati današnje pozicije bit za bit |
| H1 | vsi vstopni pogoji držijo, a strategija še čaka na potrditev 3 dni ali premor 15 dni | meri samo stroj stanj |
| H2 | cena nad pasom tracklina, polni pogoji ne | obstoječe prikazno stanje NEUTRAL v dashboardu |
| H3 | 3 od 4 vstopnih pogojev | sorodnik stopnjevanja, za primerjavo |
| H4 | definicija iz virov (hitri signal da, počasni ne), če jo viri dajo v obliki brez novih pragov | korak 1 |

50 % je fiksno, ga ne optimiram. Občutljivost samo poročam pri 33 % in 67 %.

## 5. Kako ocenim (korak 4) in merilo za sprejem

**Primerjave:**

1. Proti današnji strategiji (H0).
2. Proti pošteni kontroli z enako izpostavljenostjo: H0 plus stalni dodatek
   izpostavljenosti, tako da je povprečen čas v trgu enak kot pri različici.
   Brez tega HEDGED zmaga samo zato, ker je več v trgu.

**Okna:** trening do 2023-06, validacija do 2025-03, hold-out od 2025-04,
svež hold-out od 2026-08-31 (samo poročan). Plus protokol faz cikla iz poročila
o altih: rastoče in padajoče faze posebej.

**Merila:** Sortino, Calmar, največji padec, Ulcer indeks, CAGR, zajem rasti in
padcev, zamuda vstopa, število poslov, promet, provizije. Parni bločni bootstrap,
blok 20 dni, 2000 vzorcev, 90 % interval. Stroški 0,30 % na stran, občutljivost
0,10 % in 0,50 %.

**Sprejeta je različica, če velja vse:**

1. Na knjigi celo okno: d Sortino > 0 in spodnja meja 90 % intervala > 0.
2. Validacija in hold-out: d Sortino ≥ 0 v obeh.
3. Premaga kontrolo z enako izpostavljenostjo.
4. Največji padec knjige ni globlji za več kot 5 odstotnih točk.
5. Na posameznih altih je boljša pri vsaj 3 od 5.
6. Prednost ostane pri 0,50 % na stran in brez najboljšega leta.

Število preizkusov zabeležim: pet različic, dve občutljivosti, šest sredstev.

## 5b. Dodano 14. 12. 2026, pred zagonom testa na knjigi

Uporabnik sprejema delne pozicije, zato se ponovi ciljanje volatilnosti na
današnji knjigi: pozicija v BULL = min(1, cilj / 60-dnevna volatilnost), cilji
50, 70, 90 %, brez vzvoda, pas 10 točk proti prometu (Carver). Samo poročano,
brez merila za sprejem, ker je bilo že zavrnjeno kot gumb za tveganje.

## 6. Izdelki

- `testing/scripts/hedged_diagnoza.py`, `testing/scripts/hedged_vstop.py`
- `testing/data/hedged_*.json`
- `testing/porocilo_hedged_vstop.md`, kratek povzetek v klepetu in po želji
  stran s slikami

Produkcijske kode (`lean/`) ne spreminjam, dokler ni odločitve.
