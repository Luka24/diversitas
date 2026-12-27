# Tretje stanje HEDGED (50 %) za zgodnejši vstop na altcoinih

Stanje 14. decembra 2026. Načrt in merila: `testing/nacrt_hedged_vstop.md`,
zapisana pred prvim zagonom. Podatki do 21. 11. 2026, 0,30 % na stran.

## Povzetek

**Posodobitev (del 8):** po polni plošči meril je kombinacija MIX+V90 boljša
od današnje strategije pri vseh devetih merilih na celem oknu in od 2020:
letno 46,1 % proti 42,3 %, padec −31,7 % proti −40,5 %, Calmar 1,45 proti 1,04.
Po strogem merilu ni dokazana, je pa najboljši kandidat za izboljšavo.
Spodnji odstavki opisujejo prvotni test čistega stanja HEDGED.

**Ne priporočam uvedbe.** Tvoja opažanja o vstopih držijo: na altcoinih vstop
pride povprečno 27–36 dni po dnu (mediana), ko je cena že 30–50 % višja.
Ampak nobena od štirih definicij zgodnjega znaka ne loči pravih začetkov od
lažnih. Le okoli tretjina zgodnjih znakov preide v pravi trend.

Na knjigi so vse različice na celi zgodovini videti malo boljše (Sortino +0,04
do +0,10). Nobena pa ne izpolni vnaprej postavljenih meril:
- vsi intervali zaupanja vsebujejo nič,
- validacija 2023–2025 je pri H2–H4 jasno negativna,
- brez najboljšega leta prednost izgine pri vseh.

Zgodnji vstop pomaga v letih z močnimi sunki (2017, 2021) in škodi v razgibanih
letih (2019, 2023–24). To je stava na vrsto trga, ne izboljšava.

**Ciljanje volatilnosti** (dodatni del) zmanjša najhujši padec knjige s −40,5 %
na −34,4 % pri skoraj enakem donosu (cilj 90 %). Razlika ni statistično
dokazana. Je možna izbira glede tveganja, ne izboljšava.

## 1. Diagnoza: ali vstopi res zamujajo

Cela zgodovina vsakega sredstva po ogrevanju. »Od dna« pomeni od najnižjega
zaključka med prejšnjim izstopom in vstopom.

| | vstopov | dni od dna (mediana) | rast od dna (mediana) | 20 dni pred vstopom | 20 dni po vstopu | 20 dni po izstopu |
|---|---|---|---|---|---|---|
| BTC | 29 | 18 | +27 % | +23,0 % | +11,8 % | +3,6 % |
| ETH | 24 | 27 | +50 % | +44,2 % | +25,5 % | +9,8 % |
| SOL | 11 | 30 | +42 % | +22,9 % | +19,2 % | +5,5 % |
| BNB | 21 | 36 | +30 % | +20,4 % | +3,1 % | +14,6 % |
| LINK | 18 | 30 | +50 % | +23,5 % | +6,9 % | −1,0 % |
| HYPE | 3 | 22 | +58 % | +35,9 % | +0,4 % | −1,2 % |

**Kaj to pove:**
- **Vstopi zamujajo.** Na altih bolj kot na BTC: 4–5 tednov po dnu, ko je pol
  rasti že mimo.
- **Izstopi niso povsod odlični.** Na BTC, LINK in HYPE cena po izstopu stoji.
  Na ETH, SOL in posebej BNB pa v 20 dneh po izstopu v povprečju še raste.
  Od 2021 je slika boljša za ETH (−8,9 %), BNB ostaja slab (+16,7 %).
- **Zamude ne povzroča stroj stanj.** 3-dnevna potrditev in 15-dnevni premor
  zamakneta vstop le pri 7 od 106 vstopov. Zadnji se skoraj vedno izpolni
  Donchian (zaključek v zgornji četrtini 20-dnevnega razpona) ali naklon
  tracklina. Zamuda je torej v samih pogojih, ki čakajo na potrditev trenda.

