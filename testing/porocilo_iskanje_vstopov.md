# Iskanje pravočasnejših vstopov: prvi rezultati

Stanje 15. 12. 2026. Načrt: `testing/nacrt_iskanje_vstopov.md`. Računano na
gruči (54 nalog), rezultati v `testing/data/iskanje/zdruzeno.json`.

## Mreža

216 nastavitev osnovnega vstopa × 139 zgodnjih delnih vstopov = 30.024
kombinacij na 49 kovancih. Izbira 2021-12 do 2025-11, preverba zadnjih 12
mesecev (2025-12 do 2026-11).

- skozi sito (posli ≤ 17, padec ne globlji za več kot 3 točke, pravočasnost boljša): 2.551
- tudi pri ≥ 70 % drugih kovancev boljša pravočasnost: 2.402
- tudi plato: 955
- PBO čez celo mrežo (Sharpe): 0,57, kar pomeni, da izbira najboljšega po donosu ni zanesljiva

Najboljši po pravočasnosti: delni vstop 50 %, ujame 46 % vzpona (danes 32 %),
na pol pozicije ~15 dni po dnu (danes 30).

## Ključna ugotovitev

Spreminjanje osnovnega vstopa (krajši Donchian, potrditev 1 dan) poglobi padce.
Najbolje deluje **današnji osnovni vstop + zgodnji delni vstop**:

| | zadnjih 12 mes. CAGR / max DD | 3 leta | 5 let | posli na alt na leto (5 let) |
|---|---|---|---|---|
| danes | 1,5 % / −16,3 % | 22,4 % / −16,3 % | 12,9 % / −20,1 % | 4,0 |
| + alt prehiteva BTC (20 dni), 50 %, do 40 dni | 2,7 % / −17,1 % | 23,7 % / −17,6 % | 15,8 % / −18,9 % | 12,8 |
| + umiritev po padcu, 50 %, do 40 dni | 8,7 % / −16,2 % | 30,1 % / −19,1 % | 16,7 % / −22,3 % | 9,9 |
| + višji dno, 50 %, do 40 dni | 5,1 % / −16,2 % | 26,7 % / −20,9 % | 17,4 % / −21,2 % | 9,7 |
| + BTC že v trendu (H5) za primerjavo | 1,1 % / −16,8 % | 24,2 % / −20,2 % | 15,2 % / −20,3 % | 6,0 |

»Do 40 dni«: delni vstop traja največ 40 dni, do polnega vstopa ali do izgube 10 %.

## Kaj še manjka pred odločitvijo

1. Te tri plasti so izbrane po pogledu na rezultate; za vsako še: drugi kovanci
   (iz istih podatkov), plato po parametrih (n, q, dnevi), umetne zgodovine.
2. Posli: 10–13 na alt na leto, pod mejo 17, a 2,5–3× več kot danes.

## Dodatek: preverba na 43 kovancih izven knjige (zadnjih 5 let, današnji osnovni vstop)

| plast | boljši CAGR | boljši Calmar | mediana razlike max DD | zadnjih 12 mes.: boljši CAGR |
|---|---|---|---|---|
| BTC že v trendu, 50 %, do 40 dni ali −10 % | 93 % | 91 % | +2,1 (plitvejši) | 57 % |
| BTC že v trendu, 25 %, do 40 dni | 93 % | 86 % | +2,5 | 55 % |
| BTC že v trendu, 50 %, dokler znak (zdajšnji H5) | 40 % | 42 % | −4,7 | 45 % |
| umiritev q 0,8, 50 %, do 40 dni | 53 % | 51 % | −4,1 | 48 % |
| umiritev q 1,0, 25 %, do 40 dni | 67 % | 63 % | +0,3 | 50 % |
| višji dno, 50 %, do 40 dni | 56 % | 47 % | −5,3 | 48 % |
| alt prehiteva BTC (20), 50 %, do 40 dni | 63 % | 67 % | −2,8 | 30 % |

Knjiga, BTC že v trendu 50 % do 40 dni: 5 let 14,3 % / −18,2 % (danes 12,9 % / −20,1 %),
3 leta 22,9 % / −17,3 % (22,4 % / −16,3 %), zadnjih 12 mes. enako kot danes.
Posli na alt +1,5 na leto. Plato: 25/50 % in 20/40 dni dajo podobno.

Sklep: »umiritev« je bila na knjigi dobra deloma po naključju. Robustna je le
različica »BTC že v trendu« z omejitvijo trajanja in izgube.
