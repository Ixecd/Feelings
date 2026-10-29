import pcbnew, os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "t1_frontend.kicad_pcb")
MM = 1e6
b = pcbnew.LoadBoard(B)
gnd = b.FindNet("/GND")
for layer in (pcbnew.In1_Cu,):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetLocalClearance(int(0.25 * MM))
    z.SetMinThickness(int(0.25 * MM))
    o = z.Outline()
    o.NewOutline()
    for x, y in [(8, 8), (102, 8), (102, 77), (8, 77)]:
        o.Append(pcbnew.VECTOR2I(int(x * MM), int(y * MM)))
    b.Add(z)
f = pcbnew.ZONE_FILLER(b)
f.Fill(b.Zones())
pcbnew.SaveBoard(B, b)
print("zones:", len(b.Zones()))
