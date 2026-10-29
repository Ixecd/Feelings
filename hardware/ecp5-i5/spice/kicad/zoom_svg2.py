import pcbnew
MM = 1e6
b = pcbnew.LoadBoard("t1_frontend.kicad_pcb")
CONN = [
    ((48.19,7.34),(52.76,12.59),"1  BOOST_COMP  U9.2 -> R29.1"),
    ((48.19,6.69),(47.31,12.59),"2  BOOST_FB    U9.1 -> R28.1"),
    ((49.96,7.99),(44.78,7.63),"3a BOOST_SW    U9.4 -> L1.2"),
    ((49.96,7.99),(58.02,7.80),"3b BOOST_SW    U9.4 -> D5.2"),
    ((49.96,7.34),(41.98,7.63),"4  VBAT        U9.5 -> L1.1"),
    ((33.57,52.99),(37.19,52.99),"5  VREF60      R17.2 -> R18.1"),
]
def render(x0,y0,x1,y1,ids,path,scale=34):
    W=(x1-x0)*scale; H=(y1-y0)*scale
    X=lambda v:(v-x0)*scale; Y=lambda v:(v-y0)*scale
    o=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}"><rect width="100%" height="100%" fill="#101a14"/>']
    for t in b.GetTracks():
        if t.Type()!=pcbnew.PCB_TRACE_T: continue
        a=(t.GetStart().x/MM,t.GetStart().y/MM); c=(t.GetEnd().x/MM,t.GetEnd().y/MM)
        if max(a[0],c[0])<x0 or min(a[0],c[0])>x1 or max(a[1],c[1])<y0 or min(a[1],c[1])>y1: continue
        o.append(f'<line x1="{X(a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(c[0]):.1f}" y2="{Y(c[1]):.1f}" stroke="#4b5b50" stroke-width="{max(2,t.GetWidth()/MM*scale):.1f}"/>')
    for fp in b.GetFootprints():
        if fp.GetReference() not in ids: continue
        bb=fp.GetBoundingBox(False,False); r=(bb.GetX()/MM,bb.GetY()/MM,bb.GetRight()/MM,bb.GetBottom()/MM)
        o.append(f'<rect x="{X(r[0]):.1f}" y="{Y(r[1]):.1f}" width="{(r[2]-r[0])*scale:.1f}" height="{(r[3]-r[1])*scale:.1f}" fill="none" stroke="#6fa8ff" stroke-width="1.5" stroke-dasharray="4 3"/>')
        o.append(f'<text x="{X((r[0]+r[2])/2):.1f}" y="{Y(r[1])-4:.1f}" font-family="Helvetica" font-size="{max(10,0.9*scale):.0f}" fill="#8fc7ff" text-anchor="middle">{fp.GetReference()}</text>')
        for pad in fp.Pads():
            pb=pad.GetBoundingBox(); pr=(pb.GetX()/MM,pb.GetY()/MM,pb.GetRight()/MM,pb.GetBottom()/MM)
            o.append(f'<rect x="{X(pr[0]):.1f}" y="{Y(pr[1]):.1f}" width="{(pr[2]-pr[0])*scale:.1f}" height="{(pr[3]-pr[1])*scale:.1f}" fill="#c8b078"/>')
            o.append(f'<text x="{X((pr[0]+pr[2])/2):.1f}" y="{Y((pr[1]+pr[3])/2)+4:.1f}" font-family="Helvetica" font-size="{max(9,0.55*scale):.0f}" fill="#1a1a1a" text-anchor="middle">{pad.GetNumber()}</text>')
    for a,c,lab in CONN:
        if not (x0<=a[0]<=x1 and y0<=a[1]<=y1): continue
        o.append(f'<line x1="{X(a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(c[0]):.1f}" y2="{Y(c[1]):.1f}" stroke="#ff4040" stroke-width="3" stroke-dasharray="8 5"/>')
    o.append('</svg>')
    open(path,"w").write("\n".join(o)); print("wrote",path)

render(40,4,60,14,{"U9","R28","R29","L1","D5","C10","C9","R27","C11"},"/tmp/z_u9.svg")
render(31,49,40,56,{"R17","R18","R19","U7","R16"},"/tmp/z_vref.svg",scale=55)
