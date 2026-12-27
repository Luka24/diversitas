# Vse možnosti še enkrat, na zadnjih petih letih

Stanje 14. decembra 2026. Načrt in merila: `testing/nacrt_zadnjih_5_let.md`,
zapisana pred zagonom. Skripta `testing/scripts/zadnjih5.py`, rezultati
`testing/data/zadnjih5.json`. Okno 2021-12-01 do 2026-11-21, knjiga BTC 50 %,
alti po 10 %, začne s ciljnimi utežmi na začetku okna, 0,30 % na stran.

## Povzetek

Od 27 možnosti vnaprej postavljeno merilo prestanejo štiri: **ciljanje
volatilnosti 40, 50 in 60 %** ter **dno 0 %**. Vse druge ne, tudi MIX in
trenutno uvedeni MIX+V90.

**Priporočam ciljanje volatilnosti 50 % brez mešanja signalov:**

| zadnjih 5 let | danes (brez dodatkov) | vol 50 % | vol 40 % | MIX+V90 (zdaj v kodi) |
|---|---|---|---|---|
| letni donos | 12,9 % | **13,8 %** | 12,7 % | 15,5 % |
| najhujši padec | −20,1 % | **−17,3 %** | −14,8 % | −19,2 % |
| Calmar | 0,64 | **0,80** | 0,86 | 0,81 |
| Sortino | 1,03 | 1,17 | 1,20 | 1,13 |
| Ulcer | 10,9 | 8,9 | 7,7 | 11,0 |
| najslabših 12 mesecev | −14,3 % | −11,7 % | −10,1 % | −13,2 % |
| Calmar 1. polovica / 2. polovica | 1,00 / 0,46 | 1,14 / 0,65 | 1,20 / 0,63 | 1,46 / **0,36** |
| kovanci izven knjige, boljši Calmar | | **40 od 42** | 39 od 42 | |

MIX+V90 ima na petih letih lepše številke samo zaradi rasti 2022-11 do 2024-03
(+20 točk). V drugi polovici (od junija 2024) je slabši od osnove. MIX sam je
boljši le pri 21 od 42 kovancev izven knjige.

## Vse možnosti

| možnost | letno | padec | Calmar | 1. pol. | 2. pol. | izven knjige | prestane |
|---|---|---|---|---|---|---|---|
| osnova | 12,9 % | −20,1 % | 0,64 | 1,00 | 0,46 | | |
| vol 40 % | 12,7 % | −14,8 % | 0,86 | 1,20 | 0,63 | 39/42 | da |
| vol 50 % | 13,8 % | −17,3 % | 0,80 | 1,14 | 0,65 | 40/42 | da |
| vol 60 % | 13,6 % | −18,6 % | 0,73 | 1,05 | 0,59 | 39/42 | da |
| vol 70 % | 13,1 % | −19,7 % | 0,66 | 0,98 | 0,54 | 38/42 | ne |
| vol 90 % | 12,9 % | −20,0 % | 0,64 | 0,98 | 0,50 | 33/42 | ne |
| vol relativno | 12,9 % | −19,9 % | 0,65 | 0,99 | 0,50 | 28/42 | ne |
| alti po BTC | 18,0 % | −26,2 % | 0,69 | 1,93 | 0,20 | 14/42 | ne |
| alti lasten ALI BTC | 17,9 % | −25,8 % | 0,69 | 1,54 | 0,37 | 12/42 | ne |
| alti lasten IN BTC | 12,7 % | −16,7 % | 0,76 | 1,30 | 0,21 | 19/42 | ne |
| alti MIX | 15,4 % | −19,6 % | 0,79 | 1,46 | 0,31 | 21/42 | ne |
| alti H5 | 15,2 % | −20,3 % | 0,75 | 1,26 | 0,40 | 18/42 | ne |
| H1 | 12,8 % | −20,7 % | 0,62 | 1,00 | 0,40 | 20/42 | ne |
| H2 | 12,8 % | −25,1 % | 0,51 | 0,76 | 0,46 | 5/42 | ne |
| H3 | 13,5 % | −21,9 % | 0,62 | 0,99 | 0,50 | 16/42 | ne |
| H4 | 11,5 % | −25,5 % | 0,45 | 0,77 | 0,19 | 12/42 | ne |
| H5v | 14,5 % | −19,5 % | 0,74 | 1,17 | 0,43 | 18/42 | ne |
| premor 0 dni | 14,4 % | −21,0 % | 0,69 | 0,98 | 0,65 | 14/42 | ne |
| potrditev 1 dan | 10,8 % | −31,2 % | 0,35 | 0,36 | 0,64 | 27/42 | ne |
| izstop 1 dan | 13,3 % | −21,2 % | 0,63 | 0,99 | 0,40 | 23/42 | ne |
| izstop 2 dni | 12,6 % | −20,9 % | 0,60 | 0,95 | 0,43 | 22/42 | ne |
| izstop 4 dni | 10,8 % | −21,1 % | 0,51 | 0,91 | 0,24 | 15/42 | ne |
| izstop 5 dni | 11,8 % | −21,7 % | 0,54 | 1,04 | 0,19 | 14/42 | ne |
| dno 0 % | 13,2 % | −18,9 % | 0,70 | 1,07 | 0,50 | 35/42 | da |
| dno 10 % | 12,5 % | −22,2 % | 0,56 | 0,90 | 0,41 | 7/42 | ne |
| enake uteži | 8,9 % | −22,7 % | 0,39 | 0,56 | 0,41 | | ne |
| tri sredstva | 12,6 % | −21,4 % | 0,59 | 1,24 | 0,06 | | ne |
| mesečno uravnavanje | 14,2 % | −20,4 % | 0,70 | 0,94 | 0,59 | | ne |
| MIX+V90 (v kodi) | 15,5 % | −19,2 % | 0,81 | 1,46 | 0,36 | | ne |

