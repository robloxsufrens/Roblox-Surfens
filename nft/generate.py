import colorsys, hashlib, json, os
import numpy as np
from PIL import Image, ImageEnhance

BASE = os.path.expanduser('~/workspace/surfens-nft')
SAMPLES = [
    # file, character, aura, markings, palette, background
    ('trait-01.png','Jake','Void','Labyrinth','Violet','Deep Space'),
    ('trait-02.png','Jake','Solar','Tribal','Gold','Sunset Track'),
    ('trait-03.png','Tricky','Bloom','Hearts','Pink','Candy Sky'),
    ('trait-04.png','Tricky','Frost','Snowflake','Ice','Frozen Night'),
    ('trait-05.png','Fresh','Pulse','Equalizer','Neon','Club Violet'),
    ('trait-06.png','Fresh','Shadow','Circuit','Mono','Black Void'),
    ('trait-07.png','Yutani','Core','Circuit','Ultraviolet','Digital Ink'),
    ('trait-08.png','Yutani','Prism','Rainbow Wave','Prism','Aurora'),
]
# aura colour names by final hue sector (degrees)
HUES = [(15,'Ember'),(45,'Solar'),(75,'Volt'),(105,'Venom'),(140,'Jade'),
        (170,'Mint'),(200,'Frost'),(230,'Azure'),(260,'Void'),(290,'Ultraviolet'),
        (320,'Magenta'),(345,'Bloom'),(360,'Ember')]

def hue_name(deg):
    for limit,name in HUES:
        if deg <= limit: return name
    return 'Ember'

def shift_hue(img, shift_deg, sat_boost, bright):
    """Rotate hue of saturated pixels only, so skin/face stays natural."""
    arr = np.asarray(img).astype(np.float32)/255.0
    r,g,b = arr[...,0],arr[...,1],arr[...,2]
    mx = arr.max(axis=2); mn = arr.min(axis=2); d = mx-mn
    # rgb -> hsv (vectorised)
    h = np.zeros_like(mx)
    mask = d > 1e-6
    idx = mask & (mx==r); h[idx] = ((g-b)[idx]/d[idx]) % 6
    idx = mask & (mx==g); h[idx] = (b-r)[idx]/d[idx] + 2
    idx = mask & (mx==b); h[idx] = (r-g)[idx]/d[idx] + 4
    h = h/6.0
    s = np.where(mx>1e-6, d/np.maximum(mx,1e-6), 0)
    v = mx
    # weight: full shift for saturated, none for skin/grey
    w = np.clip((s-0.25)/0.35, 0, 1)
    h = (h + w*(shift_deg/360.0)) % 1.0
    s = np.clip(s*sat_boost, 0, 1)
    v = np.clip(v*bright, 0, 1)
    # hsv -> rgb
    i = np.floor(h*6).astype(int) % 6
    f = h*6 - np.floor(h*6)
    p = v*(1-s); q = v*(1-f*s); t = v*(1-(1-f)*s)
    out = np.zeros_like(arr)
    conds = [i==0,i==1,i==2,i==3,i==4,i==5]
    for c,(rr,gg,bb) in zip(conds,[(v,t,p),(q,v,p),(p,v,t),(p,q,v),(t,p,v),(v,p,q)]):
        out[c] = np.stack([rr,gg,bb],axis=2)[c]
    return Image.fromarray((out*255).astype(np.uint8))

loaded = [Image.open(os.path.join(BASE,'samples',s[0])).convert('RGB').resize((768,768),Image.LANCZOS) for s in SAMPLES]
seen = set()
rows = []
for n in range(1,1112):
    base_idx = (n-1) % 8
    v = (n-1)//8  # 0..138
    # deterministic unique combo per (base, v)
    shift = (v*47 + base_idx*13) % 360
    sat = 0.92 + ((v*7) % 5)*0.06      # 0.92..1.16
    bright = 0.96 + ((v*3) % 4)*0.03   # 0.96..1.05
    flip = (v % 3 == 2)
    zoom = 1.0 + ((v//3) % 4)*0.03     # slight crop variety
    img = loaded[base_idx]
    if zoom > 1.0:
        w,h = img.size; cw,ch = int(w/zoom),int(h/zoom)
        x=(w-cw)//2; y=int((h-ch)*0.35)
        img = img.crop((x,y,x+cw,y+ch)).resize((768,768),Image.LANCZOS)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = shift_hue(img, shift, sat, bright)
    path = os.path.join(BASE,'images',f'{n}.jpg')
    img.save(path, quality=88)
    digest = hashlib.md5(open(path,'rb').read()).hexdigest()
    assert digest not in seen, f'duplicate {n}'
    seen.add(digest)
    fn,char,aura,mark,pal,bg = SAMPLES[base_idx]
    # final aura colour name approx: base aura hue + shift -> name by shift sector for v>0
    aura_name = aura if v==0 else hue_name(shift)
    rarity = 'Common'
    if n <= 11: rarity='1/1'
    elif n % 111 == 0: rarity='Mythic'
    elif n % 37 == 0: rarity='Legendary'
    elif n % 13 == 0: rarity='Epic'
    elif n % 5 == 0: rarity='Rare'
    phase = 'Team' if n<=11 else 'GTD' if n<=511 else 'FCFS' if n<=911 else 'Public'
    meta = {
        'name': f'SURFENS: INK RUNNERS #{n}',
        'description': '1,111 SURFENS: INK RUNNERS. Every character you play as in the game, reborn onchain with its own aura. Free mint on Ink. Play free at surfens.fun',
        'image': f'{n}.jpg',
        'attributes': [
            {'trait_type':'Character','value':char},
            {'trait_type':'Aura','value':aura_name},
            {'trait_type':'Markings','value':mark},
            {'trait_type':'Palette','value':pal},
            {'trait_type':'Background','value':bg},
            {'trait_type':'Rarity','value':rarity},
            {'trait_type':'Phase','value':phase},
        ],
    }
    with open(os.path.join(BASE,'metadata',f'{n}.json'),'w') as f:
        json.dump(meta,f,indent=2)
    rows.append((n,char,aura_name,rarity,phase))
    if n % 200 == 0: print(n, flush=True)

with open(os.path.join(BASE,'manifest.csv'),'w') as f:
    f.write('token_id,character,aura,rarity,phase\n')
    for r in rows: f.write(','.join(map(str,r))+'\n')
print('DONE', len(rows), 'unique hashes', len(seen))
