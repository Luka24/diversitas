# Načrt: kako odločati, ko gotovosti ni (vol 50 % in »BTC že v trendu«)

Zapisano 2026-12-15, PRED zagonom. Merila v delu 4 se po pogledu na rezultate
ne spreminjajo.

## 0. Izhodišče

Pri kriptu gotovosti ne bo nikoli. Imamo okoli 10 let podatkov, en trg in
močno povezane kovance. Izboljšave, ki jih iščemo (Calmar +0,1 do +0,3), so
manjše od šuma: za dokaz bi rabili desetletja (porocilo_hedged_vstop.md, del 6).

Zato cilj ni »dokaz«, ampak **odločitev pod negotovostjo**: koliko teže dati
pravilu, s kakšnim tveganjem napake in kdaj ga opustiti.

## 1. Kako to rešujejo drugi

| pristop | kdo | kaj vzamemo |
|---|---|---|
| Najprej ekonomski razlog, backtest le preveri, da ne škodi | Harvey in Liu, *Backtesting* (JPM 2015); praksa AQR, Man | Za vsako pravilo zapišemo mehanizem in ga posebej preverimo (del 3, test 1). |
| Popravek za število preizkusov | White (2000), Hansen (2005), Harvey in Liu (2015) | Testiramo le tri vnaprej izbrane kandidate; poročamo popravek za vse ideje v projektu. |
| Verjetnost prenaučenosti (PBO, CSCV) | Bailey, Borwein, López de Prado, Zhu (J. Computational Finance 2017) | PBO čez kandidate in sosednje nastavitve. |
| Deflated Sharpe | Bailey in López de Prado (2014) | Sharpe, zmanjšan za število preizkusov in dolžino vzorca. |
| Bayesovo krčenje, združevanje dokazov čez mnogo trgov | Jensen, Kelly, Pedersen, *Is There a Replication Crisis in Finance?* (JF 2023) | Hierarhična ocena učinka čez 43+ kovancev namesto štetja »boljši pri X od Y«. |
| Sintetični podatki: prevzorči cene, nato poženi pravilo | López de Prado, *Advances in Financial ML*, pogl. 13; Politis in Romano (stacionarni bootstrap) | 1000 umetnih 5-letnih zgodovin, ki ohranijo povezanost kovancev. |
| Ne optimiziraj, mešaj; robustnost namesto natančnosti | Carver, *Systematic Trading* (2015); Rozario idr. (2020) o krhkosti optimumov | Zahtevamo plato pri sosednjih nastavitvah; delna teža namesto da/ne. |
| Širina: več kovancev, manj šuma | Man AHL, *In crypto we trend* | Test na čim več kovancih, tudi propadlih. |
| Postopen prehod v živo z vnaprej zapisanim umikom | običajna praksa skladov | Senčno spremljanje v dashboardu, nato delna teža, nato polna. |

## 2. Kandidati (samo trije, vnaprej)

| | opis |
|---|---|
| K0 | danes (kontrola) |
| K1 | ciljanje volatilnosti 50 %, pas 20 |
| K2 | K1 + »BTC že v trendu« s 25 % |
| K3 | K1 + »BTC že v trendu« s 50 % |

Plus kontrola z enako izpostavljenostjo za vsakega (K0 z višjim dnom).
Vse ostale nastavitve so samo za test robustnosti (test 4), ne za izbiro.

## 3. Testi

1. **Ali mehanizem še drži.** Ali alti BTC-ju še sledijo? Za vsak alt in vsako
   leto: v koliko primerih alt v 60 dneh po vstopu BTC tudi vstopi, z
   kolikšnim zamikom in s kakšnim donosom vmes. Če se odstotek od 2022 jasno
   zmanjšuje, »BTC že v trendu« izgubi razlog, ne glede na backtest.
2. **Kovanci izven knjige s krčenjem.** 43 kovancev (19 propadlih) in vseh
   dostopnih z vsaj 2 leti podatkov. Za vsak kandidat razlika proti K0 in proti
   kontroli. Hierarhični model: ocena povprečnega učinka in razpršenosti med
   kovanci, verjetnost, da je povprečje > 0. Skupni bootstrap po dnevih (isti
   dnevi za vse kovance), ker se kovanci gibljejo skupaj.
