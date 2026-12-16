# RDK hardware

One **core** with magnetic snap ports. You click on only the modules a project needs:

| Port | Modules |
|---|---|
| Sides (2) | **Wheel pods** (TT motor + 65 mm wheel) or **leg pods** (2 legs, 2 servos each) |
| Front | **Caster nose** (car) or **sensor nose** (5-way IR, line follower). The balancer needs nothing here, because the IMU is on the board. |
| Top | **Sonar turret** (HC-SR04 on a servo) |

The face (screen eyes, speaker mouth, microphone ears) is part of the core.

```
hardware/
  cad/rdk_parts.scad   every printable part, all sizes at the top: edit here
  cad/export.sh        writes the STL files (needs OpenSCAD)
  stl/                 ready-to-print STL files (stl/preview: pieces for the preview page)
  render.html          the concept model and its stills (render.html?shot=car …)
  parts.html           the real STL files in 3D (parts.html?view=plate or ?view=car)
  stills/              rendered images
```

The model itself lives in `rdk/web/3d/kit.js`, so the dashboard's 3D tab and these pages share one copy.

To look at the model in a browser, run this from the repository's top folder (the one with `README.md`):

```bash
python3 -m http.server 8123
```

Then open <http://localhost:8123/hardware/render.html?shot=car> or <http://localhost:8123/hardware/parts.html?view=plate>.

## What to print

Use PLA or PETG, 0.2 mm layers, 3 walls and 20 % infill. Every STL is already lying the way it should print.

| File | Qty | Notes |
|---|---|---|
| `core_tub` | 1 | Battery bay, board standoffs, side and front ports |
| `core_lid` | 1 | Prints top-down. Glue a clear panel (about 70×62×1 mm) under the window. |
| `pod_cup` + `pod_cap` | 2 + 2 | One per wheel. The TT motor slides into the cup and the cap closes it with 2× M2 screws. |
| `leg_bar` | 2 | The walker. Hip servos push in from the outside. |
| `thigh`, `shin` | 4 + 4 | Mount on single-arm servo horns. A TPU sock on the foot helps grip. |
| `caster_nose` | 1 | Car |
| `sensor_nose` | 1 | Line follower. The IR module hangs under the cross-bar. |
| `caster_socket` | 2 | Holds a 16 mm steel ball. Screws under either nose (2× M3). |
| `sonar_base`, `sonar_head` | 1 + 1 | Needs a little support under the port boss. |

All 12 STL files are checked: each is one closed solid, the assembled parts don't overlap, and the board, ESP32s, battery holder, TT motors and servo fit inside.

## Bought parts

| Part | Notes |
|---|---|
| RDK board 104×72 mm, M3 holes 3.5 mm from the corners | 2× ESP32-DevKitC (state + run), L293D, MPU-6050, 2× INMP441, MAX98357A |
| 2× 18650 + 2-cell holder (≤ 77×41×21 mm) | 7.4 V. The L293D drops about 2 V, so the TT motors see about 5 V. |
| 2× black TT gear motor, 2× 65 mm TT wheel | |
| 2× 0.96" SSD1306 OLED (eyes) | Behind the face windows |
| 2030 speaker (8 Ω 1 W) | Behind the grille, driven by the MAX98357A over I2S |
| HC-SR04 + SG90/MG90S | Sonar turret. An SG90 sweeps 180°. For 360° use a 360° *positional* servo, not a continuous one. |
| 5-way IR tracking module | Set its hole spacing in `IR_HOLES` |
| 8× MG90S (walker) | Plus a 5 V / 3 A buck converter for them |
| 6×3 mm magnets | 4 per side/top port, 2 per front port, on both halves. Core faces N out, modules S out, so any module fits any port. |
| 10-pin 2.54 mm pogo strip (modules) + flat target strip (core) | One pair per port |
| USB-C 2S charger/BMS, mini slide switch, M3 / M2 screws, 16 mm steel ball | |

## The 10 port pins

| 1 | 2 | 3 | 4 | 5 | 6–10 |
|---|---|---|---|---|---|
| GND | VBAT | 5V | 3V3 | ID | IO1–IO5 |

**ID** is a different resistor to GND in each kind of module. The state ESP32 reads it, so it knows what is clicked on where (wheels or legs, caster or sensor nose) before the student's code runs.

## Before printing for real

The model was checked against datasheet sizes. Measure your own parts, change the numbers at the top of `rdk_parts.scad`, and run `cad/export.sh`. Check these first:

- **The TT motor** (`TT`, `TT_SHAFT`). Clones vary by a millimetre or two.
- **The SG90 horn shape** (`HORN`).
- **The IR module's mounting holes and sensor pitch** (`IR_HOLES`, `IR_PITCH`).
- **The board outline and holes** (`PCB`, `PCB_HOLES`) once the PCB is laid out.
- **The magnet and pogo-strip sizes** (`MAG`, `SLOT`).

Print one `pod_cup`, `pod_cap` and `core_tub` first and test the fit before printing the rest.
