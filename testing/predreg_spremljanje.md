# Vnaprej zapisano merilo za spremljanje (zapisano 2026-11-26)

To je zapisano **preden** je kdorkoli videl podatke po 2026-11-21 (zadnji dan
zamrznjenih cen). Merila se ne spreminja. Če se izkaže, da je bilo merilo
slabo, se zapiše novo merilo z novim datumom in novo obdobje spremljanja.
Izračun teh podatkov ni dovoljeno uporabiti.

Skripta: `python testing/scripts/spremljanje.py`. Vsakič prenese sveže cene in
nič ne zamrzne. Mesečni zagoni so **samo za informacijo**: pred datumom
odločitve se ne sprejme nič, tudi če je vmes videti zelo dobro. Predčasna
ustavitev, ker trenutno izgleda dobro, je ista napaka kot iskanje po podatkih.

## 1  Alti po BTC signalu (glavna ideja)

Izvor: `testing/scripts/alti_po_btc_signalu.py`. Tam je bila ideja ZAVRNJENA:
celo okno d Sortino +0,05 [−0,30, +0,39], hold-out +0,48 [−0,19, +1,19],
svežih 82 dni −0,10. Ideja je nastala po pogledu na hold-out, zato je edini
pošten test obdobje, ki ga še ni videl nihče.

Knjiga je enaka kot tam: BTC 50 %, ETH, SOL, BNB, LINK in HYPE po 10 %,
fiksni rokavi, dno 5 %, 0,30 % na stran. Viri so isti kot na dashboardu
sestave.

- **A**: vsak kovanec po svojem Lean signalu (danes).
- **B**: alti vstopajo in izstopajo po BTC-jevem Lean signalu.

| okno | od | do |
|---|---|---|
| E (ocenjevalno) | 2026-08-31 | 2027-05-31 |
| N (strogo naprej) | 2026-11-22 | 2027-05-31 |

Okno E vključuje 82 dni, ki so bili enkrat že videni in so bili za B malo
slabši. To je namerno konzervativno, saj gre proti B.

**Sprejeta 2027-05-31**, če velja vse:

1. d Sortino (B − A) v E > 0,
2. d Sortino (B − A) v N > 0,
3. parni stacionarni blok-bootstrap v E (blok 20, 2000 ponovitev, seme 7):
   delež ponovitev z d ≤ 0 je manj kot 20 %,
4. najhujši padec knjige B v E ni globlji od A za več kot 5 odstotnih točk.

**Podaljšana do 2027-11-30** z enakimi pogoji in E do tega datuma, če veljata
1 in 2, ne pa 3. **Zavrnjena** v vseh drugih primerih. Takrat se spremljanje
konča.

## 2  Coinbase premija (sekundarno, samo opazovanje)

Izvor: `testing/scripts/celovita_analiza.py`, del A, in
`testing/scripts/coinbase_premija.py`.

Premija napove 7-dnevni donos z istim predznakom v načrtu in v hold-outu.
Ne prestane pa dveh kontrol: neprekrivajoči se tedni v načrtu niso zanesljivi,
filter na Lean pa v načrtu Sortino zniža. Odkrita je bila na obeh oknih
hkrati, zato čistega okna nima.

- **Pravilo**: BTC rokav Lean. Kadar je 7-dnevno povprečje premije ob
  prejšnjem zaprtju ≤ 0, se pozicija omeji na dno 5 %.
- **Okno**: 2026-11-22 do 2027-11-30, 12 mesecev. Prej se ne odloča, ker filter
  posega le v redke dni.
- **Upoštevati se začne** samo, če v tem oknu velja oboje:
  - d Sortino (filter − Lean) > 0,
  - delež bootstrap ponovitev z d ≤ 0 je manj kot 20 %.

  Tudi takrat se šele začne nov, ločen test na ravni knjige. Neposredne
  uvedbe ni.

## Režim dvigovanja obresti (dodano 2026-12-01)

Iz `obresti_strategija.py`: izven trga, kadar je bila zadnja sprememba obresti
Fed-a dvig in je od nje minilo največ 120 dni. Na zgodovini Lean Sortino 2,26
proti 1,96, a ves dobiček je iz leta 2018, rezultat je zelo občutljiv na okno
(180 dni 1,83, brez meje 1,57) in ciklov je bilo le tri ali štiri. Zato samo
spremljanje. Fed je dvignil 2026-09-16, zato je pogoj zdaj aktiven.

- **Pravilo**: vsi rokavi knjige. Kadar je zadnja sprememba obresti dvig in je
  od dneva seje minilo ≤ 120 dni, je signal ne-bull (pozicija na dnu 5 %).
  Okno 120 dni je določeno vnaprej in se ne spreminja.
- **Okno**: 2026-12-01 do 2027-11-30.
- **Upoštevati se začne** samo, če v tem oknu velja oboje:
  - d Sortino (pravilo − Lean) na knjigi > 0,
  - v oknu je bil vsaj en padec BTC za 20 % ali več, ki ga je pravilo zmanjšalo.

  Tudi takrat se šele začne nov test na celotni zgodovini z dvema neodvisnima
  cikloma. Neposredne uvedbe ni.