**Kandidati za zgodnji znak**, cela zgodovina:

| | kaj | delež dni | epizod | preide v BULL |
|---|---|---|---|---|
| H1 | pogoji držijo, čaka le na potrditev ali premor | 1–4 % | 267 | 106 (40 %) |
| H2 | zaključek nad pasom tracklina | 11–25 % | 292 | 95 (33 %) |
| H3 | 3 od 4 vstopnih pogojev | 5–15 % | 303 | 106 (35 %) |
| H4 | 20-dnevni donos pozitiven (»Rebound« iz Goulding, Harvey, Mazzoleni) | 12–36 % | 621 | 102 (16 %) |

Ko znak pri H2–H4 preide v BULL, sredstvo med epizodo v povprečju zraste
10–40 %. Ko ne, večinoma pade za 1–6 %. Neuspelih epizod je dva- do štirikrat več.

## 2. Test na knjigi

Knjiga: BTC 50 %, ETH, SOL, BNB, LINK, HYPE po 10 %, od 5. 12. 2016. HEDGED
samo na altih, BTC ostane današnji. Kontrola z enako izpostavljenostjo ima
dvignjeno dno, tako da je povprečno v trgu enako kot različica.

| | Sortino | d proti danes [90 % IZ] | d proti kontroli | validacija | hold-out | svež (od sep. 2026) | najhujši padec | brez najboljšega leta | v trgu |
|---|---|---|---|---|---|---|---|---|---|
| danes (H0) | 1,96 | | | 2,39 | 0,30 | −0,71 | −40,5 % | | 36,0 % |
| H1 | 2,00 | +0,04 [−0,05, +0,12] | +0,03 | +0,00 | +0,04 | −0,06 | −39,3 % | −0,00 | 36,0 % |
| H2 | 2,00 | +0,04 [−0,33, +0,36] | +0,01 | **−0,47** | +0,49 | −0,19 | −41,0 % | −0,09 | 39,5 % |
| H3 | 2,06 | +0,10 [−0,27, +0,43] | +0,07 | **−0,42** | +0,23 | −0,22 | −37,1 % | −0,00 | 37,5 % |
| H4 | 2,05 | +0,09 [−0,51, +0,59] | +0,09 | **−1,39** | +0,56 | −0,35 | −41,9 % | −0,02 | 43,4 % |

Stolpci validacija, hold-out in svež so razlika Sortina proti danes, razen v
vrstici H0, kjer je Sortino sam.

**Po letih** (H3, razlika Sortina): 2017 +1,27, 2021 +0,78, 2022 +0,19,
2025 +0,21, a 2019 −0,46, 2020 −0,26, 2023 −0,25, 2024 −0,50. Pozitivnih je 5
od 10 let pri H1–H3, 7 od 10 pri H4.

**Posli:** približno trikrat več. ETH pri H3 ima 147 poslov namesto 48.
Pri 0,50 % na stran ostane razlika skoraj enaka (H3 +0,10), stroški torej niso
glavna težava. Težava je, da prednost ni stabilna.

**Delež 33 % in 67 %** namesto 50 % ne spremeni slike. Večji delež poveča
dobiček v hold-outu in izgubo na validaciji v enakem razmerju.

**Na vseh šestih**, tudi BTC: H3 +0,22 [−0,14, +0,59], validacija −0,46.

**Po sredstvih** (H3): boljši ETH (2,32 proti 2,01), SOL (1,00 proti 0,79),
BNB (1,74 proti 1,21), HYPE (1,29 proti 1,08), slabši LINK (0,44 proti 0,45).

### Merila iz načrta

| merilo | H1 | H2 | H3 | H4 |
|---|---|---|---|---|
| 1 interval na celem oknu nad nič | ne | ne | ne | ne |
| 2 validacija in hold-out ≥ 0 | da | ne | ne | ne |
| 3 boljše od kontrole z enako izpostavljenostjo | da | da | da | da |
| 4 padec ne globlji za več kot 5 točk | da | da | da | da |
| 5 boljše na vsaj 3 od 5 altov | da | da | da | da |
| 6 zdrži pri 0,50 % in brez najboljšega leta | ne | ne | ne | ne |
| **sprejeto** | **ne** | **ne** | **ne** | **ne** |