Kombinacija (del G načrta) ni bila izračunana, ker pogoj zanjo ni izpolnjen:
iz skupine C ni prestala nobena možnost.

## Kar govori za ciljanje volatilnosti 50 %

1. **Obe polovici v isto smer**, Calmar 1,14 proti 1,00 in 0,65 proti 0,46.
2. **Kovanci izven knjige**: boljši Calmar pri 40 od 42.
3. **Ni le manj tveganja.** Osnova, zmanjšana na enako izpostavljenost (30,9 %),
   ima letno 12,1 %, padec −18,8 %, Calmar 0,65. Vol 50 % ima pri enaki
   izpostavljenosti več donosa in manj padca.
4. **Učinek je monoton**: nižji cilj, večji učinek na padec, brez preskokov.
5. **Ustreza spremembi trga.** Cilj 90 % je bil umerjen na nekdanjo
   volatilnost in danes pri BTC, ETH in BNB ne poseže nikoli. Cilj 50 % v trendu
   poseže pri BTC v 19 % dni, ETH 85 %, BNB 37 %, SOL, LINK in HYPE skoraj vedno.

## Kar govori proti

1. **Popravek za iskanje** čez 27 možnosti: p za Calmar 0,92 (vol 50 %), 0,78
   (vol 40 %). Ni dokazano.
2. **V močni rasti izgubi.** V fazi rasti 2022-11 do 2024-03 je donos nižji za
   8 točk (vol 40 %: 18 točk). Leto 2023: 30,5 % proti 33,9 %.
3. **Cilj sem izbral med petimi** na istem oknu, ki ga ocenjujem.
4. **Drseča izbira** (vsako leto najboljša po zadnjih dveh letih) je slabša od
   osnove: Calmar 0,77 proti 1,15. Lovljenje zadnjega zmagovalca škodi. Zato
   izbiram eno pravilo vnaprej, ne vsako leto drugo.

## Predlog

1. V kodi: `alt_btc_mix = False`, `target_vol_pct = 50`. Pas 10 točk ostane.
2. Pravilo za umik ostane, primerja pa vol 50 % z osnovo brez dodatkov.
3. Dno 0 % je majhna izboljšava (Calmar 0,70) in nasprotuje razlogu za dno
   (zavarovanje proti napaki signala). Ne priporočam spremembe.
