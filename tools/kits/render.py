"""Dress and photograph the draped shirts: render.py front|back CLUB[_1] ...   (_1 is the goalkeeper's shirt)

Writes shirt_CODE[_1]-WIDTH.webp (front) or back_CODE[_1]-WIDTH.webp (blank back; the site adds name and number) to
$KIT_OUT (default site/kits). One cut of shirt per run: goalkeepers, V-necks and the rest go in separate runs, and
only one run at a time (each needs about 8 GB). all.sh does the lot. About 6 seconds a shirt.
"""
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_dilation, gaussian_filter as GF, gaussian_filter1d as g1
from scipy.spatial import cKDTree as KD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kits  # noqa: E402

SIZES = {"front": (110, 220, 440), "back": (220, 440)}
view, specs = sys.argv[1], sys.argv[2:]
back = view == "back"
cut = {(s.endswith("_1"), not s.endswith("_1") and kits.NECK.get(s[:3]) == "v") for s in specs}
assert view in SIZES and len(cut) == 1, "front or back, and one cut per run: goalkeepers, V-necks, the rest"
keeper, VN = cut.pop()
OUT = Path(os.environ.get("KIT_OUT", HERE.parents[1] / "site" / "kits"))
d = np.load(Path(os.environ.get("KIT_WORK", "kit-work")) / ("keeper.npz" if keeper else "matchv.npz" if VN else "match.npz"))
V=d['v'];PAT=d['pat'];TR=d['tris'];FR=d['front'];neck=d['neck'];w,hem,slen,cuff,nk,drop,z0=d['cfg'];S=d['S'];org=d['org']
hx=lambda h:np.minimum(np.array([int(h[i:i+2],16) for i in(1,3,5)],float),240)
PX=1500;W=int(1.2*PX);H=int(.74*PX)
xx,zz=np.meshgrid((np.arange(W)+.5)/PX-.60,.72-(np.arange(H)+.5)/PX)
SH=np.array([.205,.660]);ax=np.array([.72,-.69]);ax/=np.linalg.norm(ax);AX=np.abs(xx)
t=np.linspace(0,1,80)[:,None];arm=(1-t)**2*np.array([.196,.70])+2*t*(1-t)*np.array([.158,.56])+t*t*np.array([w+.004,.450])
armx=np.interp(zz,arm[::-1,1],arm[::-1,0]);sleeve=(AX>armx)
hz=z0-.014+.026*(AX/hem)**2;along=(AX-SH[0])*ax[0]+(zz-SH[1])*ax[1]
def near(mask_d,wd): return np.clip(1-np.abs(mask_d)/wd,0,1)
pp=np.array([ax[1],-ax[0]]);perp=(AX-SH[0])*pp[0]+(zz-SH[1])*pp[1]
def noise(sig,seed): n=GF(np.random.default_rng(seed).normal(0,1,(H//4,W//4)),sig);n=(n-n.mean())/n.std();return np.asarray(Image.fromarray(n.astype('float32')).resize((W,H),Image.BICUBIC))
def vor(cell,seed):
    g=np.random.default_rng(seed);ny,nx=int(H/PX/cell)+2,int(W/PX/cell)+2;c=np.stack(np.meshgrid(np.arange(nx),np.arange(ny)),-1).reshape(-1,2).astype(float);c[:,0]+=(c[:,1]%2)*.5;c+=g.uniform(-.28,.28,c.shape) if seed else 0;c[:,1]*=1 if seed else .88
    q=np.c_[((xx+.6)/cell).ravel(),((.72-zz)/cell).ravel()][:];d,i=KD(c).query(q,2);return (d[:,1]-d[:,0]).reshape(H,W),i[:,0].reshape(H,W)
def flecks(seed):
    I=Image.new('L',(W,H));dr=ImageDraw.Draw(I);g=np.random.default_rng(seed)
    for _ in range(330):
        x,y=g.uniform(0,W),g.uniform(0,H);a_=g.uniform(0,np.pi);l=g.uniform(.02,.07)*PX;dr.line((x,y,x+l*np.cos(a_),y+l*np.sin(a_)),fill=230,width=3)
        if g.random()<.55: x,y=g.uniform(0,W),g.uniform(0,H);z_=.011*PX;t_=g.uniform(0,6.28);dr.polygon([(x+z_*np.cos(t_+o),y+z_*np.sin(t_+o)) for o in(0,2.0,3.6)],fill=200)
    return np.asarray(I)/255.
def lay(im,m,c,al=1.): m=np.clip(m,0,1)[...,None]*al;im[:]=im*(1-m)+hx(c)*m
def stripes(u,w,centre): return ((np.floor(u/w+.5)%2)==(0 if centre else 1)).astype(float)
def texture(club,front,gk=False):
    k=(kits.GK if gk else kits.KITS)[club];b=hx(k['base']);im=np.tile(b,(H,W,1));p=k.get('pat');q=p[0] if p else None;sm=sleeve.astype(float)
    if q=='stripe':
        m=stripes(xx,p[2],p[3]) if club!='HUL' else stripes(xx,p[2],1)
        if club=='BRE': m=1-stripes(xx,p[2],1)
        if club=='SUN': m=1-stripes(xx,p[2],1)
        if len(p)>4: m=m*(1-.16*np.clip(noise(3,5)*.5+.5,0,1))
        lay(im,m,p[1])
        if not front: im[(AX<.150)&(zz<.605)&(zz>.27)]=b if club not in('BRE','COV','SUN') else hx(p[1])
    if q=='pin': lay(im,(np.abs((xx+p[2]/2)%p[2]-p[2]/2)<p[3]/2)*1.,p[1],.9)
    if q=='hoop':
        n=np.floor(zz/p[3]);ln=(np.abs(zz%p[3]-p[3]/2)<p[4]/2);lay(im,ln*(n%2==0),p[1]);lay(im,ln*(n%2==1),p[2])
    if q=='sash':
        u=((xx if front else -xx)-.10)*.80-(zz-.56)*.60;red=(u>-.052)&(u<0);blue=(u>=.004)&(u<.056)
        lay(im,red*1.,p[1]);lay(im,blue*1.,p[2])
        for o in(-.040,-.030,-.020,.020,.032,.044): lay(im,(np.abs(u-o)<.0012)*1.,'#f6f6f6')
    if q=='bar':
        u=AX;m=(u<.020)
        for a_,w_ in((.029,.003),(.036,.004),(.045,.006),(.056,.009),(.098,.009),(.111,.006),(.121,.004),(.129,.003),(.150,.020),(.180,.004),(.189,.006),(.200,.010),(.240,.02)): m|=np.abs(u-a_)<w_/2
        lay(im,m*1.,p[1])
        if not front: im[(AX<.150)&(zz<.605)&(zz>.27)]=hx(p[1])
    if q=='fade': lay(im,np.clip((.40-zz)/.24,0,1),p[1])
    if q=='mottle': lay(im,np.clip(noise(9,2)*.45+.25,0,1),p[1],.62)
    if q=='low':
        d_,_i=vor(.045,4);m=np.clip((.30-zz)/.02,0,1)*(1-sm);lay(im,m*.45,p[1]);lay(im,m*(d_<.10),p[1])
    if q=='zig': u=zz+.010*np.abs(((xx/.024)%2)-1)*1.2;lay(im,(((u/.013)%2)<1)*1.,p[1],np.clip(.42+.22*noise(14,8),.08,.8)[...,None])
    if q=='shard':
        d_,i_=vor(.052,11);r_=np.random.default_rng(3).random(i_.max()+1)[i_];lay(im,(r_<.45)*1.,p[1]);lay(im,(r_>.82)*1.,p[2])
    if q=='web': d_,_i=vor(.085,9);lay(im,np.clip(noise(16,4)*.3+.5,0,1)*(1-sm),p[1],.8);lay(im,(d_<.055)*(1-sm),p[2])
    if q=='hex': d_,_i=vor(.050,0);lay(im,(d_<np.interp(zz,[.10,.30,.62],[1.2,.42,.10]))*1.,p[1])
    if q=='fleck': lay(im,flecks(6 if front else 7),p[1],.85)
    if 'sl' in k: im[sleeve]=hx(k['sl'])
    s2=k.get('spat')
    if s2:
        if s2[0]=='half': lay(im,sm*(perp<.052),s2[1])
        if s2[0]=='stripe': lay(im,sm*stripes(perp-.02,s2[2],1),s2[1])
        if s2[0]=='bar':
            m=np.zeros((H,W),bool)
            for a_,w_ in((.03,.004),(.042,.007),(.058,.012),(.076,.007),(.09,.004),(.115,.018),(.14,.004)): m|=np.abs(perp-a_)<w_/2
            lay(im,sm*m,s2[1])
        if s2[0]=='sash':
            im[sleeve]=hx('#f6f6f6');lay(im,sm*((perp%.010)<.0078)*(perp<.075),s2[1])
    if 'side' in k: im[(AX>np.interp(zz,[.06,.27,.42,.45],[hem-.034,w-.044,w-.016,w]))&~sleeve]=hx(k['side'])
    if 'side2' in k: im[(AX>np.interp(zz,[.06,.16,.30,.36],[hem-.012,w-.050,w-.036,w]))&~sleeve]=hx(k['side2'])
    if 'sh' in k:    # one plain band down the top of the shoulder
        lay(im,np.where(sleeve,perp<.017,(zz>.40)&(zz>np.interp(AX,[.085,.17,.205],[.70,.678,.660])-.017))*1.,k['sh'])
    if 'pipe' in k: lay(im,(np.abs(AX-armx+.006)<.0014)*(zz>.52)+(np.abs(AX-np.interp(zz,[.06,.27,.45],[hem-.05,w-.040,w-.004]))<.0014)*(zz<.45)*1.,k['pipe'])
    if 'arm' in k: lay(im,(np.abs(AX-armx)<.011)*(zz>.45)*1.,k['arm'])
    e0=0
    for cm,c_ in k['cuff']: im[sleeve&(along>slen-e0-cm/100)&(along<=slen-e0+(1 if e0==0 else 0))]=hx(c_);e0+=cm/100
    cb=min(.022,max(.012,e0)) if e0<.04 else .02
    if q not in('stripe','hoop','bar','shard','hex','zig'): ton=((xx*.8+zz)/.030)%1<.5;im[ton]=im[ton]*.991
    seam=near(AX-armx,.0011)*(zz>.45)+.55*near(np.abs(AX-armx-.005),.0008)*(zz>.45)
    seam+=near(along-(slen-cb),.001)*sleeve*.6+.7*near(zz-hz-.020,.0009)*~sleeve+.7*near(zz-hz-.024,.0009)*~sleeve
    im*=(1-.28*np.clip(seam,0,1))[...,None]
    I=Image.fromarray(np.clip(im,0,255).astype('uint8'))
    if front: sponsor(I,club,gk,b)
    return I
def sponsor(I,club,gk,base):
    """Our own sponsor (sponsor.png) across the chest and logo (logo.png) where the maker's mark goes."""
    col,edge,panel=(kits.SPONSG if gk else kits.SPONS)[club];rgb=lambda h:tuple(int(v) for v in hx(h));dr=ImageDraw.Draw(I);ty=lambda z:(.72-z)*PX;zt=.458
    if club=='BHA' and not gk: dr.rectangle((W/2-.128*PX,ty(zt+.026),W/2+.128*PX,ty(zt-.098)),fill=tuple(int(v) for v in base))   # the pinstripes stop round it
    if panel: dr.rounded_rectangle((W/2-.126*PX,ty(zt+.024),W/2+.126*PX,ty(zt-.112)),fill=rgb(panel),radius=int(.006*PX))
    m=Image.new('L',(W,H));m.paste(Image.open(HERE/'sponsor.png'),(723,382))
    if edge: g=np.hypot(*np.mgrid[-6:7,-6:7])<=6.3;I.paste(rgb(edge),mask=Image.fromarray((binary_dilation(np.asarray(m)>127,g)*255).astype('uint8')).filter(ImageFilter.GaussianBlur(.6)))
    I.paste(rgb(col),mask=m)
    logo=Image.open(HERE/'logo.png');lw=.082;logo=logo.resize((int(lw*PX),int(lw*logo.height/logo.width*PX)),Image.LANCZOS);pad=int(.012*PX)
    m=Image.new('L',(logo.width+2*pad,logo.height+2*pad));m.paste(logo,(pad,pad));at=(int(W/2-.092*PX-logo.width/2)-pad,int(ty(.519)-logo.height/2)-pad)
    if panel: col,edge=panel,kits.W_   # on a panel shirt the logo sits straight on the stripes: dark on a light edge
    if edge: q=int((.008 if panel else .0045)*PX);I.paste(rgb(edge),at,m.filter(ImageFilter.MaxFilter(2*q+1)).filter(ImageFilter.GaussianBlur(1)))
    I.paste(rgb(col),at,m)
def bimg(I,name):
    a=np.asarray(I.convert('RGBA'),np.float32)[::-1]/255;b=bpy.data.images.new(name,I.width,I.height);b.pixels.foreach_set(a.ravel());b.pack();return b
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
def mat(name,img=None,col=None,rib=0,rough=.72,sheen=.06,knit=True,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;p=nt.nodes['Principled BSDF'];p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    p.inputs['Sheen Weight'].default_value=sheen;p.inputs['Sheen Roughness'].default_value=.4;p.inputs['Specular IOR Level'].default_value=.16
    if img is not None:
        n=nt.nodes.new('ShaderNodeTexImage');n.name='IMG';n.image=img;n.interpolation='Cubic';nt.links.new(n.outputs[0],p.inputs['Base Color'])
    if col is not None: p.inputs['Base Color'].default_value=col
    if knit or rib:
        uv=nt.nodes.new('ShaderNodeUVMap');wv=nt.nodes.new('ShaderNodeTexWave');wv.wave_type='BANDS';bp=nt.nodes.new('ShaderNodeBump')
        mp=nt.nodes.new('ShaderNodeMapping');nt.links.new(uv.outputs[0],mp.inputs[0]);nt.links.new(mp.outputs[0],wv.inputs[0]);nt.links.new(wv.outputs[1],bp.inputs['Height']);nt.links.new(bp.outputs[0],p.inputs['Normal'])
        if rib: wv.bands_direction='X';wv.inputs['Scale'].default_value=rib;bp.inputs['Strength'].default_value=.28;bp.inputs['Distance'].default_value=.002
        else:
            wv.bands_direction='DIAGONAL';wv.inputs['Scale'].default_value=75;wv.inputs['Distortion'].default_value=1.2;bp.inputs['Strength'].default_value=.16;bp.inputs['Distance'].default_value=.0008
    return m
lin=lambda c:tuple(((x/255)/12.92 if x/255<=.04045 else((x/255+.055)/1.055)**2.4) for x in c)+(1,)
def mesh(nm,v,f,uv=None,mats=()):
    me=bpy.data.meshes.new(nm);me.from_pydata(np.asarray(v).tolist(),[],[list(map(int,q)) for q in f]);me.update();me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if uv is not None: L=me.uv_layers.new(name='UVMap');L.data.foreach_set('uv',np.asarray(uv,np.float32).ravel())
    for m in mats: me.materials.append(m)
    o=bpy.data.objects.new(nm,me);sc.collection.objects.link(o);return o
blank=Image.new('RGB',(W,H));mF=mat('F',bimg(blank,'f'));mB=mat('B',bimg(blank,'b'))
co=PAT[TR].reshape(-1,2);uv=np.c_[(co[:,0]+.60)/1.20,(co[:,1]-(.72-H/PX))/(H/PX)]
shirt=mesh('shirt',V,TR,uv,(mF,mB));shirt.data.polygons.foreach_set('material_index',(~FR).astype(int))
sm=shirt.modifiers.new('sm','SMOOTH');sm.factor=.4;sm.iterations=2
so=shirt.modifiers.new('so','SOLIDIFY');so.thickness=.0016;so.offset=1
# ---- collar, built on the draped neck edge
mC=mat('C',img=bimg(Image.new('RGB',(512,64)),'c0'),rib=95,knit=False)
def sdf(p):
    q=(p-org)/.008;i=np.clip(np.floor(q).astype(int),0,np.array(S.shape)-2);f=q-i;r=0
    for a in(0,1):
        for b in(0,1):
            for c in(0,1): r=r+S[i[:,0]+a,i[:,1]+b,i[:,2]+c]*np.prod(np.where([a,b,c],f,1-f),1)
    return r
def grad(p):
    e=.005;g=np.stack([(sdf(p+np.eye(3)[a]*e)-sdf(p-np.eye(3)[a]*e)) for a in range(3)],1);return g/(np.linalg.norm(g,axis=1,keepdims=True)+1e-9)
L=V[neck];n=len(L)
s_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([L,L[:1]]),axis=0),axis=1))];N=240;u=np.linspace(0,s_[-1],N,endpoint=False)
P=np.stack([np.interp(u,s_,np.r_[L[:,a],L[:1,a]]) for a in range(3)],1);P=g1(P,1.2 if VN else 3,axis=0,mode='wrap')
T=np.roll(P,-1,0)-np.roll(P,1,0);T/=np.linalg.norm(T,axis=1,keepdims=True)
tree=KD(V);ii=tree.query(P,40)[1];I_=V[ii].mean(1)-P;I_-=(I_*T).sum(1,keepdims=True)*T;O=-I_/np.linalg.norm(I_,axis=1,keepdims=True);O=g1(O,2.5 if VN else 5,axis=0,mode='wrap');O/=np.linalg.norm(O,axis=1,keepdims=True)
NN=np.cross(T,O);cen=P.mean(0);NN*=np.sign((NN*(P-cen)).sum(1).mean() or 1);NN=g1(NN,5,axis=0,mode='wrap');NN/=np.linalg.norm(NN,axis=1,keepdims=True)
COL=[]
def strip(rows,closed=True,name='collar',mt=mC,th=.0028,uvs=1.):
    M=len(rows);v=np.vstack(rows);n=len(rows[0]);f=[];uvv=[]
    for r in range(M-1):
        for i in range(n if closed else n-1):
            j=(i+1)%n;f.append((r*n+i,r*n+j,(r+1)*n+j,(r+1)*n+i));a=i/n*uvs;b=(i+1)/n*uvs;uvv+=[(a,r/(M-1)),(b,r/(M-1)),(b,(r+1)/(M-1)),(a,(r+1)/(M-1))]
    o=mesh(name,v,f,uvv,(mt,));q=o.modifiers.new('so','SOLIDIFY');q.thickness=th;q.offset=0;q=o.modifiers.new('ss','SUBSURF');q.render_levels=2;COL.append(o);return o