## 3. Ciljanje volatilnosti

Pozicija v BULL je `min(1, cilj / 60-dnevna volatilnost)`, brez vzvoda.
Posel ob spremembi signala ali ko se cilj od držane pozicije razlikuje za več
kot 10 točk. Na vseh šestih sredstvih, ista knjiga.

| cilj | v trgu | Sortino [90 % IZ razlike] | letni donos | najhujši padec | Ulcer |
|---|---|---|---|---|---|
| danes | 36,0 % | 1,96 | 42,3 % | −40,5 % | 20,6 |
| 90 % | 35,7 % | 2,05 [−0,05, +0,24] | 42,6 % | −34,4 % | 18,4 |
| 70 % | 34,2 % | 2,03 [−0,15, +0,31] | 39,3 % | −32,4 % | 16,7 |
| 50 % | 30,4 % | 2,03 [−0,27, +0,44] | 33,2 % | −27,1 % | 13,1 |

**Razlika v najhujšem padcu** (90 % interval):
- **Proti današnji strategiji:** pri cilju 50 % je padec za 13,4 točke manjši, [+1,9, +20,0], kar je dokazano. Pri ciljih 70 % in 90 % interval vsebuje nič.
- **Proti današnji strategiji z enako izpostavljenostjo:** nobena razlika ni dokazana. Pri cilju 50 % je +8,0 [−3,2, +13,5].

Sklep je enak kot avgusta: ciljanje volatilnosti je gumb za tveganje. Manj
tveganja da manj donosa, učinek, večji od samega zmanjšanja izpostavljenosti,
pa ni dokazan. Cilj 90 % je skoraj zastonj zmanjšanje padca za 6 točk, ker
seže le v najbolj divjih obdobjih, a je nedokazan. V hold-outu je Sortino
celo malo nižji (0,25 proti 0,30).

**Popravek:** v klepetu sem rekel, da je bilo ciljanje volatilnosti prej
zavrnjeno zaradi zahteve po binarnih pozicijah. To je bil le en razlog. Padlo
je tudi na protokolu faz, ker v rastočih fazah izgublja. Današnji rezultat to
potrjuje.

## 4. Preverjanje (drugi pregled)

- **Kontrola:** H0 v novem motorju da pozicije in posle, enake produkciji
  (`position`, `traded_fraction`) na vseh šestih sredstvih.
- **Osnova knjige** se ujema s prejšnjim izračunom v `alti_po_btc_signalu.json`:
  Sortino 1,96, padec −40,5 %, isto okno.
- **Brez pogleda v prihodnost:** stanje se določi ob zaključku dneva in velja
  naslednji dan, 20-dnevni donos uporablja samo pretekle cene.
- **Najdena in popravljena napaka:** pri ciljanju volatilnosti je prvih 60 dni
  vsakega sredstva uporabilo volatilnost iz prihodnosti (`bfill`). Zdaj tam
  ni skaliranja. Številke so se spremenile za največ 0,02 Sortina, sklep ne.
- **Najdena in popravljena napaka:** »brez najboljšega leta« je v prvem zagonu
  vzel delno leto 2016. Zdaj samo cela leta.
- **Omejitve:** HYPE ima 17 mesecev signala, SOL od 2022. BNB cene so z Yahoo.
  Strošek je enoten 0,30 % na stran, tudi za pol pozicije.

## 5. Nove ideje, preizkušene v drugem pregledu