3. **Sintetične zgodovine.** Stacionarni bootstrap skupnih dnevnih donosov BTC
   in altov (blok 20 in 60 dni, občutljivost), 1000 poti po 5 let. Na vsaki poti
   poženem celotno strategijo. Poročam porazdelitev razlike: letni donos,
   najhujši padec, Calmar, delež poti, kjer je kandidat boljši, in 5 % najslabših
   poti (rep).
4. **Sosednje nastavitve (plato).** Cilj volatilnosti 40/50/60, pas 10/20/30,
   lookback 30/60/90, delež 25/33/50 %. Toplotna karta Calmarja in padca.
   Zahteva: izbrana nastavitev ni osamljen vrh; sosedje so v 80 % njenega učinka.
5. **Čas in režimi.** Drseča dveletna okna po četrtletjih, faze rasti in padca
   (Bry-Boschan), zadnjih 5 in 2,5 leta. Delež oken, kjer je kandidat boljši.
6. **Popravek za iskanje.** White/Hansen čez K1–K3 in sosednje nastavitve; PBO
   s CSCV (16 blokov); deflated Sharpe ob N = 4 (kandidati) in N ≈ 80 (vse
   ideje projekta).
7. **Stroški in izvedba.** Provizija 0,30 / 0,50 / 1,00 %, izvedba dan kasneje,
   posli na kovanec na leto (meja: največ 17).
8. **Odločitev s pričakovano vrednostjo.** Izmerjeni učinek skrčim proti nič
   (iz testov 2 in 3). Primerjam pričakovani dobiček s ceno napake v 5 %
   najslabših sintetičnih poteh.

## 4. Merila za odločitev, zapisana vnaprej

**K1 (vol 50 %) uvedem**, če velja vse:
- na sintetičnih poteh je najhujši padec manjši v vsaj 70 % poti,
- skrčen učinek na Calmar čez kovance je > 0,
- posli na kovanec ≤ 17 na leto pri provizijah 0,50 %.

**K2 ali K3 (»BTC že v trendu«) dodam**, če velja vse:
- test 1: delež altov, ki BTC sledijo, se od 2022 ni prepolovil,
- test 2: verjetnost pozitivnega povprečnega učinka čez kovance ≥ 70 % (proti K1),
- test 3: v 5 % najslabših poti padec ni globlji od K1 za več kot 3 točke,
- test 4: plato, ne vrh,
- izmed K2 in K3 izberem **manjšega (25 %)**, razen če je K3 boljši v vseh
  zgornjih točkah.

Če nič ne izpolni meril: ostane K1, »BTC že v trendu« ostane v spremljanju.

## 5. Prehod v živo

1. Senčno spremljanje: dashboard že kaže vse načine; mesečno zapišem razliko.
2. Uvedba izbrane teže s pravilom za umik: takojšen umik, če je padec v živo
   za več kot 5 točk globlji od K0 ali K1; pregled po 6 in 12 mesecih.
3. Po 12 mesecih brez umika lahko delež povečam (25 → 50 %), nikoli nad
   nastavitev, ki je prestala test 3.

## 6. Izdelki in čas

Skripte `testing/scripts/negotovost_*.py`, rezultati `testing/data/negotovost_*.json`,
poročilo `testing/porocilo_negotovost.md`. Ocena: testi 1, 2, 4, 5, 7 nekaj ur
računanja; test 3 (1000 poti × 4 kandidati × 6 sredstev) najdlje.

## Viri

- Harvey, Liu: Backtesting, JPM 2015 — https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF
- Bailey, Borwein, López de Prado, Zhu: The Probability of Backtest Overfitting — https://papers.ssrn.com/abstract=2326253
- Jensen, Kelly, Pedersen: Is There a Replication Crisis in Finance? — https://www.nber.org/papers/w28432
- López de Prado: Backtesting on Synthetic Data (AFML, pogl. 13) — https://oreilly.com/library/view/advances-in-financial/9781119482086/c13.xhtml
- Carver: Systematic Trading — https://harriman-house.com/systematic-trading
- Man AHL: In crypto we trend — https://www.man.com/insights/in-crypto-we-trend
- Rozario idr.: A Decade of Evidence of Trend Following Investing in Cryptocurrencies — https://arxiv.org/abs/2009.12155v1
