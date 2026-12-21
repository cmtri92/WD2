"""Render semi-realistic, lit 3D-style portrait busts of the 10 fictional leaders (RGBA PNG)."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'build') + '/'
SRC = os.path.join(ROOT, 'src') + '/'
os.makedirs(OUT, exist_ok=True)
import numpy as np, cv2, io, base64, json
from PIL import Image

Wp, Hp = 560, 616          # render size (downsampled 2x+ later)
OUTW, OUTH = 128, 141
s = float(Wp)
yy, xx = np.mgrid[0:Hp, 0:Wp].astype(np.float32)
X, Y = xx/s, yy/s

def G(x0, y0, sx, sy, a): return a*np.exp(-(((X-x0)/sx)**2+((Y-y0)/sy)**2)/2)
def ell(x0, y0, rx, ry): return ((X-x0)/rx)**2+((Y-y0)/ry)**2
def sm(e0, e1, x): t = np.clip((x-e0)/(e1-e0), 0, 1); return t*t*(3-2*t)
def noise(base, seed, aniso=(1, 1)):
    r = np.random.default_rng(seed); g = r.random((int(Hp/base/aniso[1])+3, int(Wp/base/aniso[0])+3)).astype(np.float32)
    return cv2.resize(g, (int(Wp*(g.shape[1])/(g.shape[1]-3)), int(Hp*(g.shape[0])/(g.shape[0]-3))), interpolation=cv2.INTER_CUBIC)[:Hp, :Wp]
def C(h): h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], np.float32)/255

L = np.array([-0.5, -0.55, 0.78]); L /= np.linalg.norm(L)
V = np.array([0, 0, 1.0]); Hh = (L+V); Hh /= np.linalg.norm(Hh)

def shade(Hmap, base, amb=0.38, dif=0.8, spec=0.0, shin=20, k=1.0):
    gy, gx = np.gradient(Hmap*k, 1/s)
    n = np.dstack([-gx, -gy, np.ones_like(Hmap)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    d = np.clip(n@L, 0, 1); sp = np.clip(n@Hh, 0, 1)**shin*spec
    col = base*(amb+dif*d)[..., None] + sp[..., None]
    return col, d

def portrait(cfg, seed):
    r = np.random.default_rng(seed)
    fem = cfg.get('fem', False)
    hx, hy = 0.5, 0.40
    jaw = cfg.get('jaw', 1.0)
    rx0 = 0.158 if not fem else 0.148
    # jaw narrowing
    t = np.clip((Y-0.40)/0.2, 0, 1)
    rxy = rx0*(1-(0.30 if fem else 0.22)*t**1.4*(2-jaw))
    head_q = ((X-hx)/rxy)**2+((Y-hy)/0.205)**2
    head = head_q < 1
    Hh_ = np.where(head, 0.17*np.sqrt(np.clip(1-head_q, 0, 1)), 0)
    feats = (G(hx-.06, .352, .045, .011, .012)+G(hx+.06, .352, .045, .011, .012)
      + G(hx-.062, .388, .028, .016, -.02)+G(hx+.062, .388, .028, .016, -.02)
      + G(hx, .415, .011, .04, .02)+G(hx, .452, .017, .013, .024)+G(hx-.02, .458, .011, .009, .009)+G(hx+.02, .458, .011, .009, .009)
      + G(hx-.1, .438, .04, .034, .012)+G(hx+.1, .438, .04, .034, .012)
      + G(hx, .497, .03, .007, .007)+G(hx, .517, .026, .008, .009)+G(hx, .507, .032, .0025, -.007)
      + G(hx, .565, .034, .02, .011)+G(hx, .335, .09, .03, .006))
    Hh_ = Hh_ + np.where(head, feats, 0)
    ears = ((ell(hx-.162, .405, .022, .042) < 1) | (ell(hx+.162, .405, .022, .042) < 1)) & ~head
    Hear = np.where(ears, 0.05, 0)
    neckw = 0.078 if not fem else 0.064
    neck = (np.abs(X-hx) < neckw) & (Y > .5) & (Y < .78)
    Hneck = np.where(neck, 0.07*np.sqrt(np.clip(1-((X-hx)/neckw)**2, 0, 1)), 0)
    dx = np.abs(X-hx); shw = .40 if not fem else .34
    ytop = .615 + 0.55*np.clip(dx-.06, 0, None)**1.5 + 0.9*np.clip(dx-shw*.8, 0, None)**2
    torso = (Y > ytop) & (dx < shw+.08*np.clip((Y-.7)/.3, 0, 1))
    Htor = np.where(torso, 0.2*np.sqrt(np.clip(1-(dx/(shw+.1))**2, 0, 1))+0.05*sm(ytop, ytop+.06, Y), 0) + np.where(torso, (noise(40, seed+1)-.5)*0.012, 0)

    skin = C(cfg['skin'])
    # ---- skin
    Hskin = np.maximum.reduce([Hh_, Hear, Hneck])
    skincol, sd = shade(Hskin, skin, amb=.42, dif=.75, spec=.16, shin=14)
    skincol *= (1-0.12*(1-sd))[..., None]*np.array([1.0, .93, .88]) + 0.12*(1-sd)[..., None]*np.array([1.0, .93, .88])
    blush = (G(hx-.1, .45, .035, .025, 1)+G(hx+.1, .45, .035, .025, 1))[..., None]
    skincol = skincol*(1-blush*.12) + skincol*np.array([1.08, .86, .82])*blush*.12
    skincol *= (0.96+0.08*noise(1.5, seed+2))[..., None]
    ao = (G(hx-.062, .385, .03, .02, 1)+G(hx+.062, .385, .03, .02, 1))*0.22 + G(hx, .475, .03, .008, 1)*0.25 + G(hx, .535, .03, .01, 1)*0.12
    skincol *= (1-ao)[..., None]
    lum = skincol.mean(2, keepdims=True); skincol = skincol*0.85+lum*0.15
    # neck shadow under jaw
    neckshadow = sm(.04, 0, np.abs(Y-(.55+.06*(1-((X-hx)/.1)**2))))*neck*~head
    skincol *= (1-neckshadow*.45)[..., None]
    img = np.zeros((Hp, Wp, 3), np.float32); a = np.zeros((Hp, Wp), np.float32)
    # ---- torso (clothing)
    cloth = C(cfg['cloth'])
    clo, cd = shade(Htor, cloth, amb=.35, dif=.75, spec=.05, shin=8)
    clo *= (0.97+0.06*noise(6, seed+3))[..., None]
    img = np.where(torso[..., None], clo, img); a = np.maximum(a, torso)
    style = cfg['outfit']
    if style == 'suit':
        v = (Y > .62) & (np.abs(X-hx) < (Y-.6)*0.42) & torso
        img = np.where(v[..., None], shade(Htor, C('#f1f1ef'), .55, .5)[0], img)
        tie = (np.abs(X-hx) < .018+(Y-.64)*.05) & (Y > .64) & v
        tcol = C(cfg.get('tie', '#a5232a'))*(0.8+0.25*sm(.62, 1, Y))[..., None]
        tcol = tcol*(1-0.12*((((X-hx)*60+Y*40) % 2) > 1))[..., None]
        img = np.where(tie[..., None], tcol, img)
        lap = torso & (np.abs(np.abs(X-hx)-(Y-.6)*0.42) < .02) & (Y > .64)
        img = np.where(lap[..., None], img*0.62, img)
        if fem:
            img = np.where(tie[..., None], shade(Htor, C('#f1f1ef'), .55, .5)[0], img)
            pearls = np.zeros_like(a, bool)
            for k in np.linspace(-1, 1, 11):
                px, py = hx+k*.07, .66+(1-k*k)*.03
                pearls |= ell(px, py, .008, .008) < 1
            pc, _ = shade(np.where(pearls, .01*np.sqrt(np.clip(1-np.minimum.reduce([ell(hx+k*.07, .66+(1-k*k)*.03, .008, .008) for k in np.linspace(-1, 1, 11)]), 0, 1)), 0), C('#f4efe6'), .5, .6, .6, 30)
            img = np.where(pearls[..., None], pc, img)
    else:  # military
        coll = torso & (Y < .72) & (np.abs(X-hx) < .13) & (np.abs(X-hx) > (Y-.62)*0.6)
        img = np.where(coll[..., None], img*0.78, img)
        v = (Y > .62) & (np.abs(X-hx) < (Y-.62)*0.6) & (Y < .78) & torso
        img = np.where(v[..., None], shade(Htor, C(cfg.get('shirt', '#d8d2c0')), .5, .5)[0], img)
        tie = (np.abs(X-hx) < .012+(Y-.64)*.03) & (Y > .645) & v
        img = np.where(tie[..., None], C('#2a2a26')*(0.7+0.3*sm(.62, .8, Y))[..., None], img)
        # epaulettes
        for sgn in (-1, 1):
            ep = (ell(hx+sgn*.3, .74, .085, .022) < 1) & torso
            ec, _ = shade(np.where(ep, .012*np.sqrt(np.clip(1-ell(hx+sgn*.3, .74, .085, .022), 0, 1)), 0), C('#d9b13a'), .45, .7, .5, 25)
            img = np.where(ep[..., None], ec, img)
        # medal ribbons
        cols = ['#c0392b', '#2f6fd6', '#e0b51e', '#3c9e47', '#ffffff', '#8e44ad', '#d35400', '#16a085']
        rr = np.random.default_rng(seed+9)
        for row in range(cfg.get('medals', 2)):
            for k in range(3):
                x0 = hx-.2+k*.034; y0 = .82+row*.022
                m = (np.abs(X-x0) < .016) & (np.abs(Y-y0) < .0085)
                c1, c2 = C(cols[rr.integers(len(cols))]), C(cols[rr.integers(len(cols))])
                stripe = (np.abs(X-x0) < .005)[..., None]
                img = np.where(m[..., None], np.where(stripe, c2, c1)*0.92, img)
        # buttons
        for k in range(2):
            b = ell(hx+.035, .83+k*.07, .009, .009) < 1
            img = np.where(b[..., None] & torso[..., None], C('#d9b13a')*0.9, img)
        if cfg.get('badge'):
            b = ell(hx+.2, .83, .02, .025) < 1
            img = np.where(b[..., None], C('#d9b13a'), img)
    # ---- skin on top of clothes
    skinmask = head | ears | (neck & ~((Y > .62) & torso & (np.abs(X-hx) > (Y-.6)*0.42*(0 if style == 'suit' else 1.43))))
    skinmask = head | ears | (neck & (Y < .66+((style == 'suit')*0.0)))
    img = np.where(skinmask[..., None], skincol, img); a = np.maximum(a, skinmask)
    # ---- lips
    lips = ((G(hx, .497, .028, .006, 1)+G(hx, .516, .024, .007, 1)) > .45) & head
    lipc = C(cfg.get('lip', '#a5574d' if fem else '#9c6455'))
    img = np.where(lips[..., None], img*0.55+shade(Hskin, lipc, .45, .7, .35, 18)[0]*0.45, img)
    mouth = (np.abs(Y-.507-0.004*((X-hx)/.03)**2) < .0022) & (np.abs(X-hx) < .028)
    img = np.where(mouth[..., None], img*0.45, img)
    # nostrils
    for sgn in (-1, 1):
        nm = ell(hx+sgn*.012, .464, .006, .0035) < 1
        img = np.where(nm[..., None], img*0.45, img)
    # nasolabial folds
    for sgn in (-1, 1):
        f = np.exp(-((X-(hx+sgn*(.032+(Y-.46)*.4)))/.004)**2)*((Y > .465) & (Y < .515))*head
        img *= (1-f*.18)[..., None]
    # ---- eyes
    for sgn in (-1, 1):
        ex = hx+sgn*.062; ey = .389
        scl = ell(ex, ey, .021, .0085) < 1
        img = np.where(scl[..., None], C('#e6e1da')*(0.75+0.2*sm(ey+.01, ey-.01, Y))[..., None], img)
        iris = (ell(ex+sgn*.002, ey, .0085, .0085) < 1) & scl
        img = np.where(iris[..., None], C(cfg.get('eye', '#4a3222'))*(0.7+0.5*np.clip(1-ell(ex, ey-.002, .0085, .0085), 0, 1))[..., None], img)
        pup = (ell(ex+sgn*.002, ey, .0038, .0038) < 1)
        img = np.where(pup[..., None], np.array([.05, .05, .05]), img)
        hl = ell(ex-.003+sgn*.002, ey-.003, .0022, .0022) < 1
        img = np.where(hl[..., None], np.array([.95, .95, .95]), img)
        lid = (np.abs(Y-(ey-.0085+.006*((X-ex)/.021)**2)) < (0.0026 if fem else .0018)) & (np.abs(X-ex) < .023)
        img = np.where(lid[..., None], img*0.25, img)
        crease = (np.abs(Y-(ey-.016+.006*((X-ex)/.024)**2)) < .0015) & (np.abs(X-ex) < .022)
        img = np.where(crease[..., None], img*0.8, img)
        if cfg.get('age', 0) > 0:
            bag = (np.abs(Y-(ey+.016-.004*((X-ex)/.02)**2)) < .0015) & (np.abs(X-ex) < .018)
            img = np.where(bag[..., None], img*0.88, img)
        # brows
        bcol = C(cfg.get('brow', cfg['hair']))
        bw = (np.abs(Y-(.363-.006*(1-((X-ex-sgn*.006)/.03)**2)+sgn*0*(X-ex))) < (0.0038 if not fem else .0026)) & (np.abs(X-ex-sgn*.004) < .03)
        bn = noise(1, seed+20+sgn)
        img = np.where((bw & (bn > .3))[..., None], img*0.35+bcol*0.65, img)
    # forehead wrinkles for age
    if cfg.get('age', 0) > 1:
        for k in range(2):
            w = (np.abs(Y-(.318+k*.014)-.006*((X-hx)/.08)**2) < .0012) & (np.abs(X-hx) < .07)
            img = np.where(w[..., None], img*0.85, img)
    # ---- beard / mustache
    if cfg.get('beard'):
        bm = head & (Y > .44) & ~lips & ((Y > .5) | (np.abs(X-hx) > .09)) & (ell(hx, .53, .06, .04) > 0.25)
        bm |= head & (np.abs(Y-.485) < .009) & (np.abs(X-hx) < .036)
        tex = noise(.8, seed+30, (1, 3))
        bc = C(cfg['hair'])*(0.6+0.7*tex)[..., None]
        k = sm(.44, .5, Y)[..., None]*0.95
        img = np.where(bm[..., None], img*(1-k)+bc*k, img)
    if cfg.get('mustache'):
        mm = head & (np.abs(Y-(.482+.01*((X-hx)/.04)**2)) < .009) & (np.abs(X-hx) < .042)
        tex = noise(.8, seed+31, (1, 3))
        img = np.where(mm[..., None], C(cfg['hair'])*(0.6+0.7*tex)[..., None], img)
    if cfg.get('stubble'):
        st = head & (Y > .47) & ~lips & (noise(.6, seed+32) > .55)
        img = np.where(st[..., None], img*0.82, img)
    # ---- hair
    hair = C(cfg['hair']); hs = cfg.get('hairstyle', 'short')
    hl_y = .32 if hs != 'bald' else .26
    hline = hl_y + .03*((X-hx)/.15)**2
    if hs == 'receding': hline = .30 + .05*((X-hx)/.11)**2 - .02
    hq = ((X-hx)/(rxy*1.08))**2+((Y-hy+.01)/.225)**2
    edge = (noise(.9, seed+43)-.5)*0.025
    hm = (hq < 1.06+edge*8) & ((Y < hline+edge) | ((np.abs(X-hx) > .132+edge) & (Y < .40+edge*2)))
    if hs == 'bob':
        bob = (ell(hx, .39, .2, .18+edge) < 1) & ~((np.abs(X-hx) < .118) & (Y > .33)) & (Y < .52)
        hm |= bob
    if hs == 'bun':
        hm |= ell(hx, .17, .055, .045) < 1
    if hs == 'bald':
        hm = hm & (np.abs(X-hx) > .12)
    Hhair = np.where(hm, .19*np.sqrt(np.clip(1-np.minimum(hq, 1), 0, 1))+.01+(hs == 'bun')*G(hx, .17, .04, .035, .04), 0)
    strands = noise(.7, seed+40, (1, 4))*0.6+noise(.5, seed+41, (4, 1))*0.4
    hc, hd = shade(Hhair, hair, amb=.35, dif=.8, spec=.35, shin=10)
    hc *= (0.65+0.6*strands)[..., None]
    img = np.where(hm[..., None], hc, img); a = np.maximum(a, hm)
    # ---- glasses
    if cfg.get('glasses') or cfg.get('shades'):
        for sgn in (-1, 1):
            ex = hx+sgn*.064; ey = .392
            q = ((X-ex)/.034)**4+((Y-ey)/.022)**4
            fr = (q < 1) & (q > (0.55 if cfg.get('glasses') else -1))
            if cfg.get('shades'):
                lens = q < 1
                lc = np.array([.04, .05, .07])+0.35*np.clip(1-ell(ex-.012, ey-.008, .012, .006), 0, 1)[..., None]
                img = np.where(lens[..., None], lc, img)
            else:
                img = np.where(((q < 1) & (q > .6))[..., None], np.array([.12, .1, .08]), img)
                lens = q < .6
                img = np.where(lens[..., None], img*0.93+0.07, img)
        br = (np.abs(Y-.388) < .0022) & (np.abs(X-hx) < .03)
        img = np.where(br[..., None], np.array([.12, .1, .08]), img)
    # ---- caps
    cap = cfg.get('cap')
    if cap in ('peaked', 'admiral'):
        crown_c = C(cfg.get('capcol', cfg['cloth'])) if cap == 'peaked' else C('#f2f2f0')
        cq = ((X-hx)/.205)**2+((Y-.245)/.085)**2
        crown = (cq < 1) | ((np.abs(X-hx) < .17*(1-(Y-.25)*0.5)) & (Y > .245) & (Y < .325))
        Hc = np.where(crown, .2*np.sqrt(np.clip(1-np.minimum(cq, 1), 0, 1))+.02, 0)
        cc, _ = shade(Hc, crown_c, .4, .75, .1, 10)
        img = np.where(crown[..., None], cc, img); a = np.maximum(a, crown)
        band = (Y > .295) & (Y < .325) & (np.abs(X-hx) < .17)
        img = np.where(band[..., None], C('#1c1c1c' if cap == 'admiral' else '#2a2a22')*shade(Hc, np.ones(3), .5, .6)[0], img)
        vq = ((X-hx)/.16)**2+((Y-.327)/.03)**2
        vis = (vq < 1) & (Y > .325)
        Hv = np.where(vis, .02*np.sqrt(np.clip(1-vq, 0, 1)), 0)
        vc, _ = shade(Hv, C('#0d0d0d'), .4, .5, .9, 40)
        img = np.where(vis[..., None], vc, img); a = np.maximum(a, vis)
        # visor shadow on face
        fs = head & (Y > .335) & (Y < .37)
        img = np.where(fs[..., None], img*(0.6+0.4*sm(.335, .37, Y))[..., None], img)
        if cap == 'admiral':
            leaf = (np.abs(Y-.335) < .004) & (np.abs(X-hx) < .12) & (np.sin(X*400) > 0)
            img = np.where(leaf[..., None], C('#d9b13a'), img)
        bd = ell(hx, .27, .022, .022) < 1
        bc, _ = shade(np.where(bd, .01*np.sqrt(np.clip(1-ell(hx, .27, .022, .022), 0, 1)), 0), C('#d9b13a'), .45, .7, .7, 30)
        img = np.where(bd[..., None], bc, img)
    if cap == 'beret':
        bq = ((X-hx+.03)/.2)**2+((Y-.255)/.075)**2
        ber = (bq < 1) & ~((Y > .3) & (np.abs(X-hx) < .12) & (Y > .33))
        Hb = np.where(ber, .12*np.sqrt(np.clip(1-bq, 0, 1)), 0)
        bc, _ = shade(Hb, C(cfg.get('capcol', '#7a1018')), .4, .8, .05, 8)
        bc *= (0.92+0.12*noise(1, seed+50))[..., None]
        img = np.where(ber[..., None], bc, img); a = np.maximum(a, ber)
        bd = ell(hx+.09, .265, .018, .02) < 1
        img = np.where(bd[..., None], C('#d9b13a')*shade(np.where(bd, .01, 0), np.ones(3), .7, .3)[0], img)
    # ---- grade, rim light, AA
    rim = sm(.6, 1, (X-hx)/.25)*a
    img = img + rim[..., None]*np.array([.05, .06, .08])
    img = np.clip(img, 0, 1)
    rgba = np.dstack([img, a]).astype(np.float32)
    rgba = cv2.GaussianBlur(rgba, (0, 0), 0.6)
    x0, x1 = int(.14*Wp), int(.86*Wp); y0 = int(.1*Wp); y1 = y0+int((x1-x0)*OUTH/OUTW)
    rgba = rgba[y0:min(Hp, y1), x0:x1]
    if rgba.shape[0] < (y1-y0): rgba = np.pad(rgba, ((0, y1-y0-rgba.shape[0]), (0, 0), (0, 0)), mode='edge')
    out = cv2.resize(rgba, (OUTW, OUTH), interpolation=cv2.INTER_AREA)
    grain = np.random.default_rng(seed+99).normal(0, .018, (OUTH, OUTW, 1))
    out[..., :3] = np.clip(out[..., :3]+grain*out[..., 3:4], 0, 1)
    return Image.fromarray((out*255).astype(np.uint8), 'RGBA')

LEADER_CFG = [
 dict(name='Gen. Krovak', skin='#e2b192', hair='#5b4a3a', cloth='#4b5634', cap='peaked', outfit='mil', mustache=1, age=2, medals=3, jaw=1.15),
 dict(name='Pres. Halvorsen', skin='#ecc3a6', hair='#c9c6c0', cloth='#1f2a44', outfit='suit', tie='#2f5fb5', hairstyle='receding', age=2, eye='#4f6f8f'),
 dict(name='Chairwoman Lin', fem=1, skin='#e8c39b', hair='#16120f', cloth='#202226', outfit='suit', hairstyle='bun', eye='#2a1a10', lip='#a24a46'),
 dict(name='Cmdr. Okonjo', skin='#6b4430', hair='#141110', cloth='#3f4a2e', cap='beret', capcol='#6a0f16', outfit='mil', beard=1, medals=2, jaw=1.1, eye='#24160e', lip='#5a3328'),
 dict(name='Premier Vasquez', skin='#c99470', hair='#2a1f18', cloth='#34363b', outfit='suit', tie='#9c1c22', glasses=1, mustache=1, age=1),
 dict(name='Marshal Dragan', skin='#ddb196', hair='#3a3027', cloth='#4c5560', cap='peaked', capcol='#3e4752', outfit='mil', shades=1, medals=3, jaw=1.25, stubble=1),
 dict(name='PM Ashworth', skin='#f0c8ae', hair='#a8743e', cloth='#4a4d52', outfit='suit', tie='#2e7d4f', eye='#3f6a8a', age=1),
 dict(name='Adm. Tamura', skin='#e2bb93', hair='#1d1a18', cloth='#1c2540', cap='admiral', outfit='mil', shirt='#f0f0ee', medals=2, age=1, badge=1),
 dict(name='Dr. Petrova', fem=1, skin='#f0cdb4', hair='#7a3a22', cloth='#5c1f2b', outfit='suit', hairstyle='bob', eye='#3d6b52', lip='#b0545a'),
 dict(name='Col. Mbeki', skin='#5a3a28', hair='#1a1614', cloth='#6b6040', outfit='mil', hairstyle='bald', glasses=1, medals=1, stubble=1, eye='#20140c', lip='#4e2c22', badge=1),
]
if __name__ == '__main__':
    P = {}
    for i, c in enumerate(LEADER_CFG):
        im = portrait(c, 100+i*7); im.save(f'{OUT}por{i}.png')
        b = io.BytesIO(); im.save(b, 'PNG'); P['por%d' % i] = 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
    json.dump(P, open(OUT+'portraits.json', 'w'))
    sheet = Image.new('RGBA', (OUTW*5, OUTH*2), (90, 60, 50, 255))
    for i in range(10): sheet.alpha_composite(Image.open(f'{OUT}por{i}.png'), ((i % 5)*OUTW, (i//5)*OUTH))
    sheet.resize((OUTW*10, OUTH*4)).save(OUT+'por_sheet.png')
    print('kb', sum(len(v) for v in P.values())//1024)