CREW=[];FOLD=[];PLK=[]
wd=.0175
rows=[P-O*.003+NN*.0012]+[P+O*wd*x+NN*(.0016-.0030*x*x)+np.array([0,0,.003])*x*x for x in(.0,.15,.35,.6,.85,1.)]
if VN:   # mitre the rib down the middle of the V
    fr_=(P[:,1]<cen[1])&(np.abs(P[:,0])<.06);sg_=np.sign(P[:,0])
    for q in rows: cr=fr_&(q[:,0]*sg_<0);q[cr,0]=0
strip(rows,uvs=1.);CREW=COL[:];COL.clear()
if not VN:
    # a fold-over collar, open at the centre front
    i0=int(np.argmin(np.abs(P[:,0])+(P[:,1]>cen[1])*9));P=np.roll(P,-i0,0);O=np.roll(O,-i0,0);NN=np.roll(NN,-i0,0)
    q=slice(2,N-1);p,o_,n_=P[q],O[q],NN[q];m=len(p);tt=np.abs(np.linspace(-1,1,m));fr=np.clip((tt-.55)/.45,0,1)
    rows=[p,p+o_*.008+n_*.001,p+o_*.016+n_*.003,p+o_*.021+n_*.007,p+o_*.018+n_*.012]
    ln=.028+.017*fr**2
    side=np.sign(p[:,:1])*np.array([[1.,0,0]])
    for x in(.25,.5,.75,1.):
        c_=p-o_*(ln*x)[:,None]+n_*.010+side*(.012*fr**3*x)[:,None]
        for _ in range(3):
            sd=sdf(c_);c_=c_+grad(c_)*np.maximum(.0135-sd,0)[:,None]
        rows.append(c_)
    strip(rows,False,th=.0032);FOLD=COL[:];COL.clear()
    zc=np.linspace(P[0][2]+.004,P[0][2]-.058,16);g=np.linspace(-.014,.014,5);rw=[]
    fv=V[np.unique(TR[FR])];ft=KD(fv[:,[0,2]])
    for z in zc:
        pt=np.c_[g,np.full(5,z)];dd,jj=ft.query(pt,6);y=(fv[jj,1]/(dd+1e-4)).sum(1)/(1/(dd+1e-4)).sum(1);rw.append(np.c_[g,y-.0035,np.full(5,z)])
    mP=mat('P',col=(1,1,1,1));strip(rw,False,'placket',mP,.003)
    PLK=COL[:]
