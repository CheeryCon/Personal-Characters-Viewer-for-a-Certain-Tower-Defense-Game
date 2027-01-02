#!/usr/bin/env python3
"""Operator file WITH animated Elite 2 art for CheeryCon's Arknights wiki.
  python3 ak_live.py "Muelsyse" --layout layout.json
Needs arknights_gen.py next to it, node, and: pip install pillow numpy opencv-python-headless"""
import argparse, base64, gzip, io, json, os, re, shutil, subprocess, sys, unicodedata
import cv2, numpy as np
from PIL import Image
import arknights_gen as g

L2D = 'https://raw.githubusercontent.com/arkpedia/arkpedia-l2d-assets/main/'
SPINE = 'https://raw.githubusercontent.com/EsotericSoftware/spine-runtimes/3.8/spine-ts/build/spine-core.js'
OUT = 1800  # size of the saved background
# draws the animation in plain JavaScript: no browser and no graphics card needed
NODE = r'''
const fs=require('fs'),vm=require('vm'),J=JSON.parse(fs.readFileSync(process.argv[2]));
vm.runInThisContext(fs.readFileSync(J.spine,'utf8')+';globalThis.spine=spine;');
const TX=J.tex.map(t=>({w:t.w,h:t.h,d:fs.readFileSync(t.raw)}));
const fake={setFilters(){},setWraps(){},getImage(){return {width:TX[0].w,height:TX[0].h}},dispose(){}};
const A=new spine.TextureAtlas(fs.readFileSync(J.atlas,'utf8'),()=>fake);
const data=new spine.SkeletonBinary(new spine.AtlasAttachmentLoader(A)).readSkeletonData(new Uint8Array(fs.readFileSync(J.skel)));
const clip=new spine.SkeletonClipping();
function tri(F,N,T,X,Y,U,V,C,D,mode){
  const d=(X[1]-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(Y[1]-Y[0]);if(Math.abs(d)<1e-6)return;
  const x0=Math.max(0,Math.ceil(Math.min(...X)-.5)),x1=Math.min(N-1,Math.ceil(Math.max(...X)-.5)-1),y0=Math.max(0,Math.ceil(Math.min(...Y)-.5)),y1=Math.min(N-1,Math.ceil(Math.max(...Y)-.5)-1),e=1e-7;
  for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){
    const px=x+.5,py=y+.5,b=((px-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(py-Y[0]))/d,c=((X[1]-X[0])*(py-Y[0])-(px-X[0])*(Y[1]-Y[0]))/d,a=1-b-c;
    if(a<-e||b<-e||c<-e)continue;
    // a pixel on a shared edge belongs to one triangle only
    if(a<=e&&!own(X,Y,1,2,d)||b<=e&&!own(X,Y,2,0,d)||c<=e&&!own(X,Y,0,1,d))continue;
    let u=(a*U[0]+b*U[1]+c*U[2])*T.w-.5,v=(a*V[0]+b*V[1]+c*V[2])*T.h-.5,ui=Math.floor(u),vi=Math.floor(v),fu=u-ui,fv=v-vi;
    const X0=ui<0?0:ui>=T.w?T.w-1:ui,X1=ui+1<0?0:ui+1>=T.w?T.w-1:ui+1,Y0=vi<0?0:vi>=T.h?T.h-1:vi,Y1=vi+1<0?0:vi+1>=T.h?T.h-1:vi+1;
    const p=(Y0*T.w+X0)*4,q=(Y0*T.w+X1)*4,r=(Y1*T.w+X0)*4,s=(Y1*T.w+X1)*4,w0=(1-fu)*(1-fv),w1=fu*(1-fv),w2=(1-fu)*fv,w3=fu*fv,o=(y*N+x)*4,t=[0,0,0,0];
    for(let k=0;k<4;k++)t[k]=(T.d[p+k]*w0+T.d[q+k]*w1+T.d[r+k]*w2+T.d[s+k]*w3)/255;
    const al=t[3]*C[3];
    for(let k=0;k<3;k++){const z=D?(t[3]-t[k])*D[k]*C[3]+t[k]*C[k]:t[k]*C[k];
      F[o+k]=mode===1?F[o+k]+z:mode===2?z*F[o+k]+F[o+k]*(1-al):mode===3?z+F[o+k]*(1-z):z+F[o+k]*(1-al);}
    F[o+3]=mode===1?Math.min(1,F[o+3]+al*(J.addAlpha||0)):mode===2?F[o+3]:al+F[o+3]*(1-al);
  }}
function own(X,Y,i,j,d){let dx=X[j]-X[i],dy=Y[j]-Y[i];if(d<0){dx=-dx;dy=-dy;}return dy>0||dy===0&&dx<0;}
function geo(F,N,map,T,V,UV,tr,C,D,mode){const [x0,yt,u]=map;for(let i=0;i<tr.length;i+=3){const a=tr[i],b=tr[i+1],c=tr[i+2];
  tri(F,N,T,[a,b,c].map(n=>(V[n*2]-x0)*u),[a,b,c].map(n=>(yt-V[n*2+1])*u),[a,b,c].map(n=>UV[n*2]),[a,b,c].map(n=>UV[n*2+1]),C,D,mode);}}
function pose(a,t){const sk=new spine.Skeleton(data);sk.setToSetupPose();if(a){const st=new spine.AnimationState(new spine.AnimationStateData(data));st.setAnimation(0,a,true);let q=t;do{const d=Math.min(q,.05);st.update(d);st.apply(sk);q-=d;}while(q>1e-6);}sk.updateWorldTransform();return sk;}
function draw(F,N,map,sk){
  for(const s of sk.drawOrder){const at=s.getAttachment();if(!s.bone.active||!at){clip.clipEndWithSlot(s);continue;}
    let V=[],UV,tr;
    if(at instanceof spine.RegionAttachment){at.computeWorldVertices(s.bone,V,0,2);UV=at.uvs;tr=[0,1,2,2,3,0];}
    else if(at instanceof spine.MeshAttachment){V=new Array(at.worldVerticesLength);at.computeWorldVertices(s,0,at.worldVerticesLength,V,0,2);UV=at.uvs;tr=at.triangles;}
    else if(at instanceof spine.ClippingAttachment){clip.clipStart(s,at);continue;}
    else{clip.clipEndWithSlot(s);continue;}
    const k=sk.color,c=s.color,m=at.color,al=k.a*c.a*m.a,C=[k.r*c.r*m.r*al,k.g*c.g*m.g*al,k.b*c.b*m.b*al,al],D=s.darkColor?[s.darkColor.r,s.darkColor.g,s.darkColor.b]:null;
    if(al>0){if(clip.isClipping()){clip.clipTriangles(V,V.length,tr,tr.length,UV,new spine.Color(1,1,1,1),new spine.Color(0,0,0,1),false);const q=clip.clippedVertices,n=q.length/8;V=[];UV=[];for(let i=0;i<n;i++){V.push(q[i*8],q[i*8+1]);UV.push(q[i*8+6],q[i*8+7]);}tr=clip.clippedTriangles;}
      geo(F,N,map,TX[0],V,UV,tr,C,D,s.data.blendMode);}
    clip.clipEndWithSlot(s);}
  clip.clipEnd();}
for(const job of J.jobs){const N=job.N,F=new Float32Array(N*N*4);
  if(job.layers)for(const l of job.layers)geo(F,N,job.map,TX[l.tex],l.vertices,l.uvs,l.triangles,l.color,null,l.blend==='add'?1:0);
  else draw(F,N,job.map,pose(job.a,job.t));
  const B=Buffer.alloc(N*N*4);for(let i=0;i<B.length;i++)B[i]=Math.max(0,Math.min(255,Math.round(F[i]*255)));fs.writeFileSync(job.out,B);}
console.log(JSON.stringify({anims:data.animations.map(a=>[a.name,a.duration]),box:[data.x,data.y,data.width,data.height]}));
'''