| | ideja | d Sortino [90 % IZ] | validacija | hold-out | svež | brez najb. leta | padec | alti boljši |
|---|---|---|---|---|---|---|---|---|
| H5 | alt na 50 %, ko je BTC v BULL, alt pa ne | +0,07 [−0,14, +0,27] | −0,16 | +0,23 | −0,13 | −0,05 | −37,0 % | 5 od 5 |
| H6 | H3 in BTC v BULL | +0,03 [−0,08, +0,14] | −0,06 | +0,08 | −0,06 | −0,05 | −40,4 % | 4 od 5 |

**H5 je najboljši kandidat v tem krogu.** Je boljši na vseh petih altih,
zmanjša padec knjige s −40,5 % na −37,0 % in dvigne letni donos z 42 % na 48 %.
Vendar enako kot ostali ne prestane meril: interval vsebuje nič, validacija je
negativna, brez leta 2021 prednosti ni.

**Financiranje terminskih pogodb** (funding, Binance, od 2019): ko je strategija
zunaj in je 7-dnevno financiranje negativno, je donos v naslednjih 20 dneh:

| | dni | negativno financiranje | pozitivno |
|---|---|---|---|
| BTC | 260 | +5,3 % | +2,2 % |
| ETH | 227 | +1,8 % | +3,1 % |
| SOL | 548 | +4,7 % | +0,3 % |
| BNB | 791 | +3,7 % | +3,1 % |
| LINK | 182 | +19,5 % | +2,4 % |

Smer ni enotna (ETH obratno), dnevi se prekrivajo, zato je pravih opazovanj
malo. Ne gradim pravila.

## 6. Drugi načini preverjanja, ne le 90 % interval

Skripta: `testing/scripts/hedged_robustnost.py`.

### Zakaj interval sam ne zadošča

Napaka ocene razlike Sortina na naši knjigi je okoli 0,12 na desetih letih,
oziroma 0,39 na enem letu. Koliko let bi rabili, da učinek potrdimo z 90 %
gotovostjo:

| pravi učinek | potrebnih let |
|---|---|
| +0,07 (H5) | okoli 85 |
| +0,10 (H3) | okoli 42 |
| +0,20 | okoli 10 |
| +0,30 | okoli 5 |

Majhnih izboljšav na eni knjigi s časovno vrsto ni mogoče dokazati, ne zdaj ne
z enim letom spremljanja. Interval pove, da ne vemo, ne pa, da ideja ne dela.
Zato drugi testi, ki dobijo moč drugje: iz več sredstev, iz naključnih
primerjav, iz popravka za iskanje.

### Rezultati

| test | kaj vpraša | H5 | H3 | V90 |
|---|---|---|---|---|
| test resničnosti (White) čez 21 različic | ali je najboljša boljša od najboljše izmed 21 naključnih | p > 0,74 | p = 0,72 | p = 0,74 |
| placebo, 300 naključnih zamikov | ali je čas vstopa boljši od naključnega pri isti pogostosti | 87. percentil | **97,7. percentil** | |
| leta z boljšim Sortinom | doslednost | 6 od 10 | 5 od 10 | 7 od 10 |
| **12 kovancev izven knjige** | ali deluje tam, kjer ni bil načrtovan | **12 od 12**, mediana +0,31 | 8 od 12 | 7 od 12, padec manjši 12 od 12 |
| isto, proti enaki izpostavljenosti | ali ni le več v trgu | **11 od 12** | | |
| isto, do 2023-06 / od 2023-06 | ali je odvisno od obdobja | 10 / 9 od 12 | | |

Test resničnosti: najboljša izmed 21 je H3 na vseh šestih (+0,22), p = 0,47.
Po popravku za iskanje na knjigi ne preživi nobena različica.

### Kaj to pomeni

1. **Na knjigi ni dokaza** za nobeno različico, tudi po popravku za iskanje.
2. **H3 ima boljši čas od naključja** (97,7. percentil placeba), a ga ne pretvori
   v stabilen rezultat čez okna.
