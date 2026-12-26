"""Cut a shirt pattern, wrap it round a mannequin and let a cloth simulation drape it: drape.py match|matchv|keeper

Writes NAME.npz to $KIT_WORK (default ./kit-work). About 15 seconds each. "matchv" is the V-neck cut.
"""
import os
import numpy as np, triangle, sys, time
from scipy.ndimage import gaussian_filter
name=sys.argv[1]; VN=name.endswith('v'); base_=name[:-1] if VN else name; CFG={
 'match':dict(z0=.085,w=.250,hem=.236,slen=.205,cuff=.150,wa=.222,edge=.0065,bend=.10,mu=.35,frames=130,arm=73,neck=.085,drop=.104),
 'keeper':dict(z0=.085,w=.250,hem=.236,slen=.505,cuff=.105,wa=.222,edge=.0065,bend=.10,mu=.35,frames=140,arm=78,neck=.085,drop=.104,al=.56),
}[base_]
if VN: CFG['drop']=.128
c=CFG
def curve(p0,p1,p2,n): t=np.linspace(0,1,n)[:,None]; return (1-t)**2*np.array(p0)+2*t*(1-t)*np.array(p1)+t*t*np.array(p2)
def resamp(P,h):
    P=np.array(P);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))];n=max(2,int(round(d[-1]/h))+1);s=np.linspace(0,d[-1],n)
    return np.c_[np.interp(s,d,P[:,0]),np.interp(s,d,P[:,1])]
HPS=np.array([c['neck'],.70]); SH=np.array([.205,.660])
ax=np.array([.72,-.69]);ax/=np.linalg.norm(ax);pp=np.array([ax[1],-ax[0]])
CT=SH+ax*c['slen']; CB=CT+pp*c['cuff']; UA=np.array([c['w'],.452])
h=c['edge']
def half(front):
    dz=c['drop'] if front else .022
    neck=curve([0,.70-dz],[c['neck']*(.92 if front else .75),.70-dz],HPS,60)
    if front and VN: neck=curve([0,.70-dz],[c['neck']*.64,.70-dz*.52],HPS,60)
    return [('neck',resamp(neck,h)),('sho',resamp(np.vstack([[HPS],curve(HPS,[.17,.685],SH,20)[1:],curve(SH,SH+ax*.05,CT,20)[1:]]),h)),
            ('cuff',resamp([CT,CB],h)),('under',resamp(np.vstack([[CB],curve(CB,UA+[.004,-.012],UA-[0,.03],20)[1:],curve(UA-[0,.03],[c['wa'],.27],[c['hem'],c['z0']],30)[1:]]),h)),
            ('hem',resamp(curve([c['hem'],c['z0']+.012],[c['hem']*.5,c['z0']-.014],[0,c['z0']-.014],30),h))]
def panel(front):
    H=half(front);P=[];T=[]
    for tag,s in H:
        for q in s[:-1]: P.append(q);T.append(tag)
    P=np.array(P)
    # mirror: right half goes neck-centre .. hem-centre; then the left half back up
    L=P[1:][::-1]*[-1,1]; LT=T[1:][::-1]; hemc=np.array([[0,c['z0']-.014]])
    B=np.vstack([P,hemc,L]);tg=T+['hem']+LT
    m=len(B);seg=np.c_[np.arange(m),(np.arange(m)+1)%m]
    from skimage.measure import points_in_poly
    from scipy.spatial import cKDTree as KD
    xs=np.arange(-.62,.62,h);rows=np.arange(-.01,.75,h*.866);G_=np.vstack([np.c_[xs+(h/2 if r%2 else 0),np.full(len(xs),z)] for r,z in enumerate(rows)])
    G_=G_+np.random.default_rng(1).normal(0,h*.06,G_.shape)
    G_=G_[points_in_poly(G_,B)];G_=G_[KD(B).query(G_)[0]>h*.6]
    t=triangle.triangulate(dict(vertices=np.vstack([B,G_]),segments=seg),'p')
    return t['vertices'],t['triangles'],m,tg