## HEDGED H5 in ciljanje volatilnosti 90 % (dodano 2026-12-14)

Iz `testing/porocilo_hedged_vstop.md`. Obe ideji sta na zgodovini izgledali
bolje, a nista prestali vnaprej postavljenih meril. Izbrani sta bili po
pogledu na zgodovino do 2026-11-21, zato je edini pošten test obdobje po tem.
Izračuni teh idej podatkov po 2026-11-21 še niso videli.

Knjiga in stroški kot zgoraj. Motor: `testing/scripts/hedged_motor.py`.

- **H5**: alt (ETH, SOL, BNB, LINK, HYPE) gre na 50 %, ko je njegov signal BEAR,
  BTC-jev signal pa BULL. Odločitev ob zaključku, velja naslednji dan. BTC
  rokav nespremenjen. Iz 50 % v BULL ali na dno 5 % ob spremembi stanja.
- **V90**: vsi rokavi. V BULL pozicija = min(1, 0,90 / 60-dnevna letna
  volatilnost do včeraj). Posel ob spremembi signala ali ko se cilj od držane
  pozicije razlikuje za več kot 10 odstotnih točk. Dno 5 % ostane.

Obe se primerjata z današnjo knjigo (A).

- **Okno**: 2026-11-22 do 2027-11-30.
- **H5 se začne upoštevati**, če v oknu velja vse:
  - d Sortino (H5 − A) na knjigi ≥ −0,10 (ne slabše, ne »boljše«),
  - najhujši padec H5 ni globlji od A za več kot 5 odstotnih točk,
  - na 12 kovancih izven knjige (`hedged_robustnost.py`: XRP, ADA, DOGE, LTC,
    TRX, ETC, XLM, ATOM, DOT, AVAX, NEAR, BCH) je H5 v oknu boljši od kontrole
    z enako izpostavljenostjo pri vsaj 8 od 12.

  Popravek istega dne, pred prvim pogledom na podatke po 2026-11-21: prvotni
  pogoj »delež bootstrap d ≤ 0 manj kot 20 %« bi pri pravem učinku +0,07 v
  enem letu izpolnil le v 25 %. Napaka ocene Sortina v enem letu je okoli 0,39,
  učinek +0,07 bi za potrditev na knjigi rabil okoli 85 let. Zato spremljanje
  preverja, da se ideja ne zlomi, dokaz pa išče čez več kovancev hkrati.
- **V90 se začne upoštevati**, če v oknu velja vse:
  - najhujši padec V90 je manjši kot pri A,
  - letni donos V90 ni nižji od A za več kot 3 odstotne točke,
  - d Sortino (V90 − A) ≥ −0,05.

  Če v oknu ni bilo padca knjige vsaj 15 %, se V90 podaljša za 12 mesecev,
  ker brez padca ni česa meriti.

Tudi ob izpolnjenih pogojih se šele naredi nov test na celotni zgodovini.
Neposredne uvedbe ni.

## UVEDENO: MIX+V90 in pravilo za umik (dodano 2026-12-14)

Odločitev uporabnika 2026-12-14: MIX+V90 se uvede takoj, z vnaprej zapisanim
pravilom za umik. Utemeljitev: `testing/porocilo_hedged_vstop.md`, del 8.
Koda: `LeanConfig.alt_btc_mix = True`, `use_vol_sizing = True`,
`target_vol_pct = 90`, `vol_band_pct = 10`.

- **Novo (N)**: knjiga s privzetim `LeanConfig`, alti dobijo BTC.
- **Staro (S)**: ista knjiga z `alt_btc_mix = False`, `use_vol_sizing = False`.
- **Okno**: od 2026-12-15 (prvi dan, ko velja nova pozicija).

**Umik na staro takoj**, ob kateremkoli mesečnem zagonu, če je najhujši padec
N v oknu globlji od S za več kot 8 odstotnih točk.

**Odločitev 2027-06-15** (6 mesecev). Umik na staro, če velja karkoli:

- letni donos N (zložen donos okna, preračunan na leto) je nižji od S za več
  kot 5 odstotnih točk,
- najhujši padec N je globlji od S za več kot 5 odstotnih točk.

Sicer N ostane, spremljanje se nadaljuje do 2027-12-15 z enakima pogojema.
Umik pomeni nastaviti oba parametra na False. Ponovna uvedba po umiku je možna
samo z novim testom in novim datumom.

### UMAKNJENO 2026-12-27

Uporabnik je MIX+V90 umaknil 2026-12-27, pred datumom odločitve. To ni izid
zgornjega pravila, ampak njegova izbira. Privzeto spet velja vsak kovanec po
svojem signalu (oba parametra False). Pravilo »BTC že v trendu 75 %, do 40 dni«
(`config.BTC_V_TRENDU_75`) je na straneh na voljo kot stikalo, privzeto izklopljeno,
zato zanj še ni merila za umik.

## Kaj se ne šteje

- Spreminjanje parametrov Lean, dna, uteži ali virov med spremljanjem. Če se
  kaj od tega spremeni, se spremljanje začne znova z novim datumom.
- Rezultati iz obdobij pred 2026-08-31.
