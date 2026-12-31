# kobra-s1-toolkit

**English** · [Polski](README.pl.md) · [**Download Scan to CAD ↓**](https://github.com/DyskHITACHI/kobra-s1-toolkit/releases/download/v0.3.0/Scan-to-CAD.html)

[**See the Blender diorama and try the GLB viewer**](https://dyskhitachi.github.io/kobra-s1-toolkit/) · [Open the CAD guide](https://dyskhitachi.github.io/kobra-s1-toolkit/scan.html) · [Discussions](https://github.com/DyskHITACHI/kobra-s1-toolkit/discussions)

[![Blender diorama of the workspace](docs/diorama.webp)](https://dyskhitachi.github.io/kobra-s1-toolkit/)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E.svg)](LICENSE)
[![CI](https://github.com/DyskHITACHI/kobra-s1-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/DyskHITACHI/kobra-s1-toolkit/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/DyskHITACHI/kobra-s1-toolkit/badge)](https://scorecard.dev/viewer/?uri=github.com/DyskHITACHI/kobra-s1-toolkit)

Measure a part, prepare a CAD prompt and check the sliced file before printing. The optional Kobra S1 bridge shows printer status in a browser or Home Assistant.

**I’m actively developing this project.** [Send me a question, bug report or idea](https://github.com/DyskHITACHI/kobra-s1-toolkit/issues/new?template=help.md) in English or Polish. Include the version, steps and expected result. Remove keys, addresses and personal details. [Report vulnerabilities privately](https://github.com/DyskHITACHI/kobra-s1-toolkit/security/advisories/new).

## What you can do

Try the guide without a printer. Load the spacer plate example, choose Fusion and compare the hole spacing with your measurements. For a real job, inspect the sliced file with `kobra-preflight`. A workshop could use the same process to compare fit tests across materials.

| Problem | What to check |
| --- | --- |
| Printer offline | Export KOBRA_MOONRAKER in the same terminal and check the Moonraker URL. |
| Size changes after import | Check units and two measured spans before scaling. |
| Copy button selects text | Use the system Copy command if clipboard access is blocked. |

## Architecture

```mermaid
flowchart LR
    CLI["kobra / ks1-sim /<br/>kobra-preflight / kobra-spool"] --> MR["Moonraker API (:7125)"]
    CLI -->|"on-demand SSH:<br/>start mjpg-streamer -> grab JPEG<br/>-> restore gkcam + LD_LIBRARY_PATH"| CAM["Rinkhals Camera"]
    CLI -->|"safe-off guard<br/>(idle & nozzle < 50 C)"| HA["Home Assistant REST API<br/>(Smart Plug + Push)"]
    BR["kobra-ha-bridge (:8787)"] --> MR
    BR --> HA
```

## Included CLI Tools

| Command | Purpose |
| :--- | :--- |
| `kobra` | Status, ETA, layer progress, upload/print/pause/resume/cancel, **on-demand `mjpg-streamer` ↔ `gkcam` snapshot** (prevents cloud app camera error `11402`), and **`safe-off`** smart-plug power-off guard (`idle` + nozzle `< 50 °C`). |
| `ks1-sim chamber` | Lumped-capacitance enclosed-chamber thermal model predicting equilibrium temp, time constant, and heat-creep alerts across door/top-lid/fan states. |
| `ks1-sim fea` | Anisotropic (`XY` vs `Z` layer bond) cantilever bending & deflection estimator with optional 3D **Gmsh + CalculiX CCX** solve. |
| `kobra-preflight` | `.gcode` rule linter catching gloss-banding (`infill_combination != 0`), high right-side Aux fan (`M106 P2`) warping risk for PLA, suboptimal `slice_closing_radius` / `enable_arc_fitting`, risky slim tree support gaps, and thin walls. |
| `kobra-spool` | 4-slot ACE Pro filament inventory with drying dates and `+10%` reserve checks. |
| `kobra-ha-bridge` | Zero-dependency REST API (`/api/status`, `/api/camera.jpg`) + responsive mobile dashboard + Home Assistant YAML templates. |
| `kobra-notify` | Home Assistant mobile push + SMTP email alert sender with optional snapshot attachment. |

## Quick Start

```bash
pip install -e .
# Bash — replace this example with your printer URL
export KOBRA_MOONRAKER=http://192.0.2.20:7125
kobra status
ks1-sim chamber --material PLA --door cracked --top-lid riser --exhaust-fan 100 --minutes 180
ks1-sim fea --material PETG --length 80 --width 20 --height 6 --force 25 --walls 4 --infill 30 --orientation xy
kobra-preflight model.gcode
kobra-spool set 0 "PLA Matte Black" PLA black 850
```

## Testing

```bash
python3 -m unittest discover -s tests -v
```

## Security

All IPs, tokens, SSH key paths, Home Assistant entities, and SMTP credentials are strictly environment-driven. Zero personal network details or keys are committed.

## License

[MIT License](LICENSE)

## Scan to CAD with AI

Open the downloaded [standalone HTML file](src/kobra_s1_toolkit/scan.html) in a browser or run `KOBRA_BRIDGE_HOST=127.0.0.1 kobra-ha-bridge` after installation and visit [the guide](http://127.0.0.1:8787/scan.html). English opens by default. Select **Polski** at the top to switch the interface and prompts. Choose photos, LiDAR or photogrammetry. Enter measurements or load the example, then copy a prompt for measurement planning, CAD, inspection or fit correction. Attach images separately in your AI chat. Form data stays in the browser. No API key or printer required.

| Goal | Start with | Verify |
| --- | --- | --- |
| Editable mechanical part | [Fusion Convert Mesh](https://help.autodesk.com/view/fusion360/ENU/?contextId=MESH-CONVERT-TO-SOLID) or dimensioned sketches | STEP solid, bore centers and fit |
| Printable mesh | [Blender 3D Print Toolbox](https://extensions.blender.org/add-ons/print3d-toolbox/) | Closed boundaries, thickness and slicer size |
| Reusable component | [3Dfindit](https://apps.autodesk.com/FUSION/en/Detail/HelpDoc?appId=6281857717401730041&appLang=en&os=Win64) or [Blendkit](https://www.blenderkit.com/get-blenderkit/) | Part number, price and redistribution rights |
| Textured preview | [Poly Haven](https://polyhaven.com/textures) or [ambientCG](https://ambientcg.com/) | UV scale and GLB appearance |

The eight prompts run locally as templates. The guide links to third-party tools and explains installation. Conversion happens in your chosen application. For coding agents, see the [scan-to-cad skill](https://github.com/DyskHITACHI/agent-skills-pack/tree/main/skills/scan-to-cad).