def sheet(pages, atlas):
    """one picture for every page, with pieces turned 180 or 270 degrees put back, as the wiki's player needs"""
    W = max(sum(p.width for p in pages), 1); H = max(p.height for p in pages)
    if W > 4096: sys.exit('STOP: the animation pictures are too wide to join. Tell me; the other Claude has to do this one.')
    big = Image.new('RGBA', (W, H)); at = []; x = 0; n = -1; head = None; moved = []
    for l in atlas.replace('\r', '').strip('\n').split('\n'):
        if re.match(r'\S+\.(png|webp)$', l):
            n += 1; x = sum(p.width for p in pages[:n]); big.paste(pages[n], (x, 0)); skip = bool(at); head = 5
            while at and not at[-1].strip(): at.pop()
            if not skip: at.append('page.png')
            continue
        if head and re.match(r'(size|format|filter|repeat):', l):
            if not skip: at.append(l)
            continue
        if not l.strip(): continue
        m = re.match(r'  xy: (\d+), ?(\d+)', l)
        at.append(f'  xy: {int(m[1]) + x}, {m[2]}' if m else l)
    for i, l in enumerate(at):
        m = re.match(r'  rotate: (180|270)', l)
        if m:
            a, b = map(int, re.findall(r'\d+', at[i + 1])); w, h = map(int, re.findall(r'\d+', at[i + 2])); w, h = (w, h) if m[1] == '180' else (h, w)
            moved.append((i, m[1], big.crop((a, b, a + w, b + h)).transpose(Image.ROTATE_180)))
    def pack(x0, y0, right, limit):
        x, y, row, pos = x0, y0, 0, []
        for i, r, c in sorted(moved, key=lambda q: -q[2].height):
            if x + c.width + 2 > right: x = x0; y += row + 4; row = 0
            if x + c.width + 2 > right: return None
            pos.append((i, r, c, x, y)); x += c.width + 4; row = max(row, c.height)
        return (pos, (y + row + 5) // 4 * 4) if y + row + 2 <= limit else None
    if moved:
        k = pack(2, H + 2, W, 4096); W2, H2 = W, None
        if k: H2 = k[1]
        else:
            k = pack(W + 2, 2, 4096, 4096)
            if not k: sys.exit('STOP: the animation pictures do not fit one 4096 sheet. Tell me; the other Claude has to do this one.')
            W2, H2 = 4096, max(H, k[1])
        s = Image.new('RGBA', (W2, H2)); s.paste(big, (0, 0)); big = s
        for i, r, c, x, y in k[0]: big.paste(c, (x, y)); at[i] = '  rotate: ' + ('false' if r == '180' else 'true'); at[i + 1] = f'  xy: {x}, {y}'
    at = [f'size: {big.width},{big.height}' if l.startswith('size:') else l for l in at]
    return big, '\n'.join(at) + '\n'

class Player:
    def __init__(s, key, d='live_work'):
        os.makedirs(d, exist_ok=True); s.d = d; m = json.loads(g.fetch(L2D + 'manifest.json'))['models']
        if key not in m: sys.exit(f'STOP: the game files have no animated Elite 2 art for {key[:-2]}. Use the normal prompt for this operator.')
        b = os.path.dirname(m[key]) + '/'; m = s.m = json.loads(g.fetch(L2D + m[key])); load = lambda f: g.fetch(L2D + b + f)
        if m['skeleton'].get('format') != 'binary': sys.exit('STOP: this animation is stored in a format my wiki cannot play. Use the normal prompt for this operator, and tell me.')
        im = lambda f: Image.open(io.BytesIO(load(f))).convert('RGBA'); s.p = lambda f: os.path.join(d, f)
        s.sheet, s.atlas = sheet([im(t['file']) for t in m['textures']], load(m['atlas']['file']).decode()); s.skel = load(m['skeleton']['file'])
        open(s.p('skel'), 'wb').write(s.skel); open(s.p('atlas'), 'w').write(s.atlas); open(s.p('spine.js'), 'wb').write(g.fetch(SPINE)); open(s.p('draw.js'), 'w').write(NODE)
        s.tex = []; s.add(np.asarray(s.sheet)); s.behind = []; s.front = 0
        L = json.loads(load(m['layers']['file'])) if m.get('layers') else {}; seen = False; ids = {}
        tx = L.get('textures', []) + L.get('effectTextures', [])
        for e in L.get('draw', []):
            if 'part' in e: seen = True
            v = e.get('layer') or e.get('effect')
            if not v or v.get('only') or v['blend'] not in ('alpha', 'add') or 'effect' in e and v['blend'] == 'add': continue
            if seen: s.front += 'layer' in e and v['blend'] == 'alpha'; continue
            V = np.array(v['vertices'], float).reshape(-1, 2); c = np.array((v.get('color') or [1, 1, 1, 1])[:4], float); st = [1, 1, 0, 0]
            fr = ((v.get('animation') or {}).get('frames') or [None])[0]  # time, matrix (4), place (2), colour (4), shown, picture scale and shift (x, x, y, y)
            if fr:
                V = V @ np.array([[fr[1], fr[3]], [fr[2], fr[4]]]) + fr[5:7]; c = np.array(fr[7:11], float); st = [fr[12], fr[14], fr[13], fr[15]] if len(fr) >= 16 else st
            w = v.get('follow')
            if w: p = w['parent']; V = V @ np.array([[p[0], p[2]], [p[1], p[3]]]) + w['position']
            uv = np.array(v['uvs'], float).reshape(-1, 2)
            if 'effect' in e:  # one cell of a picture, counted from the bottom
                a = (v.get('shader') or {}).get('main', {}).get('st', [1, 1, 0, 0]); uv = np.c_[uv[:, 0] * a[0] + a[2], 1 - ((1 - uv[:, 1]) * a[1] + a[3])]
            elif fr: uv = np.c_[uv[:, 0] * st[0] + st[2], 1 - ((1 - uv[:, 1]) * st[1] + st[3])]
            if v.get('colors'):
                q = np.array(v['colors'], float); q = q.reshape(len(V), -1)
                if q.shape[1] == 4: c = c * q.mean(0) / (255 if q.max() > 2 else 1)
            c = c.clip(0, 1)
            if v['texture'] is None or c[3] < .05 or fr and len(fr) > 11 and not fr[11] or max(uv.max(), -uv.min()) > 2: continue
            if v['texture'] not in ids:
                a = np.asarray(im(tx[v['texture']]['file'])).astype(np.float32); a = np.dstack([a[:, :, :3] * a[:, :, 3:] / 255, a[:, :, 3]]); ids[v['texture']] = s.add(a.round().astype('uint8'))
            s.behind.append(dict(tex=ids[v['texture']], vertices=V.ravel().tolist(), uvs=uv.ravel().tolist(), triangles=v['triangles'], blend=v['blend'], color=[c[0] * c[3], c[1] * c[3], c[2] * c[3], c[3]], sure='layer' in e, name=v['name']))
    def add(s, a):
        f = s.p(f'tex{len(s.tex)}.raw'); open(f, 'wb').write(a.tobytes()); s.tex.append(dict(raw=f, w=a.shape[1], h=a.shape[0])); return len(s.tex) - 1
    def run(s, jobs):
        """jobs: (animation, time) or 'scenery' plus x0, ytop, span, N -> premultiplied float pictures"""
        J = []
        for i, (what, x0, yt, sp, N) in enumerate(jobs):
            j = dict(map=[x0, yt, N / sp], N=N, out=s.p(f'o{i}.raw')); j.update(dict(layers=s.behind) if what == 'scenery' else dict(layers=what) if isinstance(what, list) else dict(a=what[0], t=what[1])); J.append(j)
        json.dump(dict(spine=s.p('spine.js'), atlas=s.p('atlas'), skel=s.p('skel'), tex=s.tex, jobs=J), open(s.p('jobs.json'), 'w'))
        r = subprocess.run(['node', s.p('draw.js'), s.p('jobs.json')], capture_output=True, text=True, timeout=900)
        if r.returncode: sys.exit('STOP: the animation could not be drawn. Tell me this.\n' + r.stderr[-600:])
        s.info = json.loads(r.stdout); return [np.fromfile(j['out'], 'uint8').reshape(j['N'], j['N'], 4).astype(np.float32) for j in J]

over = lambda p, c=(128, 128, 128): (p[:, :, :3] + np.array(c, np.float32) * (1 - p[:, :, 3:] / 255)).clip(0, 255).astype('uint8')
on = lambda top, low: top + low * (1 - top[:, :, 3:] / 255)
size = lambda p, n: cv2.resize(p, (n, n), interpolation=cv2.INTER_AREA if p.shape[0] > n else cv2.INTER_CUBIC).clip(0, 255)
def fit(pl, S):
    """finds the size and place where the animation lies exactly on the still art"""
    N = S.shape[0]; b = pl.m['bounds']; sp = max(b['width'], b['height']) * 1.15; x0 = b['x'] + b['width'] / 2 - sp / 2; yt = b['y'] + b['height'] / 2 + sp / 2; M = 2048
    d = cv2.SIFT_create(20000); gray = lambda p: cv2.cvtColor(over(p), cv2.COLOR_RGB2GRAY); k2, f2 = d.detectAndCompute(gray(S), (S[:, :, 3] > 200).astype('uint8') * 255)
    D = pl.m['animations'].get('Idle', 4); poses = [('', 0)] + [('Idle', round(D * i / 8, 2)) for i in range(8)]; best = None
    for q, p in zip(poses, pl.run([(q, x0, yt, sp, M) for q in poses])):
        k1, f1 = d.detectAndCompute(gray(p), (p[:, :, 3] > 200).astype('uint8') * 255)
        if f1 is None or len(k1) < 50: continue
        m = [a for a, c in (z for z in cv2.BFMatcher().knnMatch(f1, f2, k=2) if len(z) == 2) if a.distance < .7 * c.distance]
        if len(m) < 30: continue
        X = np.float64([k1[a.queryIdx].pt for a in m]); Y = np.float64([k2[a.trainIdx].pt for a in m]); R, _ = cv2.estimateAffinePartial2D(X, Y, ransacReprojThreshold=4, maxIters=20000, confidence=.999)
        if R is None: continue
        ok = np.linalg.norm(X @ R[:, :2].T + R[:, 2] - Y, axis=1) < 20; x, y = X[ok], Y[ok]; w = np.ones(len(x))
        for _ in range(40):
            A, B = (x * w[:, None]).sum(0) / w.sum(), (y * w[:, None]).sum(0) / w.sum(); k = ((x - A) * (y - B) * w[:, None]).sum() / (((x - A) ** 2) * w[:, None]).sum(); t = B - k * A; e = np.linalg.norm(x * k + t - y, axis=1); w = 1 / (1 + (e / 2) ** 2)
        n = int((e < 3).sum())
        if not best or n > best[0]: best = (n, q, k, t, len(m))
    if not best or best[0] < 150: sys.exit(f'STOP: the animation does not match the still art well enough ({best[0] if best else 0} points). Do not guess the place. Tell me; the other Claude has to do this one.')
    n, q, k, t, m = best; u = k * M / sp; return dict(u=round(float(u), 5), x0=round(float(x0 - t[0] / u), 3), ytop=round(float(yt + t[1] / u), 3), N=N), q, n, m
def choose(pl, S, P, q):
    """keeps only the scenery pieces that agree with the still art where the operator isn't in the way"""
    M = 400; s, p = size(S, M), size(P, M); look = (cv2.erode((s[:, :, 3] > 250).astype('uint8'), np.ones((3, 3))) > 0) & (cv2.dilate((p[:, :, 3] > 30).astype('uint8'), np.ones((9, 9))) == 0); sp = q['N'] / q['u']
    def score(G): a = G[:, :, 3] / 255; d = np.abs(G - s)[:, :, :3].max(2).clip(0, 90); return float((d * a + 55 * (1 - a))[look].mean()) if look.any() else 55.
    keep = list(pl.behind); best = score(pl.run([(keep, q['x0'], q['ytop'], sp, M)])[0]) if keep else 55.
    for _ in range(3):
        if not keep: break
        tries = [keep[:i] + keep[i + 1:] for i in range(len(keep))]; sc = [score(G) for G in pl.run([(z, q['x0'], q['ytop'], sp, M) for z in tries])]; drop = False
        for i in sorted(range(len(sc)), key=lambda i: sc[i]):
            if sc[i] < best - .05:
                z = [k for k in keep if k is not pl_keep[i]] if drop else tries[i]
                if not drop: pl_keep = list(keep)
                v = score(pl.run([(z, q['x0'], q['ytop'], sp, M)])[0]) if z else 55.
                if v < best - .05: keep, best, drop = z, v, True
        if not drop: break
    return keep, best
def soft(p, known):
    """fills the unknown part smoothly from what is around it"""
    n = 512; k = cv2.erode(cv2.resize((known * 255).astype('uint8'), (n, n), interpolation=cv2.INTER_AREA), np.ones((3, 3))) > 250; im = size(p, n); w = k.astype(np.float32); im = im * w[:, :, None]; lev = [(im, w)]
    while lev[-1][1].shape[0] > 2: lev.append((cv2.pyrDown(lev[-1][0]), cv2.pyrDown(lev[-1][1])))
    f = lev[-1][0] / np.maximum(lev[-1][1], 1e-6)[:, :, None]
    for a, b in reversed(lev[:-1]): f = cv2.pyrUp(f, dstsize=(b.shape[1], b.shape[0])); z = (b * 6).clip(0, 1)[:, :, None]; f = a / np.maximum(b, 1e-6)[:, :, None] * z + f * (1 - z)
    return cv2.resize(f, p.shape[1::-1], interpolation=cv2.INTER_CUBIC).clip(0, 255)
def background(pl, S, q, pose):
    """everything the animation does not draw: the still art where it is free, the game's own scenery behind the operator"""
    N = S.shape[0]; sp = N / q['u']; P = pl.run([(pose, q['x0'], q['ytop'], sp, N)])[0]; pl.behind, err = choose(pl, S, P, q); G = pl.run([('scenery', q['x0'], q['ytop'], sp, N)])[0]
    E = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k | 1, k | 1)); blur = lambda m, s: cv2.GaussianBlur(np.asarray(m).astype(np.float32), (0, 0), s)
    a = P[:, :, 3] / 255; near = cv2.dilate((a > .5).astype('uint8'), E(N // 75)) > 0; tight = cv2.dilate((a > .5).astype('uint8'), E(9)) > 0
    free = ((S - P) / np.maximum(1 - a, .4)[:, :, None]).clip(0, 255); free[:, :, :3] = np.minimum(free[:, :, :3], free[:, :, 3:])  # soft light of the animation taken off
    has = cv2.erode((G[:, :, 3] > 250).astype('uint8'), E(5)) > 0
    far = (~near) & has & (S[:, :, 3] > 250); same = np.abs(S - G)[:, :, :3].max(2)
    good = far.sum() > N * N * .004 and np.median(same[far]) < 40 if len(pl.behind) else False
    if good:  # light that the scenery alone doesn't have: taken from the still art around the operator, so no edge shows
        k = has & ~cv2.dilate((a > .02).astype('uint8'), E(7)).astype(bool) & (S[:, :, 3] > 250); d = soft(np.where(k[:, :, None], (free - G).clip(-70, 70) + 128, 0).astype(np.float32), k) - 128
        G = G.copy(); G[:, :, :3] = (G[:, :, :3] + d[:, :, :3] * (G[:, :, 3:] / 255)).clip(0, 255)
    use = (has if good else np.zeros((N, N), bool)) & near & (tight | (same > 24)); hole = tight & ~use
    out = np.where(use[:, :, None], G, free)
    f = soft(out, ~hole)  # what neither shows
    w = blur(cv2.dilate(hole.astype('uint8'), E(5)), 2)[:, :, None].clip(0, 1); out = np.where(hole[:, :, None], f, out * (1 - w) + f * w)
    edge = blur(use, 1.5)[:, :, None]; out = np.where((~hole)[:, :, None], out if not good else np.where(has[:, :, None], G * edge + free * (1 - edge), out), out)
    # the still art's own soft shadow next to parts that move away
    sa = S[:, :, 3] / 255; dark = (sa < .8) & (sa > .01) & (S[:, :, :3].max(2) < np.maximum(sa * 255 * .28, 8)); own = cv2.morphologyEx(((sa > .9) & ~near).astype('uint8'), cv2.MORPH_OPEN, E(7)); dist = lambda m: cv2.distanceTransform((~m).astype('uint8'), cv2.DIST_L2, 5)
    da = dist(a > .5); out[dark & (da < N * .024) & (da < dist(own > 0) + 4) & ~(has if good else np.zeros_like(has))] = 0
    lim = S[:, :, 3:] / 255 if not good else np.maximum(S[:, :, 3:], G[:, :, 3:]) / 255
    out = out.clip(0, 255); out[:, :, :3] = np.minimum(out[:, :, :3], out[:, :, 3:]); out[:, :, 3] = np.where(lim[:, :, 0] < .02, 0, out[:, :, 3]); out[:, :, :3] = np.minimum(out[:, :, :3], out[:, :, 3:])
    A = on(P, out); d = np.abs(A - S)[:, :, :3].max(2); seen = S[:, :, 3] > 128
    return out, dict(scenery=[b['name'] for b in pl.behind] if good else [], guessed=round(float((hole & seen).sum() / seen.sum() * 100), 1), different=round(float((d[seen] > 45).mean() * 100), 1))

def live(key, art):
    """-> the wiki's animation fields, and a preview picture"""
    im = Image.open(io.BytesIO(base64.b64decode(art.split(',')[1]))).convert('RGBA')
    if im.width != im.height: sys.exit('STOP: the still art is not square. Tell me; the other Claude has to do this one.')
    S = np.asarray(im).astype(np.float32); S = np.dstack([S[:, :, :3] * S[:, :, 3:] / 255, S[:, :, 3]]); pl = Player(key); q, pose, n, m = fit(pl, S); bg, rep = background(pl, S, q, pose)
    print(f"animation placed on the still art: {n} of {m} points within 3 pixels"); uri = lambda t, b: f'data:{t};base64,' + base64.b64encode(b).decode(); gz = lambda b: uri('application/gzip', gzip.compress(b, 9, mtime=0))
    def webp(i, z): b = io.BytesIO(); i.save(b, 'WEBP', quality=z, method=6, exact=True, alpha_quality=100); return uri('image/webp', b.getvalue())
    small = size(bg, OUT).round().astype('uint8'); o = dict(skel=gz(pl.skel), atlas=gz(pl.atlas.encode()), tex=webp(pl.sheet, 90), bg=webp(Image.fromarray(small), 90), **q)
    A = pl.m['animations']; sp = q['N'] / q['u']; T = [('Idle', 0), ('Idle', A.get('Idle', 4) * .5)] + [(a, A[a] * f) for a in ('Interact', 'Special') if a in A for f in (.3, .6)]
    tiles = [('still art', size(S, 640)), ('background only', size(bg, 640))] + [(f'{a} {t:.1f}s', on(f, size(bg, 640))) for (a, t), f in zip(T, pl.run([(z, q['x0'], q['ytop'], sp, 640) for z in T]))]
    pics = [cv2.putText(over(p, (70, 74, 90)).copy(), t, (10, 28), 0, .8, (255, 255, 255), 2) for t, p in tiles]
    while len(pics) % 4: pics.append(np.zeros_like(pics[0]))
    Image.fromarray(np.vstack([np.hstack(pics[i:i + 4]) for i in range(0, len(pics), 4)])).resize((1600, 400 * (len(pics) // 4))).save('live-preview.jpg', quality=85); print('saved live-preview.jpg')
    for a in ('Idle', 'Interact', 'Special'):
        if a not in A: g.warn(f'no {a} animation in the game files')
    print('background:', rep)
    if not rep['scenery']: g.warn('the game scenery could not be used, so the part behind the operator is filled in softly')
    if pl.front: g.warn(f'{pl.front} piece(s) of scenery that the game draws in front of the operator are behind in the wiki, or cut off at the edge')
    if rep['guessed'] > 12: g.warn(f"{rep['guessed']}% of the picture behind the operator is a soft fill; it can show when they move")
    if rep['different'] > 12: g.warn(f"the animation differs from the still art in {rep['different']}% of the picture; look at live-preview.jpg carefully and tell me what is different")
    return o
if __name__ == '__main__':
    if not shutil.which('node'): sys.exit('STOP: node is not here, so the animation cannot be drawn. Tell me this.')
    a = argparse.ArgumentParser(); a.add_argument('name'); a.add_argument('--layout'); a.add_argument('--replace', action='store_true'); a.add_argument('--out'); a = a.parse_args(); k = g.find(a.name)
    got = g.already([k])
    if got and not a.replace: sys.exit('STOP, ask me first. Already in my wiki: ' + '; '.join(got) + '. Run again with --replace only if I say yes.')
    Player(k + '#2'); o = g.operator(a.name, g.load_layout(a.layout)); o['live2'] = live(k + '#2', o['art2'])
    g.save([o], a.out or f"arknights-wiki-data_{re.sub(r'[^A-Za-z0-9]+', '-', unicodedata.normalize('NFKD', o['name']).encode('ascii', 'ignore').decode()).strip('-')}-animated.json"); g.chibi_zip([o]); g.report()
