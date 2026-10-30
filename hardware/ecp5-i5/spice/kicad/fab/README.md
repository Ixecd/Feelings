# T1 打样资料（2026-10-29）

> 板子：`../t1_frontend.kicad_pcb`（DRC 0 violation / 0 unconnected）
> 生成器：`../gen_schematic.py`（原理图）→ `../build_pcb.py`（摆件）→ freerouting → `../add_zone.py`（铺铜）

## 文件

| 文件 | 用途 |
|---|---|
| `t1-gerber.zip` | Gerber + 钻孔（4 层，直接传嘉立创）|
| `t1-bom.csv` | BOM（53 组，23 组已填 LCSC）：Comment / Designator / Footprint / LCSC / Qty |
| `t1-cpl.csv` | 贴片坐标：原点左下、Y 向上（嘉立创 SMT 格式）|
| `t1_frontend-pos.csv` | KiCad 原生坐标（备用，Y 向下）|
| `*.drl` | PTH / NPTH 分开（嘉立创要求不合并）|

## 下单参数（嘉立创 4 层）

```
尺寸      110 × 85 mm
层数      4（F.Cu / In1=GND 平面 / In2 空 / B.Cu）
板厚      1.6 mm
铜厚      1 oz
阻焊/丝印  绿油白字
表面处理   HASL（有铅/无铅皆可，无 BGA）
最小线宽/间距  0.2 / 0.2 mm（板内实际 0.2）
过孔      0.6/0.3 mm
阻抗      不做
拼板      不拼，单板
数量      5 片（¥100 级）
```

## 装配（全贴片 SMT）

```
全部 100 个器件都是 SMD（F1/F2 = 1812，RV1 = 3224W）（0603/0805/1206、SOT-23/23-5/23-6、SOIC-8/14、
SMA/SOD-123、1812、WSON-6、SMD 排针、SMD 微调电位器）——没有直插件。
```

**下单前必须补的两件事**

1. **LCSC 料号**：`t1-bom.csv` 的 `LCSC Part #` 列现在是空的。要么在嘉立创 BOM 工具里按
   Comment+封装 逐个选型，要么先让我按型号查一遍（BSS84 / 2N7002 / MMBT3904 /
   SN74HC04D/08D/00D / OPA171 / LM393 / TL431 / AMS1117-3.3 / LMR16006YQ5 / TPS61170 /
   SS36 / SS26 / SMAJ5.0A …）。
2. **BOM 的 Footprint 列是 KiCad 封装名**（如 `R_0805_2012Metric`），嘉立创按封装选型时
   对照着选即可，不用改名。

**关键器件备注**

```
U13    74AHCT125（C842299）电平转换：OE 全接地、空余输入接地、脚14/7 就近 100nF
R7     2.2k **1206**（不是 0603：开路饱和时约 144mW）
R13/R14/R17/R18/R9 都要 1%（值里已带 "1%"）
C2      4.7µF/100V X7R 1812（非极性隔直；30V 偏压下 C_eff 约 −40%，见 pcb-plan §5）
R31–R34 1M / 51k 必须 0.1% 匹配（否则差分 CMRR 掉到 ~40dB）
U9      TPS61170 WSON-6，散热焊盘(脚7)已接 GND，回流焊需散热过孔
RV1     Bourns 3214G（1k SMD 微调）
J1–J4   SMD 2.54 排针（1×8 / 1×2 ×3）
```

## 已知未做

```
[ ] LCSC 料号填充（见 lcsc.md）
[ ] 3D 干涉检查（外壳还没定，bench 板不涉及）
[ ] 丝印尺寸/位置只做了"压焊盘"避让，没有人工排版美化
[ ] 30V 区域丝印警示文字（现在只有位号）
[ ] isolated_copper 警告 1 条（In1 平面角落一小块浮铜，不影响功能；JLC 不会报错）
```
