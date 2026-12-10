# Sekwencje testowe TestStand

## Cel testów
Sekwencje TestStand weryfikują działanie modułów aplikacji LabVIEW przed uruchomieniem procesu na prawdziwym sprzęcie. Testy uruchamia się na symulatorach sprzętu, dzięki czemu nie ryzykuje się uszkodzenia pomp ani czujników.

## Sekwencja VacuumInterlockTest
Sekwencja sprawdza, czy moduł Vacuum odmawia startu pompy turbomolekularnej, gdy symulowane ciśnienie wynosi powyżej 5e-1 mbar, oraz czy przy braku przepływu wody chłodzącej zgłaszany jest błąd krytyczny. Krok typu Pass/Fail porównuje stan zwrócony przez moduł z oczekiwanym.

## Sekwencja GaugeReadTest
Sekwencja wysyła do symulatora kontrolera ramki RS-232 i sprawdza, czy przeliczenie napięcia czujnika Pirani na ciśnienie mieści się w tolerancji 5%. Krok typu Numeric Limit Test używa granic wyliczonych z charakterystyki logarytmicznej czujnika.

## Raporty
Wyniki testów są zapisywane jako raport XML i HTML w katalogu raportów projektu. Nieudany krok zatrzymuje sekwencję i oznacza cały test jako Failed.
