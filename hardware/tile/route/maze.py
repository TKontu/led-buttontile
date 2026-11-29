exec(open("route/clusters.py").read().split("\nimport math\nM=")[0])
import math,heapq
M=pcbnew.FromMM;V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y));gnd=b.FindNet("GND")
groups=sorted(g.values(),key=len,reverse=True); main=[k for k in groups[0] if k[0]!="i"]; grp=groups[1]
Ls=[pcbnew.F_Cu,pcbnew.B_Cu]
holes=[(T(t.GetPosition().x),T(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
holes+=[(T(p.GetPosition().x),T(p.GetPosition().y)) for fp in b.GetFootprints() for p in fp.Pads() if p.GetDrillSize().x>0]
obst={L:[] for L in Ls}
for t in b.GetTracks():
    for L in Ls:
        if t.GetNetname()!="GND" and t.IsOnLayer(L): obst[L].append(t.GetEffectiveShape(L))
for fp in b.GetFootprints():
    for p in fp.Pads():
        for L in Ls:
            if p.GetNetname()!="GND" and p.IsOnLayer(L): obst[L].append(p.GetEffectiveShape(L))
cut=[d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
cut+=[g2.GetEffectiveShape() for fp in b.GetFootprints() for g2 in fp.GraphicalItems() if g2.GetLayer()==pcbnew.Edge_Cuts]
X0,Y0,X1,Y1,S=138.0,124.0,164.0,150.0,0.1
NX,NY=int((X1-X0)/S),int((Y1-Y0)/S)
def xy(i,j): return X0+i*S,Y0+j*S
def near(shs,shape,cl):
    bb=shape.BBox(); bb.Inflate(M(cl+0.5))
    return any(bb.Intersects(s.BBox()) and s.Collide(shape,M(cl)) for s in shs)
grpisl={L:[P[L].Outline(i) for (LL,i) in grp if LL!="i" and LL==L] for L in Ls}
mainisl={L:[P[L].Outline(i) for (LL,i) in main if LL==L] for L in Ls}
grpitems=[items[k[1]] for k in grp if k[0]=="i"]
def ins(os_,L,x,y,m=0.2):
    pts=[(x,y)]+[(x+m*math.cos(a*math.pi/2),y+m*math.sin(a*math.pi/2)) for a in range(4)]
    return any(all(o.PointInside(V(px,py)) for px,py in pts) for o in os_) and all(P[L].Contains(V(px,py)) for px,py in pts)
free={}
def ok(L,i,j):
    k=(L,i,j)
    if k not in free:
        x,y=xy(i,j); c=pcbnew.SHAPE_CIRCLE(V(x,y),M(0.125))
        free[k]=not near(obst[L],c,0.2) and not near(cut,c,0.3)
    return free[k]
vf={}
def vok(i,j):
    if (i,j) not in vf:
        x,y=xy(i,j); c=pcbnew.SHAPE_CIRCLE(V(x,y),M(0.3))
        vf[(i,j)]=all(math.hypot(x-hx,y-hy)>0.9 for hx,hy in holes) and not any(near(obst[L],c,0.2) for L in Ls) and not near(cut,c,0.35)
    return vf[(i,j)]
def issrc(L,i,j):
    x,y=xy(i,j)
    if ins(grpisl[L],L,x,y): return True
    return any(it.IsOnLayer(L) and it.GetEffectiveShape(L).Collide(V(x,y),0) for it in grpitems)
pq=[];dist={};prev={}
for L in Ls:
    for i in range(NX):
        for j in range(NY):
            x,y=xy(i,j)
            if not grpisl[L] and not grpitems: continue
            if ok(L,i,j) and issrc(L,i,j): dist[(L,i,j)]=0; heapq.heappush(pq,(0,(L,i,j)))
print("sources",len(pq))
goal=None
while pq:
    d,u=heapq.heappop(pq)
    if d>dist.get(u,1e9): continue
    L,i,j=u; x,y=xy(i,j)
    if d>0 and ins(mainisl[L],L,x,y,0.15): goal=u; break
    nb=[((L,i+di,j+dj),math.hypot(di,dj)) for di in(-1,0,1) for dj in(-1,0,1) if di or dj]
    nb.append(((Ls[1-Ls.index(L)],i,j),15))
    for v,c in nb:
        L2,i2,j2=v
        if not(0<=i2<NX and 0<=j2<NY): continue
        if L2!=L and not vok(i,j): continue
        if not ok(L2,i2,j2): continue
        nd=d+c
        if nd<dist.get(v,1e9): dist[v]=nd; prev[v]=u; heapq.heappush(pq,(nd,v))
print("goal",goal, dist.get(goal))
if goal:
    path=[goal]
    while path[-1] in prev: path.append(prev[path[-1]])
    path=path[::-1]
    # build segments: split on layer change, merge collinear
    segs=[];vias=[]
    for a,c in zip(path,path[1:]):
        if a[0]!=c[0]: vias.append(xy(a[1],a[2])); continue
        segs.append((a[0],xy(a[1],a[2]),xy(c[1],c[2])))
    merged=[]
    for s in segs:
        if merged and merged[-1][0]==s[0]:
            L,p0,p1=merged[-1]
            if abs((p1[0]-p0[0])*(s[2][1]-s[1][1])-(p1[1]-p0[1])*(s[2][0]-s[1][0]))<1e-9 and p1==s[1]:
                merged[-1]=(L,p0,s[2]); continue
        merged.append(s)
    for L,p0,p1 in merged:
        t=pcbnew.PCB_TRACK(b);t.SetStart(V(*p0));t.SetEnd(V(*p1));t.SetWidth(M(0.25));t.SetLayer(L);t.SetNet(gnd);b.Add(t)
        print("trk",b.GetLayerName(L),[round(v,2) for v in p0+p1])
    for x,y in vias:
        v=pcbnew.PCB_VIA(b);v.SetPosition(V(x,y));v.SetWidth(M(0.6));v.SetDrill(M(0.3));v.SetNet(gnd);b.Add(v); print("via",round(x,2),round(y,2))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb"); print("saved")
