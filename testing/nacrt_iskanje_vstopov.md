# Načrt: široko iskanje pravočasnejših vstopov (za superračunalnik)

Zapisano 2026-12-15, PRED zagonom. Merila v delu 5 se po pogledu na rezultate
ne spreminjajo.

## 1. Cilj

Ne optimiziramo Sortina. Iščemo pravila, ki **vstopijo bližje dnu**, ne da bi
zato bistveno pogosteje vstopila napačno, in to na trgu po letu 2021.

## 2. Okna

| okno | od | do | namen |
|---|---|---|---|
| izbira | 2021-12-01 | 2025-11-30 | iskanje in razvrščanje |
| preverba | 2025-12-01 | 2026-11-21 | zadnjih 12 mesecev, ne gledam pri izbiri |
| poročano | zadnja 3 leta (od 2023-12-01) in 5 let | | za primerjavo |

Signal se računa na celi zgodovini (ogrevanje), ocenjuje se le na oknu.

## 3. Merila za vsako pravilo

**Pravočasnost (glavno):**
- dni od dna do vstopa (mediana), na vsakem vzponu, ki je zrasel vsaj 30 %
- delež vzpona, ki ga ujamemo (od dna do vrha)
- delež vzponov, ki jih sploh ujamemo

**Cena napak:**
- delež lažnih vstopov (vstop, ki se konča z izgubo v 30 dneh)
- povprečna izguba lažnega vstopa

**Rezultat:** CAGR, max drawdown, Calmar na knjigi (BTC 50 %, alti po 10 %).

**Omejitev:** največ 17 poslov na kovanec na leto, provizija 0,30 %.

## 4. Prostor iskanja

Vsako pravilo = osnovni vstop + (neobvezno) zgodnji delni vstop + izhod delnega dela.

**A. Osnovni vstop (strategija sama):**
- Donchian obdobje 10–40, prag zgornji del 0,50–0,90
- naklon tracklina: 3–20 dni, trackline 40–100 dni
- potrditev 1–3 dni, premor 0–15 dni

**B. Zgodnji delni vstop (25 / 50 %), družine znakov:**
1. BTC že v trendu (zdajšnji H5)
2. alt/BTC razmerje prebije N-dnevni vrh (alt začne prehitevati BTC)
3. kratek Donchian (5–15 dni) nad pragom
4. dvig nad drsečo sredino (EMA 10–50) z naraščajočim naklonom
5. višji dno: zadnji lokalni dno nad prejšnjim + zaključek nad 10-dnevnim vrhom
6. volumen nad 1,5–3× 20-dnevnega povprečja ob rasti
7. umiritev volatilnosti po padcu (vol60 pade pod mediano) + 20-dnevni donos > 0
8. kombinacije po dve (IN), da se zmanjša število lažnih znakov

**C. Izhod delnega dela:** znak ugasne / zaustavitev pri −5 do −15 % / časovna
omejitev 20–60 dni / prehod v polni vstop.

Ocena velikosti: okoli 20.000–50.000 kombinacij × 48 sredstev (6 v knjigi + 42
izven) → 1–3 milijone zagonov strategije, okoli 50–150 CPU-ur.

## 5. Zaščita pred naključnimi zmagovalci

1. **Plato:** obdržimo le pravila, katerih sosedje v mreži imajo vsaj 80 % učinka.
2. **Kovanci izven knjige:** pravilo mora izboljšati pravočasnost pri vsaj 70 %
   od 42 kovancev, z verjetnostjo pozitivnega učinka ≥ 70 % (skupni bootstrap).
3. **PBO (CSCV)** čez celo mrežo; poročam delež prenaučenosti.
4. **Popravek za iskanje** (White/Hansen) čez celo mrežo.
5. **Preverba na zadnjih 12 mesecih:** izbrano pravilo ne sme biti slabše od
   današnje strategije pri pravočasnosti in pri max drawdownu za več kot 3 točke.
6. **Umetne zgodovine** (300 poti) le za končnih 5 kandidatov.

## 6. Izdelki

- `testing/scripts/iskanje_vstopov.py`: ena kombinacija = en zapis; argumenti
  `--kos i --kosov n` za razdelitev med vozlišča, `--procesov` za jedra.
- `testing/scripts/iskanje_zdruzi.py`: združi kose, plato, PBO, izbira.
- `testing/data/iskanje/` cene (zamrznjene, da so vsi zagoni na istih podatkih)
  in rezultati po kosih.
- Paket za superračunalnik: koda, zamrznjene cene, `requirements.txt`, primer
  skripte za razporejevalnik (npr. SLURM array).
- `testing/porocilo_iskanje_vstopov.md`.
