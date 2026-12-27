# Načrt: dva znaka in velikost pozicije (zapisano pred izračunom, 2026-12-22)

Znaka, samo na altih in samo ko alt sam še ni v trendu:
- A = »BTC že v trendu«, največ 40 dni, brez izhoda pri izgubi;
- B = »3 od 4 pogojev«, dokler znak traja.
Provizija 0,3 % na stran, znak ob zaključku t velja od t+1, floor 5 %, V90 izklopljen.

Mreža deležev 50, 60, 70, 80, 90, 100 %:
- A sam (6), B sam (6), samo ko veljata oba (6);
- en znak s, oba t, t >= s (21);
- A s, oba t, B sam nič (21; t = s je isto kot A sam).
Najboljše celice ne izbiramo; gledamo obliko.

Merila:
1. Dnevi z obema znakoma: razlika donosa »oba« minus »samo A« pozitivna, 95-% interval
   (bločni bootstrap po dnevih, blok 20) ne vsebuje 0. Le to upraviči višji delež pri obeh.
2. Proti A 50: na 43 kovancih Calmar boljši pri vsaj 60 % (5 let) in vsaj 55 % (pred 2021-12),
   na knjigi 5 let max DD ne globlji za več kot 1 točko.
3. Placebo za vsak znak posebej (500 krožnih zamikov, skupen zamik za vse kovance): donos na
   dan znaka minus donos na druge dni zunaj trenda; p <= 0,05.
Oba znaka smo že videli na istih podatkih: raziskovalni test, ne neodvisna preverba.