3. **H5 je edini kandidat z dokazom od drugod.** Na 12 kovancih, ki jih pri
   načrtovanju nisem uporabil, je boljši pri vseh, tudi proti kontroli z enako
   izpostavljenostjo (11 od 12), v obeh polovicah časa. Opozorila: kovanci so
   močno povezani in imajo isti BTC signal, zato 12 ni 12 neodvisnih poskusov.
   Vsi so kovanci, ki še obstajajo (pristranskost preživelih). In na teh
   kovancih je še boljše polno trgovanje po BTC signalu (mediana +0,61) ali
   »lasten ALI BTC« (+0,47). Lasten Lean signal je na šibkejših altih slab,
   BTC signal je boljši. Na naših glavnih altih (ETH, BNB) to ne drži tako
   močno, zato tam H5 kot polovična rešitev.
4. **V90 dosledno zmanjša padec** (12 od 12 kovancev), Sortina pa ne izboljša.

### Rotacija altov (nova ideja, zavrnjena)

| | d Sortino [90 % IZ] | validacija | hold-out | padec | v trgu |
|---|---|---|---|---|---|
| R1 vstop le, ko je alt/BTC nad 75-dnevnim tracklinom | −0,09 [−0,24, +0,07] | +0,00 | −0,14 | −41,6 % | 35,8 % |
| R2 skupni lonec altov | −0,16 [−0,87, +0,54] | −0,79 | +0,79 | −50,1 % | 45,7 % |

Obe slabši. Skupni lonec samo koncentrira tveganje.

### Kaj bi še lahko pomagalo pri odločanju

- **Več sredstev namesto več let.** Vsak nov kovanec je hitrejši vir dokazov kot
  leto čakanja. To je razlog, da spremljanje H5 zdaj preverja 12 kovancev.
- **Ocena s krčenjem proti nič** (empirični Bayes): ker je bilo od okoli 80
  idej v projektu sprejetih skoraj nič, je pričakovani učinek nove ideje blizu
  nič, in izmerjeno razliko je treba zmanjšati. Groba ocena: izmerjenih +0,07 je
  bliže +0,02 do +0,04.
- **Odločanje po asimetriji**: koliko izgubiš, če je ideja napačna, proti koliko
  dobiš, če je prava. H5 je v najslabšem oknu (validacija) −0,16, v najboljšem
  +0,23. Cena napake je majhna, kar je razlog, da je smiselno spremljanje.

## 7. Tretji krog: širše vesolje, povezanost kovancev, razstavitev H5

Skripta: `testing/scripts/hedged_tretji.py`. Vesolje in različica MIX sta bila
zapisana v glavi skripte pred zagonom.

### Ročna kontrola mehanike

Na ETH: ko se H5 vklopi ob zaključku, je pozicija naslednji dan 0,500, posel
0,5 kapitala. Datumi BTC in altov se ujemajo na vseh dneh. Povprečna pozicija
v stanju HEDGED je 0,506 (drsi s ceno med 0,37 in 0,64, ker se ne uravnava).

### Širše vesolje s propadlimi kovanci

Dodanih 31 kovancev, ki so bili veliki v letih 2018–2021, večinoma propadli
(EOS, NEO, IOTA, WAVES, LUNC, FTT ipd.). Skupaj 43 kovancev, od tega 19 s
ceno manj kot petino začetne.

| primerjava | boljši pri | od tega propadli | mediana razlike |
|---|---|---|---|
| H5 proti danes | 30 od 43 | 12 od 19 | +0,16 |
| H5 proti enaki izpostavljenosti | 34 od 43 | 16 od 19 | +0,17 |
| MIX proti enaki izpostavljenosti | 33 od 43 | 16 od 19 | +0,17 |
| MIX proti H5 | 22 od 43 | | +0,00 |

**Popravek mojega prejšnjega sklepa.** Štetje kovancev predpostavlja, da so
neodvisni, a se gibljejo skupaj. Pravilen test prevzorči iste dneve za vse
kovance hkrati:

