# Procedura odpompowania komory głównej

## Warunki wstępne
Przed rozpoczęciem pompowania sprawdź, czy wszystkie kołnierze są dokręcone, zawór zapowietrzający (vent) jest zamknięty, a chłodzenie wodne pompy turbomolekularnej jest włączone. Przepływ wody chłodzącej musi wynosić co najmniej 1,5 l/min, inaczej interlock nie pozwoli uruchomić pompy turbo.

## Etap 1: pompa wstępna
Uruchom pompę wstępną (scroll) przy zamkniętym zaworze między komorą a turbopompą. Otwórz zawór obejściowy (bypass) i pompuj komorę bezpośrednio pompą wstępną. Ciśnienie mierzy czujnik Pirani. Typowy czas zejścia z ciśnienia atmosferycznego do 1 mbar to około 5-8 minut.

## Etap 2: start pompy turbomolekularnej
Pompę turbomolekularną wolno uruchomić dopiero, gdy ciśnienie w komorze spadnie poniżej 5e-1 mbar. Zamknij zawór obejściowy, otwórz zawór zasuwowy (gate valve) i uruchom turbopompę. Rozpędzanie do pełnych obrotów trwa około 4 minuty. Aplikacja LabVIEW blokuje przycisk startu turbo, jeśli odczyt Pirani jest wyższy niż próg.

## Etap 3: osiąganie wysokiej próżni
Po rozpędzeniu turbopompy przełącz odczyt na czujnik jonizacyjny Bayarda-Alperta, gdy ciśnienie spadnie poniżej 1e-3 mbar. Ciśnienie bazowe komory po 12 godzinach pompowania bez wygrzewania wynosi zwykle około 5e-8 mbar. Po wygrzewaniu można osiągnąć poniżej 1e-9 mbar.

## Zapowietrzanie komory
Przed zapowietrzeniem wyłącz czujnik jonizacyjny i pompę turbomolekularną. Odczekaj, aż obroty turbopompy spadną poniżej 50% wartości nominalnej, następnie zapowietrz komorę suchym azotem przez zawór vent.