# ---- studio
wd_=bpy.data.worlds.new('w');sc.world=wd_;wd_.use_nodes=True;wd_.node_tree.nodes['Background'].inputs[0].default_value=(.62,.64,.68,1);wd_.node_tree.nodes['Background'].inputs[1].default_value=.42
sg=-1 if back else 1
def light(loc,e,size,tgt=(0,0,.4)):
    l=bpy.data.lights.new('l','AREA');l.energy=e;l.size=size;o=bpy.data.objects.new('l',l);o.location=(loc[0],loc[1]*sg,loc[2]);sc.collection.objects.link(o);o.rotation_euler=(Vector(tgt)-o.location).to_track_quat('-Z','Y').to_euler()
light((-1.5,-1.0,1.35),29,.55);light((1.6,-1.5,.6),17,1.2);light((1.2,1.3,1.4),22,.6);light((-1.3,1.3,1.0),10,.6)
cam=bpy.data.cameras.new('c');cam.type='PERSP';cam.lens=85;co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co
ang,tg,dist,res=180 if back else 22,(0,0,.384),1.95 if keeper else 1.80,(560,640)
a=np.radians(ang);co.location=(tg[0]+dist*np.sin(a),tg[1]-dist*np.cos(a),tg[2]+dist*.10);co.rotation_euler=(Vector(tg)-co.location).to_track_quat('-Z','Y').to_euler()
sc.render.engine='CYCLES';sc.cycles.samples=32;sc.cycles.use_denoising=True;sc.render.film_transparent=True;sc.render.resolution_x,sc.render.resolution_y=res;sc.view_settings.view_transform='Standard';sc.view_settings.exposure=.36;sc.render.use_persistent_data=False;sc.render.threads_mode='FIXED';sc.render.threads=4
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA'
tmp=OUT/f'.{view}.png'
def save(name):
    """Crop to the shirt, centre it on the 440 x 580 card every picture shares, and write each size."""
    m=Image.open(tmp);m=m.crop(m.getbbox());k=min(432/m.width,570/m.height);m=m.resize((round(m.width*k),round(m.height*k)),Image.LANCZOS)
    o=Image.new('RGBA',(440,580));o.paste(m,((440-m.width)//2,6))
    for s in SIZES[view]: o.resize((s,round(s*580/440)),Image.LANCZOS).save(OUT/f'{name}-{s}.webp',quality=84,method=6)
    tmp.unlink()
OUT.mkdir(parents=True,exist_ok=True)
for spec in specs:
    c=spec[:3];gk=spec.endswith('_1')
    for m_,fr_ in((mF,True),(mB,False)):
        n_=m_.node_tree.nodes['IMG'];old=n_.image;n_.image=bimg(texture(c,fr_,gk),'t');bpy.data.images.remove(old)
    kk=(kits.GK if gk else kits.KITS)[c];nk_='' if gk else kits.NECK.get(c,'')
    for o in CREW:o.hide_render=nk_ in('fold','foldp')
    for o in FOLD:o.hide_render=nk_ not in('fold','foldp')
    for o in PLK:o.hide_render=nk_!='foldp'
    ci=np.zeros((64,512,3));lo=0
    for sh_,cc in kk['col']: ci[int(lo*64):int(sh_*64)]=hx(cc);lo=sh_
    if 'colfront' in kk: ci[:26,:60]=hx(kk['colfront']);ci[:26,-60:]=hx(kk['colfront'])
    ci=Image.fromarray(ci.astype('uint8')).transpose(Image.FLIP_TOP_BOTTOM)
    n_=mC.node_tree.nodes['IMG'];old=n_.image;n_.image=bimg(ci,'c');bpy.data.images.remove(old)
    if not VN: mP.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=lin(hx(kk.get('placket',kk['base'])))
    sc.render.filepath=str(tmp);bpy.ops.render.render(write_still=True)
    save(f"{'back' if back else 'shirt'}_{kits.CODE[c]}{'_1' if gk else ''}");print('done',spec,flush=True)
