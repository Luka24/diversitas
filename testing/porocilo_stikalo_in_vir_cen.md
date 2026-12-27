# Staro pravilo privzeto, stikalo 75 % in vir cen (2026-12-27)

## Kaj je spremenjeno

1. **Privzeto spet velja staro pravilo.** Vsak kovanec gleda samo svoj signal in
   drži 100 % ali 5 %. MIX in omejitev volatilnosti (V90) sta izklopljena.
2. **Stikalo »Alt kupi z BTC: 75 %, do 40 dni«** je na straneh Lean, alti in
   sestava, privzeto izklopljeno. Ko gre BTC v trend, alt pa še ne, alt dobi 75 %
   za največ 40 dni ali do svojega nakupa. Pravilo je zapisano na enem mestu,
   `config.BTC_V_TRENDU_75`.
3. **Vir cen.** BNB se bere z Binance (rezerva Coinbase). Signal BTC za alte se
   bere iz istih sveč kot stran BTC, torej s Coinbase.

Stikalo vključi tudi V90, ker je bilo pravilo tako izmerjeno: pri letni
volatilnosti nad 90 % se pozicija zmanjša, tudi pri BTC. Pravilo nima izstopa ob
izgubi in alta ne proda, ko BTC izstopi.

## Številke knjige (BTC 50 %, pet altov po 10 %, zamrznjene cene do 2026-11-21, strošek 0,30 % na stran)

Letni donos / največji padec v %.

| | 12 mesecev | 3 leta | 5 let | od 2017 |
|---|---|---|---|---|
| Staro pravilo (privzeto) | 1,5 / −16,3 | 22,4 / −16,3 | 12,9 / −20,1 | 40,2 / −38,3 |
| Stikalo 75 % | 1,6 / −16,3 | 22,6 / −18,4 | 14,6 / −18,1 | 43,9 / −34,4 |
| Stikalo 75 %, kot je bilo v testu | 1,6 / −16,3 | 23,0 / −18,2 | 14,7 / −18,0 | 44,6 / −34,7 |

Zadnji dve vrstici se razlikujeta zaradi popravljene napake. Test je pri ETH
(2016-12-05) in HYPE (2025-06-22) na prvi dan uporabnih podatkov kupil sredi BTC
trenda, čeprav se trend tisti dan ni začel. Z starim izračunom koda da testne
številke točno. Starejša poročila niso preračunana.

## Vir cen: kaj se spremeni

- BNB: s Coinbase 232 uporabnih dni (od 2026-05-09), z Binance 3139 (od
  2018-05-24). V skupnih 232 dneh je signal enak vsak dan. Popravek torej ne
  spremeni današnjega signala, doda pa zgodovino.
- BTC za alte: pri izklopljenem stikalu ne vpliva na nič, ker ga nihče ne bere.
  Pri vklopljenem je signal BTC med viroma različen 75 od 3220 dni.
  Petletni letni donos z BTC z Binance → s Coinbase: SOL 18,5 → 12,8,
  BNB 11,7 → 12,4, ETH, LINK in HYPE do 0,1 točke. Razlog za Coinbase ni boljši
  donos, ampak da alti gledajo isti BTC signal, kot ga kaže stran BTC. Skok pri
  SOL pokaže, kako občutljivo je pravilo 75 % na posamezen posel.
- Na tem računalniku Binance deluje. Ob izpadu glavnega naslova prevzame drugi
  Binance naslov z enakimi zaprtimi svečami, ob izpadu obeh Coinbase z rdečim
  opozorilom. Na Streamlit Cloud glavni naslov vrača 451. Drugi tam **ni
  preverjen**; če je tudi ta zaprt, bo stran BNB tam kazala opozorilo in
  kratko zgodovino.

## Preverba

1. Koda strani proti shranjenim testnim številkam: staro pravilo enako v vseh
   oknih in letih; 75 % enako po izklopu zgornjega popravka.
2. Pravilo, napisano še enkrat iz opisa, dan za dnem: delež in posli enaki za vseh
   šest kovancev, pri obeh nastavitvah.
3. Privzeto stanje proti prejšnji različici v gitu: signali enaki vse dni,
   grafi enaki do zaokroževanja (BTC, ETH, SOL, LINK, HYPE).
4. Stran Lean proti strani altov: 336 grafov brez razlike pred zadnjim popravkom
   in 192 po njem. Delež in posli na strani sestave so enaki Leanovim.
5. Testi: 89 in 54 uspešnih. `test_wfo.py` ni pognan, ker manjka paket optuna.

Med preverbo popravljeno še: okno enega leta je naložilo premalo zgodovine, zato je
letni donos odstopal do 0,36 točke. Zdaj strani naložijo 400 dni več.

## Kaj ostaja odprto

- Prednost pravila 75 % ni statistično dokazana. V zadnjih treh letih je knjiga
  skoraj enaka, padec pa za 2 točki globlji; SOL in LINK sta s pravilom slabša.
- Seznam poslov in oznake BUY/SELL kažejo samo lasten signal, ne delnih nakupov.
