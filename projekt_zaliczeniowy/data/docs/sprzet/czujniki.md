# Czujniki ciśnienia

## Czujnik Pirani
Czujnik Pirani mierzy ciśnienie na podstawie przewodnictwa cieplnego gazu. Zakres pracy wynosi od ciśnienia atmosferycznego do około 1e-3 mbar. Odczyt zależy od rodzaju gazu i jest skalibrowany dla azotu, więc dla helu lub argonu trzeba stosować współczynnik korekcyjny. Czujnik jest podłączony do kontrolera przez wejście analogowe 0-10 V z charakterystyką logarytmiczną.

## Czujnik jonizacyjny Bayarda-Alperta
Czujnik Bayarda-Alperta (gorąca katoda) mierzy ciśnienie w zakresie od 1e-3 do około 1e-10 mbar. Włączenie go przy ciśnieniu wyższym niż 1e-3 mbar grozi przepaleniem włókna, dlatego aplikacja sterująca blokuje włączenie emisji powyżej tego progu. Czujnik ma dwa włókna; przełączenie na zapasowe wykonuje się w panelu serwisowym.

## Komunikacja z kontrolerem
Kontroler czujników komunikuje się przez RS-232 z prędkością 9600 bodów. Odczyt ciśnienia odbywa się co 500 ms w osobnej pętli LabVIEW, a wartości trafiają do kolejki danych procesu.