F,Ft,m,tg=panel(True);K,Kt,m2,tg2=panel(False)
# seam points (everything but neck, cuff and hem) are shared by front and back
def bkey(V,m): return {(round(a,5),round(b,5)):i for i,(a,b) in enumerate(V[:m])}
kb=bkey(K,m2);open_={'neck','cuff','hem'}
remap=np.arange(len(K))+len(F);
# keep only seams: a point is a seam point when it sits on 'sho' or 'under'
sh=[i for i in range(m) if tg[i] in('sho','under') or (tg[i]=='cuff' and np.allclose(np.abs(F[i]),CT,atol=1e-6)) or (tg[i]=='hem' and abs(abs(F[i][0])-c['hem'])<1e-6)]
cnt=0
for i in sh:
    j=kb.get((round(F[i][0],5),round(F[i][1],5)))
    if j is not None: remap[j]=i;cnt+=1
used=np.unique(remap[remap>=len(F)]);cmp=np.full(len(F)+len(K),-1);cmp[:len(F)]=np.arange(len(F));cmp[used]=len(F)+np.arange(len(used))
remap=cmp[remap]
PAT=np.vstack([F,K[np.array([i for i in range(len(K)) if remap[i]>=len(F)])]])
tris=np.vstack([Ft,remap[Kt][:,::-1]]);face_front=np.r_[np.ones(len(Ft),bool),np.zeros(len(Kt),bool)]
nf=len(F)
from scipy.spatial import cKDTree
seam=PAT[sh];d,_=cKDTree(seam).query(PAT)
off=.006+.030*(1-np.exp(-d/.05));off[sh]=0
Y=np.r_[-off[:nf],off[nf:]]
V=np.c_[PAT[:,0],Y,PAT[:,1]]
print(name,'verts',len(V),'tris',len(tris),'shared',cnt)
# ---- mannequin as a distance field
gx=np.arange(-.46,.46,.008);gy=np.arange(-.2,.2,.008);gz=np.arange(-.12,.86,.008)
X,Yg,Z=np.meshgrid(gx,gy,gz,indexing='ij')
def cap(a,b,r0,r1,sy=1):
    a=np.array(a);b=np.array(b);ab=b-a;P=np.stack([X-a[0],(Yg-a[1])/sy,Z-a[2]],-1);t=np.clip((P@ab)/(ab@ab),0,1);return np.linalg.norm(P-t[...,None]*ab,axis=-1)-(r0+(r1-r0)*t)
def smin(a,b,k): q=np.clip(.5+.5*(b-a)/k,0,1);return b*(1-q)+a*q-k*q*(1-q)
zs=[-.12,0,.10,.22,.34,.44,.52,.58,.615,.640,.655,.672,.69]
A=np.interp(Z,zs,[.160,.162,.156,.149,.163,.180,.186,.186,.184,.172,.140,.092,.06]);Bd=np.interp(Z,zs,[.106,.106,.099,.096,.108,.120,.112,.094,.080,.068,.060,.052,.045])
cy=np.interp(Z,zs,[0,0,0,0,-.006,-.012,-.008,0,.006,.008,.010,.012,.012])
r=((np.abs(X)/A)**2.5+(np.abs(Yg-cy)/Bd)**2.5)**(1/2.5);S=(r-1)*np.minimum(A,Bd);S=np.maximum(S,Z-.69)
S=smin(S,cap([0,.012,.60],[0,.0,.80],.056,.052),.03)
S=gaussian_filter(S,.8)
G=30
from numba import njit
E=np.sort(np.vstack([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]]),1);opp=np.r_[tris[:,2],tris[:,0],tris[:,1]]
o=np.lexsort((E[:,1],E[:,0]));E=E[o];opp=opp[o]
same=(E[1:]==E[:-1]).all(1);first=np.r_[True,~same];Eu=E[first]
bi=np.where(same)[0];B=np.c_[opp[bi],opp[bi+1]]
def rest(e):   # lengths in the flat pattern, so the cloth never stretches to fit; across a seam use both halves
    r=np.linalg.norm(PAT[e[:,0]]-PAT[e[:,1]],axis=1);return r
