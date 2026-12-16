#!/usr/bin/env bash
# Export every printable part (and the preview pieces) to ../stl.
# Needs OpenSCAD:  sudo apt install openscad   (or openscad.org)
set -e
cd "$(dirname "$0")"
mkdir -p ../stl ../stl/preview
for p in core_tub core_lid pod_cup pod_cap leg_bar thigh shin caster_nose sensor_nose caster_socket sonar_base sonar_head; do
  echo "· $p"; openscad -q -D "part=\"$p\"" -o "../stl/$p.stl" rdk_parts.scad
done
for p in asm_tub asm_lid asm_pod_cup asm_pod_cap asm_nose asm_socket asm_sonar_base asm_sonar_head; do
  echo "· preview/$p"; openscad -q -D "part=\"$p\"" -o "../stl/preview/$p.stl" rdk_parts.scad
done
echo "done: $(ls ../stl/*.stl | wc -l) parts in hardware/stl"
