"""The 2026/27 kits as data: colours and simple versions of each club's pattern. render.py draws them (see README.md).

No crests, real sponsors, makers' logos or makers' shoulder stripes. CODE is FPL's club code, which the picture names use.
"""
CODE = dict(ARS=3, AVL=7, BOU=91, BRE=94, BHA=36, CHE=8, COV=9, CRY=31, EVE=11, FUL=54, HUL=88, IPS=40, LEE=2, LIV=14,
            MCI=43, MUN=1, NEW=4, NFO=17, SUN=56, TOT=6)

# base; sl sleeve (default base); col collar bands from the seam to the edge [(share, colour)]; polo fold-over collar;
# cuff bands from the edge in cm [(cm, colour)]; sh one plain shoulder band; side panel; pat (kind, ...)
W_='#f6f6f6';K_='#17181b'
KITS={
'ARS':dict(base='#e5161f',sl=W_,col=[(1,'#94152a')],cuff=[(1.5,'#c4162a')]),
'AVL':dict(base='#541531',polo=1,col=[(.84,'#a9cdf0'),(1,'#7f2344')],cuff=[(1.9,'#a9cdf0')],placket='#a9cdf0',sh='#a9cdf0'),
'BHA':dict(base='#0d5fc4',col=[(1,W_)],cuff=[(1.0,'#0b4fa6')],pat=('pin',W_,.037,.0016)),
'BOU':dict(base='#e01a24',sl='#e01a24',col=[(1,K_)],cuff=[(1.4,'#e01a24')],pat=('stripe',K_,.050,1),spat=('half',K_)),
'BRE':dict(base=W_,sl='#d90b26',col=[(.62,K_),(1,'#f4b51e')],cuff=[(.7,'#f4b51e'),(1.0,K_)],pat=('stripe','#d90b26',.076,1)),
'CHE':dict(base='#1b3ea3',polo=1,col=[(1,'#1b3ea3')],cuff=[(1.2,'#17358c')],placket='#1b3ea3',pipe='#d9cf4a'),
'COV':dict(base=W_,sl=W_,col=[(1,'#12305f')],cuff=[(1.2,W_)],pat=('stripe','#1f73ba',.048,1,'mottle'),spat=('stripe','#1f73ba',.048)),
'CRY':dict(base=W_,col=[(.55,W_),(.78,'#d8322e'),(1,'#1f4f8f')],cuff=[(.5,'#1f4f8f'),(.5,'#d8322e')],pat=('sash','#dd332d','#1d5596'),spat=('sash','#dd332d')),
'EVE':dict(base='#1a3da6',col=[(1,W_)],colfront='#f0a21c',cuff=[(.9,W_),(.9,'#f0a21c')]),
'FUL':dict(base=W_,col=[(.6,K_),(1,'#d8202c')],cuff=[(.6,'#d8202c'),(1.3,K_)],sh=K_),
'HUL':dict(base='#f39a11',sl='#f39a11',polo=1,col=[(1,W_)],cuff=[(1.6,W_)],placket='#f39a11',pat=('stripe',K_,.082,0),spat=('half',K_)),
'IPS':dict(base='#123f97',col=[(.72,'#0f347e'),(1,W_)],cuff=[(.7,W_)],side=W_),
'LEE':dict(base=W_,col=[(.35,'#f2e14b'),(.75,'#1f4f96'),(1,'#f2e14b')],cuff=[(.6,'#f2e14b'),(1.6,'#1f4f96')],sh='#1f4f96',pat=('hoop','#f0df45','#6b8fc0',.034,.0024)),
'LIV':dict(base='#b01232',col=[(.75,'#b01232'),(1,W_)],cuff=[(.7,W_)],pat=('fleck','#e9b8bf')),
'MCI':dict(base='#74b4e0',col=[(1,W_)],cuff=[(1.4,W_)],side=W_,pat=('fade','#d8f6ef')),
'MUN':dict(base='#d20a22',polo=1,col=[(.70,'#d20a22'),(.86,W_),(1,K_)],cuff=[(.5,W_),(.4,K_),(.5,W_)],placket='#d20a22'),
'NEW':dict(base=W_,sl=W_,col=[(1,K_)],cuff=[(.5,'#3f9fc9'),(1.6,K_)],sh='#3f9fc9',pat=('bar',K_),spat=('bar',K_)),
'NFO':dict(base='#d41e2a',col=[(.7,'#d9121f'),(1,W_)],cuff=[(1.4,'#e0141f')],pat=('mottle','#8f1420')),
'SUN':dict(base=W_,sl='#e2121b',polo=1,col=[(1,W_)],cuff=[(.9,W_)],placket=W_,pat=('stripe','#e2121b',.046,0),spat=('stripe',W_,.046)),
'TOT':dict(base='#f8f8f8',col=[(1,'#f8f8f8')],cuff=[(.45,'#1b2350')],side2='#1b2350'),
}
GK={
'ARS':dict(base='#dedede',col=[(1,'#cfcfd2')],cuff=[(2,'#dedede')],sh=K_,pat=('low','#b9b7ac')),
'AVL':dict(base='#fdf000',col=[(1,'#fdf000')],cuff=[(2,'#fdf000')],sh=K_,pat=('low','#efc21c')),
'BHA':dict(base='#ff3d7f',col=[(1,'#ff3d7f')],cuff=[(3,'#ff2f73')],pat=('zig','#c55fc0')),
'BOU':dict(base='#7d5cb8',col=[(1,K_)],cuff=[(2,'#7d5cb8')],pat=('shard','#1f98a8',K_)),
'BRE':dict(base='#e9a0fb',col=[(1,K_)],cuff=[(2,'#e9a0fb')],arm=K_),
'CHE':dict(base='#17191d',col=[(1,K_)],cuff=[(2.5,'#050506')],pat=('zig','#31505c')),
'COV':dict(base='#0d4b33',col=[(1,'#22387a')],cuff=[(2,'#0d4b33')],side='#22387a'),
'CRY':dict(base='#45dc35',col=[(1,'#35c32a')],cuff=[(2,'#45dc35')],side='#c8307f',pat=('shard','#6cec55','#38c42c')),
'EVE':dict(base='#7dfa00',col=[(1,K_)],cuff=[(2,'#7dfa00')],pat=('mottle','#63d400')),
'FUL':dict(base='#1f9ae0',col=[(1,'#1f9ae0')],cuff=[(2.5,'#0f6fc0')],sh='#8fdcf7',pat=('low','#63bdf0')),
'HUL':dict(base='#0a3427',col=[(.8,'#0a3427'),(1,W_)],cuff=[(.6,'#0a3427'),(.5,W_)]),
'IPS':dict(base='#6eeeda',col=[(1,'#4fd6c2')],cuff=[(2,'#6eeeda')],pat=('web','#49b8a8','#dcf59a')),
'LEE':dict(base='#66fb66',col=[(1,'#66fb66')],cuff=[(2,'#66fb66')],sh=K_,pat=('low','#27a83c')),
'LIV':dict(base='#17553d',col=[(.8,'#123f2e'),(1,W_)],cuff=[(2,'#17553d')],pat=('fleck','#c9dbd2')),
'MCI':dict(base='#ff6152',col=[(1,K_)],cuff=[(2.5,K_)],pat=('hex',K_)),
'MUN':dict(base='#0d0d0e',col=[(1,K_)],cuff=[(2,'#0d0d0e')],sh='#9a9a9c'),
'NEW':dict(base='#fdf000',col=[(1,'#fdf000')],cuff=[(2,'#fdf000')],sh=K_,pat=('low','#efc21c')),
'NFO':dict(base='#2f9cfb',col=[(1,'#2f9cfb')],cuff=[(2.5,'#0f79d6')],sh='#8adcf2',pat=('low','#1c62b0')),
'SUN':dict(base='#fdce0c',col=[(1,'#fdce0c')],cuff=[(2,'#fdce0c')],sh=K_),
'TOT':dict(base='#ff3d7f',col=[(1,'#ff3d7f')],cuff=[(3,'#ff2f73')],pat=('zig','#c55fc0')),
}