| | povprečna razlika | 90 % interval | delež ≤ 0 |
|---|---|---|---|
| H5 proti enaki izpostavljenosti | +0,17 | [−0,08, +0,42] | 12 % |
| H5 proti danes | +0,12 | [−0,22, +0,40] | 32 % |
| MIX proti enaki izpostavljenosti | +0,19 | [−0,16, +0,54] | 21 % |

Smer je dosledno pozitivna, a tudi čez 43 kovancev ni dokazana. Prej navedenih
»12 od 12, p ≈ 0« je precenjevalo dokaz.

### MIX: pol po lastnem, pol po BTC signalu

Na knjigi: d Sortino +0,10 [−0,07, +0,27], validacija −0,21, hold-out +0,28,
brez najboljšega leta +0,01, pri 0,50 % +0,11, faze: rast 1 od 4, padec 5
od 5, padec knjige −36,8 %. Praktično enako kot H5.

### H5 na knjigi, dodatno

| | d Sortino | validacija | hold-out | 0,50 % | brez 2021 | faze rast / padec |
|---|---|---|---|---|---|---|
| H5 33 % | +0,05 | −0,08 | +0,14 | +0,05 | −0,02 | 2/4, 4/5 |
| H5 50 % | +0,07 | −0,16 | +0,23 | +0,07 | −0,05 | 2/4, 4/5 |
| H5 67 % | +0,08 | −0,25 | +0,31 | +0,08 | −0,08 | 3/4, 4/5 |

### Razstavitev: zgodnji vstop ali mehkejši izstop

H5 ni samo zgodnejši vstop. Ko alt izstopi, BTC pa je še v trendu, ostane na
50 % namesto na 5 %. Razdelil sem epizode po tem, ali se začnejo na dan
izstopa alta (mehkejši izstop) ali kasneje (zgodnji vstop):

| del | d Sortino [90 % IZ] | validacija | hold-out | padec | izven knjige boljši od enake izp. |
|---|---|---|---|---|---|
| samo zgodnji vstop | +0,06 [−0,11, +0,22] | −0,01 | +0,11 | −36,0 % | 29 od 43, mediana +0,10 |
| samo mehkejši izstop | +0,01 [−0,06, +0,09] | −0,09 | +0,11 | −40,8 % | 26 od 43, mediana +0,03 |

Skoraj ves učinek je v zgodnjem vstopu, kar je bila tvoja prvotna ideja: vstopi
na pol, ko je BTC trend že potrjen, alt pa še zamuja. Ta del je edini, ki na
validaciji ni negativen. Vendar je bil izbran po pogledu na rezultate, zato je
le opažanje, ne nov kandidat.

## 8. Polna plošča meril: tu je izboljšava vidna

Skripta: `testing/scripts/hedged_metrike.py`. Prej sem sodil predvsem po
Sortinu in po strogem merilu, ki ga majhna izboljšava po analizi moči ne more
izpolniti. Ko pogledam vsa merila skupaj, sta dve kombinaciji boljši skoraj
povsod.

Novi kandidati so kombinacije: stopnja pozicije iz H5, H5v (samo zgodnji vstop)
ali MIX, pomnožena s ciljanjem volatilnosti 90 %.

**Celo okno, knjiga od 2016-12:**

| | letno | končno | Sharpe | Sortino | Calmar | padec | Ulcer | najdlje pod vrhom | najslabše leto |
|---|---|---|---|---|---|---|---|---|---|
| danes | 42,3 % | 34x | 1,25 | 1,96 | 1,04 | −40,5 % | 20,6 | 755 dni | −21,3 % |
| H5 | 48,0 % | 50x | 1,30 | 2,03 | 1,30 | −37,0 % | 20,5 | 756 | −16,5 % |
| MIX | 47,3 % | 48x | 1,32 | 2,06 | 1,29 | −36,8 % | 18,4 | 753 | −16,5 % |
| V90 | 42,6 % | 34x | 1,28 | 2,05 | 1,24 | −34,4 % | 18,4 | 754 | −17,1 % |
| H5+V90 | 46,7 % | 46x | 1,34 | 2,12 | 1,33 | −35,2 % | 18,6 | 755 | −13,7 % |
| H5v+V90 | 45,4 % | 42x | 1,33 | 2,12 | 1,32 | −34,4 % | 18,3 | 755 | −13,2 % |
| **MIX+V90** | **46,1 %** | **44x** | **1,34** | **2,13** | **1,45** | **−31,7 %** | **16,9** | **551** | **−13,7 %** |

