# Wygrzewanie komory (bakeout)

## Cel
Wygrzewanie usuwa wodę i inne zaadsorbowane gazy ze ścian komory, co pozwala zejść do ultrawysokiej próżni (UHV).

## Parametry wygrzewania
Maksymalna temperatura wygrzewania komory głównej wynosi 150 °C, ograniczona przez okna wziernikowe i uszczelnienia przepustów. Temperaturę podnosi się z prędkością nie większą niż 2 °C na minutę, żeby uniknąć naprężeń termicznych. Standardowy czas wygrzewania w temperaturze docelowej to 24 godziny.

## Kontrola podczas wygrzewania
Podczas wygrzewania pompa turbomolekularna musi pracować, a ciśnienie nie może przekroczyć 1e-5 mbar. Jeśli ciśnienie przekroczy ten próg, sekwencja w LabVIEW automatycznie wstrzymuje grzanie do czasu, aż ciśnienie spadnie. Termopary typu K są rozmieszczone w czterech punktach komory, a do regulacji używana jest najwyższa odczytana temperatura.

## Studzenie
Po zakończeniu wygrzewania komora stygnie naturalnie, z prędkością nie większą niż 3 °C na minutę. Czujnik jonizacyjny należy odgazować (degas) w trakcie studzenia, gdy temperatura spadnie do około 80 °C.
