#!/bin/sh
# 门级仿真：yosys 综合 → iverilog + ECP5 单元模型 → tb_stim
# 用法: sh sim/gatesim.sh    （需要 yosys / iverilog / ECP5 cells_sim.v）
set -e
cd "$(dirname "$0")/.."
ECP5=${ECP5_SIM_DIR:-/opt/homebrew/share/yosys/ecp5}
TMP=$(mktemp -d)
cp "$ECP5"/*.vh "$ECP5"/cells_sim.v "$TMP"/
# 上游 cells_sim.v 里 common_sim.vh 和自身都 include 了 cells_ff/io，iverilog 会重复声明
sed -i '' '/`include "cells_ff.vh"/d; /`include "cells_io.vh"/d' "$TMP/cells_sim.v" 2>/dev/null || \
  sed -i '/`include "cells_ff.vh"/d; /`include "cells_io.vh"/d' "$TMP/cells_sim.v"
yosys -q -p "read_verilog ecp5_stim_pulse.v; synth_ecp5 -top ecp5_stim_pulse; write_verilog -noattr $TMP/net.v"
iverilog -g2012 -I"$TMP" -o "$TMP/sim" sim/tb_stim.v "$TMP/net.v" "$TMP/cells_sim.v"
vvp "$TMP/sim"
rm -rf "$TMP"
