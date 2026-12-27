# HEDGED »BTC že v trendu«: testi negotovosti

Stanje 15. 12. 2026. Načrt: `testing/nacrt_negotovost.md` (tu brez ciljanja
volatilnosti). Skripta `testing/scripts/negotovost_hedged.py`, rezultati
`testing/data/negotovost_hedged.json`. Produkcijska koda, provizija 0,30 %.

## Knjiga (BTC 50 %, alti po 10 %)

| | od 2017 CAGR / max DD | 5 let CAGR / max DD | 2,5 leti CAGR / max DD |
|---|---|---|---|
| danes | 40,2 % / −38,3 % | 12,9 % / −20,1 % | 7,6 % / −16,3 % |
| HEDGED 25 % | 42,5 % / −36,8 % | 13,9 % / −20,2 % | 7,8 % / −18,0 % |
| HEDGED 33 % | 43,6 % / −36,6 % | 14,4 % / −20,2 % | 7,9 % / −18,7 % |
| HEDGED 50 % | 46,0 % / −37,3 % | 15,3 % / −20,3 % | 8,1 % / −20,0 % |
| HEDGED 67 % | 48,7 % / −37,8 % | 16,2 % / −21,7 % | 8,3 % / −21,3 % |
| HEDGED 100 % | 54,2 % / −38,8 % | 17,9 % / −25,8 % | 8,6 % / −23,6 % |

Ni vrha: večji delež prinese več donosa in v zadnjih letih globlji padec.

## Testi

1. **Mehanizem** (BTC vstopi, alt še ne; ali alt vstopi v 60 dneh), 48 altov:
   2020–21 69 %, 2022–23 51 %, 2024–26 49 %. Zamik 11 → 16 → 28 dni. Mediana
   cene alta med čakanjem +19 % → +12 % → +3 %. Mehanizem še deluje, a slabi.
2. **42 kovancev izven knjige, zadnjih 5 let, skupni bootstrap:**
   - proti danes: boljši 27/42, verjetnost pozitivnega povprečja 56 % (H25 in H50)
   - proti kontroli z enako izpostavljenostjo: 36–37/42, verjetnost 83–84 %
   - od 2019 (13 kovancev): 11–12/13, verjetnost 65–79 %
3. **300 umetnih 5-letnih zgodovin** (BTC, ETH, BNB, LINK od 2019, blok 20 dni):
   - H25: več donosa v 79 %, plitvejši padec v 21 %, boljši Calmar v 70 %;
     mediana +1,2 točke CAGR, −1,0 točke padca; v 5 % najslabših −5,1 točke padca
   - H50: 77 %, 16 %, 67 %; +2,6 točke CAGR, −2,9 točke padca; rep −10,5 točke
4. **Drseča dveletna okna (32):** boljši Calmar v 20–21, padec ne globlji le v 5–7.
5. **Popravek za iskanje:** PBO (CSCV, 16 blokov) 0,70; test resničnosti čez
   deleže 25–100 %: najboljši 100 %, p = 0,06.
6. **Izvedba dan kasneje:** vse slabše, vrstni red enak. Posli: alti +1,4 do
   +2,6 na kovanec na leto.

## Merila iz načrta

| merilo | H25 | H50 |
|---|---|---|
| mehanizem ni padel na pol | da | da |
| verjetnost pozitivnega učinka čez kovance ≥ 70 % (proti danes) | ne (56 %) | ne (56 %) |
| v 5 % najslabših poti padec ne globlji za več kot 3 točke | ne (−5,1) | ne (−10,5) |
| plato, ne vrh | da | da |

## Sklep

HEDGED ni »zastonj izboljšava«, ampak gumb: več donosa za globlji padec. Je
boljši način, kako dodati izpostavljenost, kot dvigniti dno (83 % proti
kontroli), ni pa jasno boljši od tega, da izpostavljenosti ne dodamo (56 %).
Samostojno ne prestane meril. Naslednji korak: isti testi v kombinaciji s
ciljanjem volatilnosti, ki naj bi globlji padec izravnal.
