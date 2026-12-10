# Architektura aplikacji sterującej w LabVIEW

## Wzorzec projektowy
Aplikacja sterująca reaktorem jest zbudowana we wzorcu Queued Message Handler (QMH). Każdy moduł sprzętowy (próżnia, grzanie, zasilacze, czujniki) ma własną pętlę obsługi komunikatów i własną kolejkę. Interfejs użytkownika wysyła komunikaty do modułów, a nie wywołuje bezpośrednio sterowników.

## Moduły
Moduł Vacuum steruje pompami i zaworami oraz pilnuje interlocków próżniowych. Moduł Heater realizuje regulację PID temperatury wygrzewania. Moduł Gauges odczytuje czujniki ciśnienia przez RS-232. Moduł Logger zapisuje dane procesu do plików TDMS co 1 sekundę.

## Obsługa błędów
Błędy z modułów trafiają do centralnej kolejki błędów. Błąd krytyczny (np. zanik chłodzenia turbopompy) powoduje przejście wszystkich modułów do stanu bezpiecznego: zamknięcie zaworu zasuwowego, wyłączenie grzania i emisji czujnika jonizacyjnego.

## Zdalny dostęp
Do komputera sterującego można połączyć się zdalnie przez sieć VPN. Zdalny użytkownik ma tylko podgląd; sterowanie wymaga fizycznej obecności w laboratorium.
