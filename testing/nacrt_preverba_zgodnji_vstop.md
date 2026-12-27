# Načrt: še dva testa za zgodnji delni vstop (zapisano pred izračunom, 2026-12-15)

## Vprašanji

1. Ali je »BTC že v trendu, 50 %, največ 40 dni« (brez izhoda pri izgubi) smiseln,
   ali je njegova prednost le posledica večje izpostavljenosti altom?
2. Ali bi bil boljši zgodnji delni vstop z obstoječimi pogoji, le z nižjimi mejami
   (hitrejša različica iste strategije)?

Pri vseh izračunih: provizija 0,3 % na stran, znak ob zaključku dneva t velja od t+1,
pot brez uravnavanja med posli (kot produkcija), floor 5 %, V90 izklopljen (enako kot
vse dosedanje primerjave).

## Test A: placebo za čas vstopa (BTC pravilo)

Na 43 drugih kovancih nadomestim BTC signal z isto serijo, krožno zamaknjeno za
naključen zamik med 365 dni in dolžino serije minus 365 dni (500 zamikov). Tako
ostane enako število in dolžina BTC trendov, izgubi pa se poravnava z altom.
Statistika: povprečna razlika CAGR proti danes čez kovance in delež kovancev z boljšim
CAGR, na oknu 5 let (2021-12-01 do 2026-11-21) in na celotni dolžini vsakega kovanca.

Merilo (vnaprej): mehanizem je resničen, če je pravi BTC boljši od vsaj 95 % zamikov
(p ≤ 0,05) na celotni dolžini. Okno 5 let je bilo uporabljeno pri izbiri, zato je
tam rezultat le podporen.

## Test B: časovna preverba na drugih kovancih

Na 43 drugih kovancih obdobje pred oknom izbire (do 2021-11-30) ni bilo uporabljeno
pri izbiri pravila. Poročam po letih 2019, 2020 in 2021 ter skupaj. Pozor: vsebuje
leto 2021 (sezona altov), zato je pričakovano ugodno za pravilo; ločeno poročam
2019–2020.

## Test C: obstoječi pogoji z nižjimi mejami (hitra različica)

Hitra različica je ista strategija z zrahljanimi mejami. Ko je hitra v trendu,
običajna pa ne, je sredstvo na 50 %. Velja na vseh šestih sredstvih in na 43 drugih
kovancih. Dve stopnji zrahljanja na pogoj, vrednosti določene vnaprej:

| pogoj | danes | blago | močno |
|---|---|---|---|
| potrditev in premor (confirm_bars / reentry_hold) | 3 / 15 | 2 / 8 | 1 / 0 |
| Donchian (donchian_top_frac) | 0,75 | 0,60 | 0,50 |
| naklon tracklina (track_slope_bars) | 10 | 5 | 2 |
| režim (ma_long_len) | 200 | 150 | 100 |
| vse skupaj | | vse blago | vse močno |

Vsaka različica dvakrat: dokler je hitra v trendu, in največ 40 dni (brez izhoda pri
izgubi). Skupaj 20 različic.

Merilo (vnaprej), da je različica vredna nadaljnjega dela; veljati mora vse:
- na 43 kovancih, 5 let: boljši CAGR pri vsaj 60 % kovancev in mediana spremembe padca
  ne globlja od 1 točke;
- na 43 kovancih pred 2021-12: boljši CAGR pri vsaj 55 % kovancev;
- na knjigi, 5 let: CAGR ne slabši in max DD ne globlji za več kot 1 točko;
- obe stopnji istega pogoja kažeta v isto smer (ni osamljen vrh);
- posli: največ 1 dodaten posel na 3 tedne na sredstvo.

Ker je različic 20, je pričakovati eno ali dve »zmagi« po naključju; zato zadnja dva
pogoja.