re=rest(Eu)
# opposite corners across a seam lie on top of each other in the pattern: rest = twice the height over the edge
em=E[bi];mid=(PAT[em[:,0]]+PAT[em[:,1]])/2;rb=np.linalg.norm(PAT[B[:,0]]-mid,axis=1)+np.linalg.norm(PAT[B[:,1]]-mid,axis=1)
seamedge=np.linalg.norm(PAT[B[:,0]]-PAT[B[:,1]],axis=1)<rb*.6;rb[~seamedge]=np.linalg.norm(PAT[B[:,0]]-PAT[B[:,1]],axis=1)[~seamedge]
isF=np.arange(len(PAT))<nf
rng=np.random.default_rng(3);p1=rng.permutation(len(Eu));p2=rng.permutation(len(B));Eu=Eu[p1];re=re[p1];B=B[p2];rb=rb[p2];seamedge=seamedge[p2]
@njit(fastmath=True)
def samp(S,x,y,z,o0,o1,o2,H):
    fx=(x-o0)/H;fy=(y-o1)/H;fz=(z-o2)/H
    if fx<0 or fy<0 or fz<0 or fx>=S.shape[0]-1 or fy>=S.shape[1]-1 or fz>=S.shape[2]-1: return 1.
    i=int(fx);j=int(fy);k=int(fz);a=fx-i;b=fy-j;c=fz-k
    return ((S[i,j,k]*(1-a)+S[i+1,j,k]*a)*(1-b)+(S[i,j+1,k]*(1-a)+S[i+1,j+1,k]*a)*b)*(1-c)+((S[i,j,k+1]*(1-a)+S[i+1,j,k+1]*a)*(1-b)+(S[i,j+1,k+1]*(1-a)+S[i+1,j+1,k+1]*a)*b)*c
@njit(fastmath=True)
def run(V,E,re,B,rb,kb,S,org,H,s0,frames,G,sub,mu,TH,damp,sd,a0,a1,al):
    n=len(V);P=V.copy();U=np.zeros_like(V);dt=1/60/sub;g=-9.8
    HS=1<<16;head=np.empty(HS,np.int64);nxt=np.empty(n,np.int64)
    for f in range(frames):
        for q in range(sub):
            t=min(1.,(f+q/sub)/G);sy=s0+(1-s0)*t*t*(3-2*t);gg=g*min(1.,.15+f/(G*1.3))
            for i in range(n):
                U[i,2]+=gg*dt
                for a in range(3): U[i,a]*=(1-damp*dt);P[i,a]=V[i,a]+U[i,a]*dt
            for e in range(len(E)):
                i=E[e,0];j=E[e,1];x=P[i,0]-P[j,0];y=P[i,1]-P[j,1];z=P[i,2]-P[j,2];L=(x*x+y*y+z*z)**.5+1e-12
                k=.5*(L-re[e])/L*(.95 if L>re[e] else .6);P[i,0]-=k*x;P[i,1]-=k*y;P[i,2]-=k*z;P[j,0]+=k*x;P[j,1]+=k*y;P[j,2]+=k*z
            for e in range(len(B)):
                i=B[e,0];j=B[e,1];x=P[i,0]-P[j,0];y=P[i,1]-P[j,1];z=P[i,2]-P[j,2];L=(x*x+y*y+z*z)**.5+1e-12
                k=.5*kb[e]*(L-rb[e])/L
                if L>rb[e]: k*=.3
                P[i,0]-=k*x;P[i,1]-=k*y;P[i,2]-=k*z;P[j,0]+=k*x;P[j,1]+=k*y;P[j,2]+=k*z
            if sd>0 and q%4==0:   # cloth against cloth
                head[:]=-1
                for i in range(n):
                    h=(int(np.floor(P[i,0]/sd))*73856093^int(np.floor(P[i,1]/sd))*19349663^int(np.floor(P[i,2]/sd))*83492791)&(HS-1);nxt[i]=head[h];head[h]=i
                for i in range(n):
                    cx=int(np.floor(P[i,0]/sd));cy=int(np.floor(P[i,1]/sd));cz=int(np.floor(P[i,2]/sd))
                    for dx in range(-1,2):
                        for dy in range(-1,2):
                            for dz in range(-1,2):
                                j=head[((cx+dx)*73856093^(cy+dy)*19349663^(cz+dz)*83492791)&(HS-1)]
                                while j>=0:
                                    if j<i:
                                        x=P[i,0]-P[j,0];y=P[i,1]-P[j,1];z=P[i,2]-P[j,2];d2=x*x+y*y+z*z
                                        if d2<sd*sd and d2>1e-14:
                                            L=d2**.5;k=.5*(sd-L)/L*.5;P[i,0]+=k*x;P[i,1]+=k*y;P[i,2]+=k*z;P[j,0]-=k*x;P[j,1]-=k*y;P[j,2]-=k*z
                                    j=nxt[j]
            for i in range(n):
                x=P[i,0];y=P[i,1]/sy;z=P[i,2];d=samp(S,x,y,z,org[0],org[1],org[2],H)
                if d<.03:
                    e=.004;gx=(samp(S,x+e,y,z,org[0],org[1],org[2],H)-samp(S,x-e,y,z,org[0],org[1],org[2],H))/(2*e)
                    gy=(samp(S,x,y+e,z,org[0],org[1],org[2],H)-samp(S,x,y-e,z,org[0],org[1],org[2],H))/(2*e)/sy
                    gz=(samp(S,x,y,z+e,org[0],org[1],org[2],H)-samp(S,x,y,z-e,org[0],org[1],org[2],H))/(2*e)
                    G2=(gx*gx+gy*gy+gz*gz)**.5+1e-9;pen=TH-d/G2
                    if pen>0:
                        gx/=G2;gy/=G2;gz/=G2;P[i,0]+=pen*gx;P[i,1]+=pen*gy;P[i,2]+=pen*gz
                        dx=P[i,0]-V[i,0];dy=P[i,1]-V[i,1];dz=P[i,2]-V[i,2];dn=dx*gx+dy*gy+dz*gz
                        tx=dx-dn*gx;ty=dy-dn*gy;tz=dz-dn*gz;T=(tx*tx+ty*ty+tz*tz)**.5+1e-12;k=min(1.,mu*pen/T)
                        P[i,0]-=k*tx;P[i,1]-=k*ty;P[i,2]-=k*tz
            if a1>0:   # the arms, swinging down from the pattern's angle to a natural one
                w=min(1.,max(0.,(f-G)/45.));w=w*w*(3-2*w);an=a0+(a1-a0)*w;ux=np.cos(an);uz=-np.sin(an)
                for i in range(n):
                    sg=1. if P[i,0]>0 else -1.;x=P[i,0]*sg-.166;y=P[i,1]/sy;z=P[i,2]-.588
                    tt=min(al,max(0.,x*ux+z*uz));r=.050-.03*tt;x-=tt*ux;z-=tt*uz;L=(x*x+y*y+z*z)**.5+1e-9;nx=x/L;ny=y/L/sy;nz=z/L;q2=(nx*nx+ny*ny+nz*nz)**.5
                    pen=TH-(L-r)/q2
                    if pen>0:
                        nx/=q2;ny/=q2;nz/=q2;pen=min(pen,.004);P[i,0]+=pen*nx*sg;P[i,1]+=pen*ny;P[i,2]+=pen*nz
            for i in range(n):
                for a in range(3): U[i,a]=(P[i,a]-V[i,a])/dt;V[i,a]=P[i,a]
                sp=(U[i,0]**2+U[i,1]**2+U[i,2]**2)**.5
                if sp>2.5:
                    for a in range(3):U[i,a]*=2.5/sp
    return V
