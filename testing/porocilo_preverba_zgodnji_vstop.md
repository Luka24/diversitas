# Poročilo: preverba zgodnjega delnega vstopa (2026-12-15)

Načrt: `testing/nacrt_preverba_zgodnji_vstop.md` (zapisan pred izračunom).
Skripti: `testing/scripts/preverba_zgodnji_vstop.py`, `testing/scripts/preverba_epizode.py`.
Podatki: `testing/data/preverba_zgodnji_vstop.json`, `testing/data/preverba_epizode.json`.
Provizija 0,3 % na stran, V90 izklopljen, brez izhoda pri izgubi. Pravilo »BTC v trendu,
40 dni« je izračunano z isto funkcijo kot produkcijski `hedged_mask` (preverjeno: enako).

## A. Placebo (BTC signal krožno zamaknjen, 500 zamikov, 43 drugih kovancev)

| | pravi BTC | zamiki, mediana | p |
|---|---|---|---|
| delež kovancev z boljšim CAGR, celotna dolžina | 88 % | 37 % | 0,034 |
| povprečna razlika CAGR, celotna dolžina | +6,5 točke | −1,7 | 0,062 |
| delež boljših, 5 let | 81 % | 19 % | 0,044 |
| povprečna razlika CAGR, 5 let | +4,6 | −5,3 | 0,036 |

Merilo (p ≤ 0,05 na celotni dolžini): izpolnjeno za delež, mejno neizpolnjeno za
povprečje. Čas vstopa ob začetku BTC trenda je boljši od naključnega, a dokaz je šibak.

## B. Obdobje pred oknom izbire (43 kovancev)

| | boljši CAGR | mediana razlike CAGR | mediana razlike padca |
|---|---|---|---|
| do 2021-11 skupaj | 71 % | +7,0 | 0,0 |
| 2019 (n 14) | 7 % | −9,3 | −9,7 |
| 2020 (n 27) | 48 % | −1,7 | −2,1 |
| 2021 do nov. | 85 % | +35,6 | 0,0 |

Vsa prednost pred 2021-12 je iz sezone altov 2021. Leto 2019 je jasno slabše.

## Epizode (enota = začetek BTC trenda, 43 kovancev + 5 altov knjige)

24 epizod od 2017, 16 pozitivnih (mediana čez kovance). Od 2021-12: 9 epizod, 5
pozitivnih; vsota median +16,8, brez najboljše (2024-10) −0,6. Izgube so epizode, ko
BTC zraste, alti pa ne sledijo 40 dni (2019-08, 2024-05, 2024-12, 2025-05: okoli
−10 do −12 % rokava). Pri razpršenosti okoli 10 točk na epizodo in povprečju okoli
+3 bi za statistično potrditev potrebovali okoli 40 epizod, kar je približno 20 let.

## C. Obstoječi pogoji z nižjimi mejami

Nobena od 20 različic ne izpolni meril. Knjiga, 5 let (CAGR / max DD): danes
12,9 / −20,1; najboljša hitra različica »naklon« 12,7 / −20,1 (skoraj ne spremeni
ničesar); »vse blago« 9,2 / −25,3; »vse močno« 10,4 / −28,2.
Na 43 kovancih je najbližje meri »vse blago« (65 % / 63 % pred 2021-12), a na knjigi
izgubi 3,7 točke CAGR in poglobi padec za 5 točk. Režim in naklon na drugih kovancih
ne spremenita ničesar (mediana 0). Nižje meje dajo več lažnih začetkov.

## Sklep

- Nižjih meja obstoječih pogojev ne uvedemo.
- »BTC v trendu, 50 %, 40 dni«: mehanizem prestane placebo mejno; prednost je skoncentrirana
  v nekaj epizodah in v letih sezone altov. Je razumna majhna stava, ne dokazana izboljšava.
  Potrditi je ni mogoče v doglednem času; pravilo za umik naj omeji škodo, ne dokazuje.

## Dopolnilo C (pravo znižanje meje pri režimu in naklonu)

Prvotni »režim« in »naklon« sta spreminjala dolžino obdobja (MA 150/100, naklon 5/2 dni),
kar pogoja ne naredi nujno lažjega. Dopolnilo (`testing/scripts/preverba_meje2.py`):
režim dovoli ceno do 5 % / 10 % pod MA200 ali je izklopljen; naklon dovoli trackline
do 2 % / 5 % pod vrednostjo pred 10 dnevi ali je izklopljen.

Knjiga, 5 let (CAGR / max DD), danes 12,9 / −20,1:
- režim: 9,4–10,5 / −23,4 do −26,4; zadnjih 12 mesecev −3 do −5 % namesto +1,5 %.
- naklon: 11,4–12,8 / −25,3 do −26,2; zadnjih 12 mesecev +3 do +4 %.
- Donchian 0,60 + potrditev 2/8: 11,2 / −23,8.

43 kovancev, 5 let: boljši CAGR pri 35–51 %. Naklon je pred 2021-12 boljši pri 59–85 %,
v zadnjih 5 letih pa le pri 35–40 % in z globljim padcem (mediana −2 do −4 točke):
neskladno, ne izpolni meril. Sklep ostane: nižjih meja ne uvedemo.
