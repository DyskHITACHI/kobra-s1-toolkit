# kobra-s1-toolkit

[English](README.md) · **Polski** · [**Pobierz poradnik ↓**](https://github.com/DyskHITACHI/kobra-s1-toolkit/releases/download/v0.3.0/Scan-to-CAD.html)

[**Obejrzyj dioramę**](https://dyskhitachi.github.io/kobra-s1-toolkit/?lang=pl) · [Otwórz poradnik CAD](https://dyskhitachi.github.io/kobra-s1-toolkit/scan.html?lang=pl) · [Dyskusje](https://github.com/DyskHITACHI/kobra-s1-toolkit/discussions)

[![Diorama pokoju w Blenderze](docs/diorama.webp)](https://dyskhitachi.github.io/kobra-s1-toolkit/?lang=pl)

Zmierz część, przygotuj instrukcję do CAD i sprawdź G-code przed drukiem. Opcjonalny mostek dla Kobra S1 pokazuje stan drukarki w przeglądarce lub Home Assistant.

**Stale rozwijam ten projekt.** [Napisz do mnie na GitHubie](https://github.com/DyskHITACHI/kobra-s1-toolkit/issues/new?template=help.md) po polsku lub angielsku. Podaj wersję, kroki i oczekiwany wynik. Usuń z logów klucze, adresy i dane osobowe. [Luki bezpieczeństwa zgłoś prywatnie](https://github.com/DyskHITACHI/kobra-s1-toolkit/security/advisories/new).

## Jak wykorzystać projekt

Poradnik działa bez drukarki. Wczytaj przykładową płytkę, wybierz Fusion i porównaj rozstaw otworów z pomiarem. Przed drukiem sprawdź G-code przez `kobra-preflight`. W pracowni taki proces może ułatwić porównywanie prób pasowania dla różnych materiałów.

| Problem | Co sprawdzić |
| --- | --- |
| Drukarka offline | Ustaw KOBRA_MOONRAKER w tym samym terminalu i sprawdź adres Moonrakera. |
| Błędny rozmiar po imporcie | Przed skalowaniem sprawdź jednostki i dwa niezależne wymiary. |
| Przycisk zaznacza tekst | Użyj systemowego polecenia Kopiuj, gdy przeglądarka blokuje schowek. |

## Szybki start

```bash
pip install -e .
# Bash — zastąp przykład adresem swojej drukarki
export KOBRA_MOONRAKER=http://192.0.2.20:7125
kobra status
ks1-sim chamber --material PLA --door cracked --top-lid riser --exhaust-fan 100 --minutes 180
kobra-preflight model.gcode
kobra-spool list
```

## Testy

```bash
python3 -m unittest discover -s tests -v
```

## Licencja

[MIT License](LICENSE)

## Od skanu do CAD z AI

Otwórz [poradnik HTML](src/kobra_s1_toolkit/scan.html) po pobraniu w przeglądarce albo po instalacji pakietu uruchom lokalny dashboard.

```bash
KOBRA_BRIDGE_HOST=127.0.0.1 kobra-ha-bridge
```

Wejdź na [panel](http://127.0.0.1:8787/) i wybierz **Polski** na górze, a następnie **Od skanu do CAD**. Wybierz zdjęcia, LiDAR lub fotogrametrię. Kliknij **Wstaw przykład** lub wpisz własne dane. Skopiuj prompt i załącz materiały w wybranym czacie AI. Wróć po kolejne prompty do modelowania, kontroli i poprawki. Panel nie wysyła formularza, nie zapisuje go po stronie serwera i nie wymaga klucza API. Skopiuj tekst przed odświeżeniem.

| Cel | Narzędzie | Co sprawdzić |
| --- | --- | --- |
| Edytowalna część | [Fusion Convert Mesh](https://help.autodesk.com/view/fusion360/ENU/?contextId=MESH-CONVERT-TO-SOLID) lub szkice z wymiarami | Bryła STEP, osie otworów i pasowanie |
| Drukowalna siatka | [Blender 3D Print Toolbox](https://extensions.blender.org/add-ons/print3d-toolbox/) | Otwarte krawędzie, grubość i wymiary w slicerze |
| Gotowy model | [3Dfindit](https://apps.autodesk.com/FUSION/en/Detail/HelpDoc?appId=6281857717401730041&appLang=en&os=Win64) lub [Blendkit](https://www.blenderkit.com/get-blenderkit/) | Numer części, cena i prawo do redystrybucji |
| Tekstury | [Poly Haven](https://polyhaven.com/textures) lub [ambientCG](https://ambientcg.com/) | Skala UV i wygląd GLB |

Panel tworzy lokalnie osiem rodzajów promptów. Pokazuje instalację dodatków i prowadzi przez konwersję w wybranym programie. Dla agentów AI dostępny jest [skill scan-to-cad](https://github.com/DyskHITACHI/agent-skills-pack/tree/main/skills/scan-to-cad).