t=time.time();kb_=np.where(seamedge,.02,c['bend'])
out=run(V.copy(),Eu,re,B,rb,kb_,S,np.array([gx[0],gy[0],gz[0]]),.008,.05,c['frames'],G,c.get('sub',24),c['mu'],.004,c.get('damp',2.),h*.8,np.radians(44),np.radians(c['arm']),c.get('al',.30))
nk=[i for i in range(m) if tg[i]=='neck' or np.allclose(np.abs(F[i]),HPS,atol=1e-6)]
bk=[remap[i] for i in range(m2) if tg2[i]=='neck' or np.allclose(np.abs(K[i]),HPS,atol=1e-6)]
ed=np.sort(np.vstack([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]]),1);ue,ct=np.unique(ed,axis=0,return_counts=True);be=ue[ct==1];adj={}
for a_,b_ in be: adj.setdefault(a_,[]).append(b_);adj.setdefault(b_,[]).append(a_)
def loop(st):
    L=[st];pv=None
    while True:
        nx=[q for q in adj[L[-1]] if q!=pv]
        if nx[0]==st and len(L)>2 or len(nx)<1: return L
        pv=L[-1];L.append(nx[0])
        if L[-1]==st: return L[:-1]
i0=min(nk,key=lambda i:abs(PAT[i][0])+ (0 if i<nf else 9));neck=loop(i0)
WORK=os.environ.get('KIT_WORK','kit-work');os.makedirs(WORK,exist_ok=True)
np.savez(f'{WORK}/{name}.npz',S=S,org=np.array([gx[0],gy[0],gz[0]]),neck=neck,v=out,pat=PAT,tris=tris,front=face_front,cfg=np.array([c['w'],c['hem'],c['slen'],c['cuff'],c['neck'],c['drop'],c['z0']]))
print(name,'done',round(time.time()-t))
