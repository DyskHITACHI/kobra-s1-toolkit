# kobra-s1-toolkit

[English](README.md) · **Polski** · [**Pobierz poradnik ↓**](https://github.com/DyskHITACHI/kobra-s1-toolkit/releases/download/v0.3.0/Scan-to-CAD.html)

Zestaw narzędzi serwerowych dla **Anycubic Kobra S1 Combo (Rinkhals / Moonraker)** — kamera na żądanie (`mjpg-streamer` ↔ `gkcam` bez utraty podglądu w aplikacji Anycubic), bezpieczne odcinanie zasilania gniazdkiem (`safe-off`), symulator temperatury komory i anizotropowego FEA (`ks1-sim`), linter `.gcode` (`kobra-preflight`), rejestr 4 szpul ACE Pro (`kobra-spool`), mostek Home Assistant + dashboard (`kobra-ha-bridge`) i alerty (`kobra-notify`).


## Szybki start

```bash
pip install -e .
cp .env.example .env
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