# neckline each club wears this season; everyone else is round
NECK=dict(AVL='foldp',CHE='foldp',SUN='foldp',HUL='fold',MUN='fold',BHA='v',COV='v',NFO='v',TOT='v')

# sponsor and logo: (colour, outline or 0, solid panel behind it or 0)
D_='#17181b';N_='#12305f'
SPONS=dict(ARS=(W_,0,0),AVL=('#a9cdf0',0,0),BHA=(W_,0,0),BOU=(W_,D_,0),BRE=(D_,W_,0),CHE=('#e9e050',0,0),COV=(N_,W_,0),CRY=(N_,W_,0),EVE=(W_,0,0),FUL=(D_,0,0),HUL=(W_,D_,0),IPS=(W_,0,0),LEE=('#1f4f96',0,0),
 LIV=(W_,0,0),MCI=(N_,0,0),MUN=(W_,0,0),NEW=(W_,0,K_),NFO=(W_,0,0),SUN=(D_,W_,0),TOT=('#1b2350',0,0))
SPONSG={c:(D_,0,0) for c in GK}|{c:(W_,0,0) for c in('CHE','COV','HUL','LIV','MUN','BHA','TOT','FUL','NFO')}|dict(BOU=(W_,D_,0),MCI=(W_,D_,0))