MIX+V90 je boljši od današnje strategije pri vseh devetih merilih hkrati. Za
primerjavo: današnja strategija, povečana na enak letni donos (×1,09), ima
padec −43,5 %. MIX+V90 da torej isti donos z 12 točkami manjšim padcem.

**Od 2020:** MIX+V90 letno 37,9 % proti 35,1 %, padec −31,2 % proti −34,6 %,
Calmar 1,22 proti 1,01, najslabše leto −6,8 % proti −9,0 %, najdlje pod vrhom
521 proti 755 dni.

**Verjetnost, da je boljši** (bootstrap, isti dnevi):

| | letni donos | padec | Sortino | Calmar |
|---|---|---|---|---|
| H5+V90 | 97 % | 72 % | 93 % | 92 % |
| H5v+V90 | 94 % | 79 % | 96 % | 93 % |
| MIX+V90 | 95 % | 82 % | 96 % | 94 % |

**Popravek za iskanje** čez devet kandidatov te plošče: za Calmar je MIX+V90
p = 0,06, za Sortino p = 0,28.

**Kje je slabši:**

| okno | danes letno / padec | MIX+V90 letno / padec |
|---|---|---|
| validacija 2023-06 do 2025-03 | 44,4 % / −14,0 % | 43,1 % / −16,1 % |
| hold-out od 2025-04 | 2,2 % / −19,4 % | 4,6 % / −19,7 % |
| svež od 2026-09 | −19,3 % / −15,4 % | −21,0 % / −16,0 % |

Po letih je boljši v 7 od 10. Slabši je 2017, 2019 in 2026, za 1 do 2 točki
letnega donosa razen 2017.

**Zakaj temu zdaj verjamem bolj:** obe sestavini imata ločeno utemeljitev v
literaturi (mešanje hitrega in počasnega signala, Goulding in sodelavci;
ciljanje volatilnosti, AQR in Man Group). Vsaka posebej je bila na kovancih
izven knjige v pravi smeri (MIX 33 od 43 proti enaki izpostavljenosti, V90
manjši padec 12 od 12). Kombinacija ne poveča prometa (40,7 proti 42,1).

**Kaj ostaja:** kombinacijo sem izbral med devetimi po pogledu na rezultate.
Popravek za to iskanje je upoštevan, ne pa za vseh okoli 80 idej v projektu.

## 8b. Preverba po uvedbi: kje se izboljšava skriva (2026-12-14)

**Ves manjši padec je iz ene epizode.** Najhujši padec knjige je pri vseh
različicah isti: od 16. 12. 2017 do 15. 4. 2019 (kripto zima). Danes −40,5 %,
MIX+V90 −31,7 %. Razlika v tabeli je torej en dogodek.

**Po juniju 2023** (validacija, hold-out in svež del skupaj, 3,5 leta):

| | letno | padec | Sortino | Calmar |
|---|---|---|---|---|
| danes | 22,6 % | −19,4 % | 1,50 | 1,17 |
| V90 | 22,8 % | **−18,1 %** | 1,51 | **1,26** |
| MIX | 23,6 % | −21,2 % | 1,48 | 1,11 |
| MIX+V90 | 23,4 % | −19,7 % | 1,49 | 1,19 |

V zadnjih treh letih in pol je MIX+V90 praktično enak današnji strategiji.

**Izbira se ne prenese.** Če kandidate razvrstim po obdobju do junija 2023 in
nato po obdobju po njem, je korelacija razvrstitev okoli nič (Spearman −0,10
za Sortino, −0,15 za Calmar). Zmagovalec prvega dela je v drugem 5. od 9 po
Sortinu in 2. od 9 po Calmarju. Izbira po celem obdobju je torej v veliki meri
izbira po letih 2017–2021.

**Najpreprostejša različica, V90 sama**, je v zadnjih letih edina rahlo boljša
pri padcu in Calmarju, brez izgube donosa. Ima tudi najjasnejšo podporo
drugod: manjši padec na 12 od 12 kovancev izven knjige.

## 9. Priporočilo (posodobljeno po polni plošči meril)

1. **Čisti HEDGED (H1–H4) ne uvajaj.** Zgodnji znak iz lastnih pogojev ne loči
   pravih začetkov od lažnih.
2. **Kandidat za izboljšavo je MIX+V90**: alt pol po lastnem, pol po BTC
   signalu, vse pozicije omejene s ciljanjem volatilnosti 90 %. Na celem oknu
   je boljši pri vseh merilih, od 2020 pri vseh, verjetnost da je boljši
   94–96 % pri treh od štirih meril. Ni dokazan po strogem merilu tega projekta.
3. **Možna pot, manj konzervativna od čakanja leto dni**: uvedi zdaj, z vnaprej
   zapisanim pravilom za umik. Cena napake je majhna: v najslabšem oknu je
   bil letni donos nižji za 1 do 2 točki in padec globlji za 2 točki.
   Pogoj je, da produkcija podpira delne pozicije in uravnavanje.
4. **Konzervativna pot**: MIX+V90 dodati v spremljanje kot H5 in V90.

Preizkusov v tem krogu skupaj okoli 30 različic.

## Viri

- Goulding, Harvey, Mazzoleni, *Momentum Turning Points*, Journal of Financial
  Economics 149 (2023). [povzetek](https://alphaarchitect.com/trendfollowing-momentum-turning-points/),
  [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:149:y:2023:i:3:p:378-406)
- Garg, Goulding, Harvey, Mazzoleni, *Breaking Bad Trends*.
  [PDF](https://people.duke.edu/~charvey/Research/Published_Papers/P167_Breaking_bad_trends.pdf)
- Zarattini, Pagani, Barbon, *Catching Crypto Trends*, SFI 25-80.
  [RePEc](https://ideas.repec.org/p/chf/rpseri/rp2580.html)
- Volatility management in cryptocurrency momentum.
  [Springer](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Vmesni filtri pri trendnih sistemih.
  [CXO Advisory](https://www.cxoadvisory.com/technical-trading/reducing-downside-risk-of-trend-following-strategies/)

## Skripte in podatki

| kaj | kje |
|---|---|
| motor s tremi stopnjami, kandidati | `testing/scripts/hedged_motor.py` |
| diagnoza | `testing/scripts/hedged_diagnoza.py` → `testing/data/hedged_diagnoza.json` |
| test na knjigi | `testing/scripts/hedged_vstop.py` → `testing/data/hedged_vstop.json` |
| ciljanje volatilnosti | `testing/scripts/hedged_volt.py` → `testing/data/hedged_volt.json` |
| H5, H6, financiranje | `testing/scripts/hedged_ideje.py` → `testing/data/hedged_ideje.json` |
| drugi testi, kovanci izven knjige, rotacija | `testing/scripts/hedged_robustnost.py` → `testing/data/hedged_robustnost.json` |
| širše vesolje, skupni bootstrap, MIX | `testing/scripts/hedged_tretji.py` → `testing/data/hedged_tretji.json` |
| polna plošča meril, kombinacije | `testing/scripts/hedged_metrike.py` → `testing/data/hedged_metrike.json` |

Kontrola H0 reproducira produkcijske pozicije in posle (`preveri_kontrolo`).
V `hedged_vstop.json` je polje »brez_najboljsega« izračunano z letom 2016, ki
ima le nekaj tednov. Pravilne vrednosti, samo cela leta, so v tabeli zgoraj.
