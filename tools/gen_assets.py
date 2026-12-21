"""Generate realistic raster assets for World Dominion II and write assets.js (data URIs)."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'build') + '/'
SRC = os.path.join(ROOT, 'src') + '/'
os.makedirs(OUT, exist_ok=True)
import numpy as np, cv2, base64, json, io, math, random
from PIL import Image
from scipy import ndimage
import cairocffi as cairo

rng = np.random.default_rng(7)
random.seed(7)
S = 2.25
W, H = int(800*S), int(600*S)

LANDS = [
 [[300,215],[380,192],[470,203],[560,258],[592,330],[545,382],[472,442],[400,474],[328,432],[278,362],[262,292]],
 [[-20,-20],[285,-20],[278,62],[245,122],[236,182],[176,232],[150,268],[80,280],[-20,285]],
 [[495,-20],[820,-20],[820,300],[722,284],[652,234],[582,192],[512,124],[492,50]],
 [[-20,378],[92,383],[182,418],[282,438],[342,518],[362,620],[-20,620]],
 [[820,366],[720,372],[640,428],[560,498],[488,558],[466,620],[820,620]]]
CITY_POS = [[[377,242],[308,307],[418,425],[478,251],[546,322]],[[36,96],[229,58],[126,220],[28,234],[191,151]],
 [[546,80],[703,200],[620,151],[764,95],[770,251]],[[26,426],[136,438],[41,572],[308,583],[237,478]],[[758,571],[642,496],[697,417],[532,560],[764,412]]]
SITE = [[430,335],[105,150],[685,115],[125,515],[722,505]]

def cr_points(pts, n=24):
    out = []; N = len(pts)
    for i in range(N):
        p0, p1, p2, p3 = pts[(i-1) % N], pts[i], pts[(i+1) % N], pts[(i+2) % N]
        c1 = (p1[0]+(p2[0]-p0[0])/6, p1[1]+(p2[1]-p0[1])/6); c2 = (p2[0]-(p3[0]-p1[0])/6, p2[1]-(p3[1]-p1[1])/6)
        for k in range(n):
            t = k/n; a = (1-t)**3; b = 3*(1-t)**2*t; c = 3*(1-t)*t*t; d = t**3
            out.append((a*p1[0]+b*c1[0]+c*c2[0]+d*p2[0], a*p1[1]+b*c1[1]+c*c2[1]+d*p2[1]))
    return out

def fbm(w, h, base, octaves, persistence=0.5, seed=0):
    r = np.random.default_rng(seed); tot = np.zeros((h, w), np.float32); amp = 1.0; norm = 0
    for o in range(octaves):
        gw, gh = max(2, int(base*2**o)), max(2, int(base*2**o*h/w))
        g = r.random((gh+3, gw+3)).astype(np.float32)
        up = cv2.resize(g, (int(w*(gw+3)/gw), int(h*(gh+3)/gh)), interpolation=cv2.INTER_CUBIC)[:h, :w]
        tot += up*amp; norm += amp; amp *= persistence
    return tot/norm

def smooth(e0, e1, x): t = np.clip((x-e0)/(e1-e0), 0, 1); return t*t*(3-2*t)

# ---------- land mask ----------
poly = np.zeros((H, W), np.uint8)
for L in LANDS:
    pts = np.array([[x*S, y*S] for x, y in cr_points(L)], np.int32)
    cv2.fillPoly(poly, [pts], 255)
field = cv2.GaussianBlur(poly.astype(np.float32)/255, (0, 0), 6*S)
n1 = fbm(W, H, 5, 7, 0.6, 1)
n2 = fbm(W, H, 22, 4, 0.55, 2)
field += (n1-0.5)*0.75 + (n2-0.5)*0.6
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
citybump = np.zeros((H, W), np.float32)
for pl in CITY_POS:
    for cx, cy in pl:
        citybump = np.maximum(citybump, np.exp(-((xx-cx*S)**2+(yy-cy*S)**2)/(2*(26*S)**2)))
for sx, sy in SITE:
    citybump = np.maximum(citybump, 0.8*np.exp(-((xx-sx*S)**2+(yy-sy*S)**2)/(2*(18*S)**2)))
field += citybump*0.9
land = field > 0.5
land = ndimage.binary_opening(land, iterations=2)
# remove tiny specks
lab, n = ndimage.label(land); sizes = ndimage.sum(land, lab, range(1, n+1))
for i, s in enumerate(sizes):
    if s < 60: land[lab == i+1] = False
lab, n = ndimage.label(~land); sizes = ndimage.sum(~land, lab, range(1, n+1))
for i, s in enumerate(sizes):
    if s < 400: land[lab == i+1] = True

dl = ndimage.distance_transform_edt(land)/S   # distance to sea (map px)
ds = ndimage.distance_transform_edt(~land)/S  # distance to land

# ---------- height ----------
ridge = 1-np.abs(fbm(W, H, 7, 7, 0.55, 3)*2-1); ridge = ridge**2.5
hills = fbm(W, H, 14, 6, 0.55, 4)
h = smooth(0, 30, dl)*0.25 + ridge*smooth(8, 50, dl)*0.65 + (hills-0.5)*0.25*smooth(0, 10, dl)
flat = 1-np.clip(citybump*1.3, 0, 1)*0.8
h = np.where(land, np.clip(h, 0, None)*flat, 0).astype(np.float32)
h = cv2.GaussianBlur(h, (0, 0), 0.8)

def C(r, g, b): return np.array([r, g, b], np.float32)/255
def mix(a, b, t): t = t[..., None] if np.ndim(t) == 2 else t; return a*(1-t)+b*t
lat = yy/H
cold = smooth(0.40, 0.05, lat)
dry = smooth(0.60, 0.95, lat)
moist = fbm(W, H, 9, 6, 0.55, 5)
grass, forest = C(96, 124, 58), C(40, 70, 34)
savanna, desert = C(168, 150, 96), C(196, 168, 118)
taiga, tundra = C(58, 78, 52), C(140, 140, 118)
rock, snow, sand = C(112, 100, 86), C(236, 240, 244), C(212, 196, 150)
base = mix(grass, forest, smooth(0.45, 0.62, moist))
base = mix(base, mix(desert, savanna, smooth(0.35, 0.6, moist)), dry)
base = mix(base, mix(tundra, taiga, smooth(0.42, 0.6, moist)), cold*0.9)
base = mix(base, rock, smooth(0.35, 0.6, h))
snowline = 0.78 - cold*0.25
base = mix(base, snow, smooth(snowline, snowline+0.1, h))
base = mix(base, sand, smooth(2.6, 0.6, dl)*(1-cold*0.6))
fine = fbm(W, H, 90, 3, 0.6, 9)
base *= (0.88+0.24*fine)[..., None]
gy, gx = np.gradient(h*22*S)
nl = np.sqrt(gx*gx+gy*gy+1); Lv = np.array([-1, -1, 1.4]); Lv = Lv/np.linalg.norm(Lv)
shade = np.clip((-gx*Lv[0]-gy*Lv[1]+Lv[2])/nl, 0.15, 1.2)
landcol = base*(0.38+0.66*shade[..., None])
shade3 = (0.38+0.66*shade)[..., None]
# --- forest canopy texture
forest_m = (smooth(0.47, 0.6, moist)*(1-dry)*(1-smooth(0.3, 0.5, h))*land).astype(np.float32)
canopy = fbm(W, H, 420, 2, 0.6, 60)*0.6+fbm(W, H, 160, 2, 0.6, 61)*0.4
cgy, cgx = np.gradient(canopy)
cs = np.clip(1-(cgx+cgy)*45, 0.72, 1.22)
landcol = mix(landcol, landcol*np.array([.8, .93, .76])*cs[..., None], forest_m*0.75)
# --- farmland patchwork around cities
pal = [C(118, 142, 62), C(150, 160, 78), C(184, 170, 96), C(124, 104, 70), C(96, 128, 58), C(204, 188, 120), C(140, 152, 70), C(110, 120, 80)]
for i, pl in enumerate(CITY_POS):
    for j, (cx, cy) in enumerate(pl):
        x0, x1 = max(0, int((cx-60)*S)), min(W, int((cx+60)*S)); y0, y1 = max(0, int((cy-60)*S)), min(H, int((cy+60)*S))
        if x0 >= x1 or y0 >= y1: continue
        sx, sy = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        dxp, dyp = (sx-cx*S)/S, (sy-cy*S)/S; d = np.sqrt(dxp**2+dyp**2)
        ang = random.uniform(0, np.pi); ca, sa = np.cos(ang), np.sin(ang)
        u = (dxp*ca+dyp*sa)/random.uniform(5, 8); v = (-dxp*sa+dyp*ca)/random.uniform(3.5, 6)
        fu, fv = np.floor(u), np.floor(v)
        hsh = (np.sin(fu*12.9898+fv*78.233+i*31+j*7)*43758.5453) % 1
        col = np.zeros(d.shape+(3,), np.float32)
        for k, pc in enumerate(pal):
            col = np.where(((hsh*len(pal)).astype(int) == k)[..., None], pc, col)
        col *= (0.9+0.2*fbm(x1-x0, y1-y0, 30, 2, 0.5, 70+i*5+j)[..., None])
        border = (np.minimum(u-fu, 1-(u-fu)) < .07) | (np.minimum(v-fv, 1-(v-fv)) < .09)
        col = np.where(border[..., None], col*0.82, col)
        m = smooth(58, 34, d)*smooth(9, 16, d)*land[y0:y1, x0:x1]*(1-smooth(0.25, 0.45, h[y0:y1, x0:x1]))*(1-cold[y0:y1, x0:x1]*.8)
        m *= (fbm(x1-x0, y1-y0, 6, 3, 0.5, 80+i*5+j) > 0.42)
        m *= 0.8
        landcol[y0:y1, x0:x1] = mix(landcol[y0:y1, x0:x1], col*shade3[y0:y1, x0:x1], m)
# --- rivers & lakes
lab_, nlab = ndimage.label(land)
dls = cv2.GaussianBlur(dl.astype(np.float32), (0, 0), 3*S)
gdy, gdx = np.gradient(dls)
water = np.zeros((H, W), np.uint8)
rr = random.Random(4)
for comp in range(1, nlab+1):
    pts = np.argwhere((lab_ == comp) & (dl > 18) & (h < 0.5))
    if len(pts) == 0: continue
    for n_ in range(3):
        y, x = pts[rr.randrange(len(pts))].astype(float)
        if min((x/S-cx)**2+(y/S-cy)**2 for pl in CITY_POS for cx, cy in pl) < 18**2: continue
        mom = np.zeros(2); path = []
        for step in range(3000):
            iy, ix = int(y), int(x)
            if iy < 1 or ix < 1 or iy >= H-1 or ix >= W-1 or not land[iy, ix]: break
            g = np.array([gdx[iy, ix], gdy[iy, ix]]); gn = np.linalg.norm(g)+1e-6
            mom = mom*0.9 + (-g/gn)*0.1 + np.array([np.sin(step*0.05+n_*3), np.cos(step*0.043+comp)])*0.09
            mom /= np.linalg.norm(mom)+1e-6
            x += mom[0]*1.2; y += mom[1]*1.2; path.append((x, y))
        for k in range(1, len(path)):
            th = 1+int(2.2*k/len(path)*S)
            cv2.line(water, (int(path[k-1][0]), int(path[k-1][1])), (int(path[k][0]), int(path[k][1])), 255, th, cv2.LINE_AA)
    # lake
    cand = np.argwhere((lab_ == comp) & (dl > 22))
    if len(cand):
        for _ in range(10):
            y, x = cand[rr.randrange(len(cand))]
            if min((x/S-cx)**2+(y/S-cy)**2 for pl in CITY_POS for cx, cy in pl) > 30**2: break
        cv2.ellipse(water, (int(x), int(y)), (int(rr.uniform(5, 9)*S), int(rr.uniform(3, 6)*S)), rr.uniform(0, 180), 0, 360, 255, -1, cv2.LINE_AA)
wm = cv2.GaussianBlur(water.astype(np.float32)/255, (0, 0), .6)*land
bank = np.clip(cv2.GaussianBlur(wm, (0, 0), 2.5)*2-wm, 0, 1)
landcol = mix(landcol, landcol*np.array([.75, .85, .7]), bank*0.6)
landcol = mix(landcol, C(44, 98, 118)*(0.9+0.2*fbm(W, H, 60, 2, 0.5, 90))[..., None], wm*0.92)

# urban areas (fine texture) + roads
urban = np.zeros((H, W), np.float32)
spk = fbm(W, H, 260, 2, 0.5, 11)
for pl in CITY_POS:
    for cx, cy in pl:
        d = np.sqrt((xx-cx*S)**2+(yy-cy*S)**2)/S
        urban = np.maximum(urban, smooth(20, 6, d)*(0.6+0.4*fbm(1, 1, 1, 1) if False else smooth(20, 6, d)))
urban *= smooth(0.35, 0.65, fbm(W, H, 30, 3, 0.5, 12)+urban*0.3)
roads = np.zeros((H, W), np.uint8)
for i, pl in enumerate(CITY_POS):
    pts = pl + [SITE[i]]
    for a_ in range(len(pts)):
        dists = sorted(range(len(pts)), key=lambda b_: (pts[a_][0]-pts[b_][0])**2+(pts[a_][1]-pts[b_][1])**2)
        for b_ in dists[1:3]:
            p, q = pts[a_], pts[b_]
            seg = []; x, y = p
            for t in np.linspace(0, 1, 40):
                seg.append((p[0]+(q[0]-p[0])*t+math.sin(t*math.pi*2+a_)*6*math.sin(t*math.pi), p[1]+(q[1]-p[1])*t+math.cos(t*math.pi*3+b_)*5*math.sin(t*math.pi)))
            cv2.polylines(roads, [np.array([[x*S, y*S] for x, y in seg], np.int32)], False, 255, 1, cv2.LINE_AA)
roadm = (roads.astype(np.float32)/255)*land*0.45
urbc = C(122, 118, 110)*(0.7+0.6*spk[..., None])
landcol = mix(landcol, urbc, urban*0.25)
landcol = mix(landcol, C(172, 162, 140), roadm)

# ---------- ocean ----------
depth = np.clip(1-np.exp(-ds/24) + (fbm(W, H, 5, 4, 0.5, 14)-0.5)*0.25*smooth(5, 30, ds), 0, 1)
shallow, mid, deep = C(62, 178, 180), C(24, 104, 146), C(9, 38, 78)
k = depth[..., None]
sea = shallow*(1-smooth(0, 0.5, k)) + mid*smooth(0, 0.5, k)
sea = sea*(1-smooth(0.45, 1, k)) + deep*smooth(0.45, 1, k)
wn = fbm(W, H, 40, 4, 0.55, 13)
sea *= (0.92+0.16*wn[..., None])
# wave streaks
streak = cv2.GaussianBlur((rng.random((H, W)) > 0.996).astype(np.float32), (0, 0), 0.8)
streak = cv2.filter2D(streak, -1, np.ones((1, 9), np.float32)/3)
sea += streak[..., None]*0.25*(0.5+0.5*k)
foam = smooth(1.6, 0.0, ds)*(0.6+0.6*fbm(W, H, 90, 2, 0.5, 17)) + smooth(5.5, 4.2, ds)*smooth(3.0, 4.2, ds)*0.18
sea = sea*(1-np.clip(foam, 0, 1)[..., None]) + C(235, 245, 245)*np.clip(foam, 0, 1)[..., None]
sea += 0.09*np.exp(-((xx-0.28*W)**2+(yy-0.22*H)**2)/(2*(0.22*W)**2))[..., None]
img = np.where(land[..., None], landcol, sea)
# coast darkening on land edge (cliff shadow)
img *= (1-0.12*smooth(1.2, 0, dl)*land)[..., None]
# vignette + grade
v = 1-0.35*(((xx/W-0.5)**2+(yy/H-0.5)**2)*2)
img *= v[..., None]
img = np.clip(img, 0, 1)
img = img**0.95
out = (img*255).astype(np.uint8)
Image.fromarray(out).save(OUT+'terrain.jpg', quality=84, optimize=False, progressive=True)

# land mask (for territory tint)
lm = Image.fromarray((land*255).astype(np.uint8)).resize((400, 300), Image.BILINEAR)
lm.save(OUT+'landmask.png')

# ---------- clouds ----------
def cloud(seed, w=360, hh=200):
    n = fbm(w, hh, 4, 6, 0.55, seed)
    y, x = np.mgrid[0:hh, 0:w].astype(np.float32)
    e = 1-np.clip(((x/w-.5)/.5)**2+((y/hh-.5)/.5)**2, 0, 1)
    a = np.clip((n*e*1.9-0.55)*2.2, 0, 1)
    a = cv2.GaussianBlur(a, (0, 0), 1.5)
    shade = 0.78+0.22*np.clip(1-(y/hh), 0, 1)
    rgb = np.stack([shade*255, shade*255, shade*258], -1).clip(0, 255)
    return Image.fromarray(np.dstack([rgb, a*255]).astype(np.uint8), 'RGBA')
clouds = [cloud(s) for s in (21, 22, 23)]

# ---------- metal texture ----------
mt = rng.random((256, 256)).astype(np.float32)
mt = cv2.filter2D(mt, -1, np.ones((1, 31), np.float32)/31)
mt = (mt-mt.mean())*1.7+0.5
mt = cv2.GaussianBlur(mt, (0, 0), 0.4)
metal = Image.fromarray((np.clip(mt, 0, 1)*255).astype(np.uint8))

# ---------- cairo sprites ----------
def surf(w, h): s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); return s, cairo.Context(s)
def to_png(s):
    b = io.BytesIO(); s.write_to_png(b); return b.getvalue()

def iso_building(ctx, ox, oy, w, d, hgt, face, roof=True, wins=True, glass=False, seed=0):
    r = random.Random(seed)
    # points: front corner at (ox,oy)
    L = (ox-w, oy-w/2); R = (ox+d, oy-d/2); B = (ox+d-w, oy-d/2-w/2)
    # shadow to lower right
    ctx.save(); ctx.set_source_rgba(0, 0, 0, .28)
    sh = hgt*0.55
    ctx.move_to(ox, oy); ctx.line_to(R[0], R[1]); ctx.line_to(R[0]+sh, R[1]+sh*0.35); ctx.line_to(ox+sh, oy+sh*0.35); ctx.close_path(); ctx.fill()
    ctx.move_to(L[0], L[1]); ctx.line_to(ox, oy); ctx.line_to(ox+sh, oy+sh*0.35); ctx.line_to(L[0]+sh, L[1]+sh*0.35); ctx.close_path(); ctx.fill(); ctx.restore()
    fr, fg, fb = face
    def poly(pts, col):
        ctx.move_to(*pts[0]); [ctx.line_to(*p) for p in pts[1:]]; ctx.close_path(); ctx.set_source_rgb(*col); ctx.fill_preserve()
        ctx.set_source_rgba(0, 0, 0, .35); ctx.set_line_width(.6); ctx.stroke()
    # left face (lit)
    poly([L, (ox, oy), (ox, oy-hgt), (L[0], L[1]-hgt)], (fr*.92, fg*.92, fb*.92))
    # right face (shade)
    poly([(ox, oy), R, (R[0], R[1]-hgt), (ox, oy-hgt)], (fr*.62, fg*.62, fb*.66))
    if glass:
        for side in (0, 1):
            g = cairo.LinearGradient(ox, oy-hgt, ox, oy)
            g.add_color_stop_rgba(0, 1, 1, 1, .22 if side == 0 else .08); g.add_color_stop_rgba(1, 1, 1, 1, 0)
            if side == 0: ctx.move_to(*L); ctx.line_to(ox, oy); ctx.line_to(ox, oy-hgt); ctx.line_to(L[0], L[1]-hgt)
            else: ctx.move_to(ox, oy); ctx.line_to(*R); ctx.line_to(R[0], R[1]-hgt); ctx.line_to(ox, oy-hgt)
            ctx.close_path(); ctx.set_source(g); ctx.fill()
    if wins:
        floors = int(hgt/5)
        for side, (ax, ay, length, dk) in enumerate([(L[0], L[1], w, 1), (ox, oy, d, 0)]):
            cols = max(1, int(length/4))
            for f in range(1, floors):
                for c in range(cols):
                    t0 = (c+.25)/cols; t1 = (c+.75)/cols
                    if side == 0:
                        x0, y0 = L[0]+(ox-L[0])*t0, L[1]+(oy-L[1])*t0; x1, y1 = L[0]+(ox-L[0])*t1, L[1]+(oy-L[1])*t1
                    else:
                        x0, y0 = ox+(R[0]-ox)*t0, oy+(R[1]-oy)*t0; x1, y1 = ox+(R[0]-ox)*t1, oy+(R[1]-oy)*t1
                    yo = -f*5
                    lit = r.random() < (0.45 if not glass else 0.3)
                    a = (1, .86, .5, .85) if lit else ((.12, .16, .22, .8) if not glass else (.75, .85, .95, .25))
                    if side == 1 and lit: a = (1, .8, .45, .65)
                    ctx.move_to(x0, y0+yo); ctx.line_to(x1, y1+yo); ctx.line_to(x1, y1+yo-2.2); ctx.line_to(x0, y0+yo-2.2); ctx.close_path()
                    ctx.set_source_rgba(*a); ctx.fill()
    # roof
    top = [(L[0], L[1]-hgt), (ox, oy-hgt), (R[0], R[1]-hgt), (B[0], B[1]-hgt)]
    poly(top, (min(1, fr*1.08), min(1, fg*1.08), min(1, fb*1.08)))
    if roof:
        # small rooftop units
        for k in range(r.randint(1, 3)):
            t = r.uniform(.25, .7); u = r.uniform(.25, .7)
            cx = top[0][0]+(top[1][0]-top[0][0])*t+(top[3][0]-top[0][0])*u
            cy = top[0][1]+(top[1][1]-top[0][1])*t+(top[3][1]-top[0][1])*u
            ctx.rectangle(cx-1.5, cy-2.2, 3, 2.2); ctx.set_source_rgb(.55, .56, .58); ctx.fill()
    return (ox, oy-hgt, L, R)

SPR = {}
SC = 3  # sprite supersample
specs = [  # w,d,h,face,glass,name
 (9, 9, 46, (.55, .66, .78), True, 'b0'), (10, 8, 30, (.82, .78, .70), False, 'b1'), (11, 11, 16, (.68, .42, .34), False, 'b2'),
 (9, 12, 22, (.86, .86, .84), False, 'b3'), (8, 8, 62, (.42, .52, .62), True, 'b4'), (12, 10, 12, (.74, .70, .62), False, 'b5'),
 (10, 10, 38, (.62, .62, .66), False, 'b6'), (8, 9, 26, (.50, .58, .55), True, 'b7')]
for i, (w, d, hh, face, glass, name) in enumerate(specs):
    Wd, Hd = 64, 96
    s, ctx = surf(Wd*SC, Hd*SC); ctx.scale(SC, SC)
    top = iso_building(ctx, 30, 86, w, d, hh, face, True, True, glass, i)
    if name == 'b4':  # spire
        ctx.move_to(30-1, top[1]-2); ctx.line_to(30, top[1]-14); ctx.line_to(30+1, top[1]-2); ctx.close_path(); ctx.set_source_rgb(.8, .82, .85); ctx.fill()
    SPR[name] = to_png(s)
# capitol dome
s, ctx = surf(64*SC, 96*SC); ctx.scale(SC, SC)
iso_building(ctx, 30, 86, 14, 14, 12, (.90, .88, .82), False, True, False, 99)
g = cairo.RadialGradient(27, 60, 1, 30, 64, 10); g.add_color_stop_rgb(0, 1, 1, .95); g.add_color_stop_rgb(1, .62, .62, .58)
ctx.arc(30, 67, 8, math.pi, 2*math.pi); ctx.close_path(); ctx.set_source(g); ctx.fill()
ctx.rectangle(29.4, 52, 1.2, 8); ctx.set_source_rgb(.6, .6, .55); ctx.fill()
SPR['cap'] = to_png(s)
# rubble
s, ctx = surf(80*SC, 50*SC); ctx.scale(SC, SC)
r = random.Random(5)
g = cairo.RadialGradient(40, 32, 2, 40, 32, 34); g.add_color_stop_rgba(0, .1, .08, .06, .75); g.add_color_stop_rgba(1, .1, .08, .06, 0)
ctx.set_source(g); ctx.paint()
for k in range(70):
    x, y = 40+r.gauss(0, 11), 32+r.gauss(0, 5); sz = r.uniform(1, 3.5)
    ctx.move_to(x, y); ctx.line_to(x+sz, y-sz*.6); ctx.line_to(x+sz*1.6, y+sz*.2); ctx.close_path()
    c = r.uniform(.25, .55); ctx.set_source_rgb(c, c*.95, c*.9); ctx.fill()
for k in range(5):
    x = 40+r.gauss(0, 10); y = 33+r.gauss(0, 3); hh = r.uniform(4, 11)
    ctx.rectangle(x, y-hh, r.uniform(2, 4), hh); ctx.set_source_rgb(.35, .33, .31); ctx.fill()
    ctx.rectangle(x, y-hh, 1, hh); ctx.set_source_rgb(.15, .14, .13); ctx.fill()
SPR['rubble'] = to_png(s)

# launch sites (prepared carriers)
def site_pad(ctx, cx, cy, rx, ry):
    g = cairo.RadialGradient(cx, cy, 1, cx, cy, rx); g.add_color_stop_rgb(0, .55, .55, .52); g.add_color_stop_rgb(1, .36, .36, .34)
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, ry/rx); ctx.arc(0, 0, rx, 0, 2*math.pi); ctx.restore(); ctx.set_source(g); ctx.fill()
def rocket(ctx, x, y, hgt, wdt, col=(.92, .92, .9)):
    g = cairo.LinearGradient(x-wdt/2, 0, x+wdt/2, 0); g.add_color_stop_rgb(0, col[0]*.6, col[1]*.6, col[2]*.6); g.add_color_stop_rgb(.35, *col); g.add_color_stop_rgb(1, col[0]*.5, col[1]*.5, col[2]*.5)
    ctx.move_to(x-wdt/2, y); ctx.line_to(x-wdt/2, y-hgt*.8); ctx.curve_to(x-wdt/2, y-hgt*.93, x, y-hgt, x, y-hgt); ctx.curve_to(x, y-hgt, x+wdt/2, y-hgt*.93, x+wdt/2, y-hgt*.8); ctx.line_to(x+wdt/2, y); ctx.close_path()
    ctx.set_source(g); ctx.fill()
    for sgn in (-1, 1):
        ctx.move_to(x+sgn*wdt/2, y-hgt*.22); ctx.line_to(x+sgn*wdt*1.1, y); ctx.line_to(x+sgn*wdt/2, y); ctx.close_path(); ctx.set_source_rgb(.35, .36, .38); ctx.fill()
    ctx.rectangle(x-wdt/2, y-hgt*.55, wdt, hgt*.05); ctx.set_source_rgb(.2, .2, .22); ctx.fill()
s, ctx = surf(70*SC, 80*SC); ctx.scale(SC, SC); site_pad(ctx, 35, 66, 26, 10)
ctx.rectangle(23, 30, 3, 36); ctx.set_source_rgb(.45, .2, .15); ctx.fill()
for k in range(6): ctx.move_to(23, 34+k*5); ctx.line_to(26, 37+k*5); ctx.set_source_rgb(.3, .15, .1); ctx.set_line_width(.6); ctx.stroke()
rocket(ctx, 35, 66, 44, 6); SPR['s_rocket'] = to_png(s)
s, ctx = surf(70*SC, 80*SC); ctx.scale(SC, SC); site_pad(ctx, 35, 66, 30, 11)
ctx.rectangle(18, 34, 3, 32); ctx.rectangle(48, 34, 3, 32); ctx.set_source_rgb(.5, .5, .52); ctx.fill()
rocket(ctx, 35, 66, 60, 9, (.95, .95, .97)); rocket(ctx, 28, 64, 26, 4); rocket(ctx, 42, 64, 26, 4); SPR['s_space'] = to_png(s)
def jet(ctx, x, y, sc, ang=0, col=(.58, .62, .64)):
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang); ctx.scale(sc, sc)
    ctx.move_to(14, 0); ctx.line_to(6, -1.6); ctx.line_to(0, -12); ctx.line_to(-3, -12); ctx.line_to(-1, -2); ctx.line_to(-8, -2); ctx.line_to(-11, -6); ctx.line_to(-13, -6)
    ctx.line_to(-12, 0); ctx.line_to(-13, 6); ctx.line_to(-11, 6); ctx.line_to(-8, 2); ctx.line_to(-1, 2); ctx.line_to(-3, 12); ctx.line_to(0, 12); ctx.line_to(6, 1.6); ctx.close_path()
    g = cairo.LinearGradient(0, -12, 0, 12); g.add_color_stop_rgb(0, col[0]*1.15, col[1]*1.15, col[2]*1.15); g.add_color_stop_rgb(1, col[0]*.6, col[1]*.6, col[2]*.6)
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgba(0, 0, 0, .5); ctx.set_line_width(.4); ctx.stroke()
    ctx.move_to(10, 0); ctx.line_to(6, -1); ctx.line_to(6, 1); ctx.close_path(); ctx.set_source_rgb(.15, .2, .3); ctx.fill(); ctx.restore()
s, ctx = surf(80*SC, 60*SC); ctx.scale(SC, SC)
ctx.save(); ctx.translate(40, 34); ctx.scale(1, .5); ctx.rotate(-.35); ctx.rectangle(-36, -7, 72, 14); ctx.restore(); ctx.set_source_rgb(.3, .3, .3); ctx.fill()
ctx.save(); ctx.translate(40, 34); ctx.scale(1, .5); ctx.rotate(-.35)
for k in range(-30, 31, 8): ctx.rectangle(k, -.6, 4, 1.2)
ctx.restore(); ctx.set_source_rgb(.9, .9, .85); ctx.fill()
ctx.rectangle(10, 14, 14, 9); ctx.set_source_rgb(.55, .55, .5); ctx.fill(); ctx.rectangle(10, 14, 14, 2); ctx.set_source_rgb(.4, .4, .38); ctx.fill()
jet(ctx, 48, 30, .9, -.35); SPR['s_plane'] = to_png(s)
def ship(ctx, x, y, L, Wd, carrier):
    ctx.save(); ctx.translate(x, y)
    g = cairo.LinearGradient(0, -Wd, 0, Wd); g.add_color_stop_rgb(0, .6, .63, .66); g.add_color_stop_rgb(1, .35, .37, .4)
    ctx.move_to(-L/2, -Wd/2); ctx.line_to(L/2-Wd, -Wd/2); ctx.line_to(L/2, 0); ctx.line_to(L/2-Wd, Wd/2); ctx.line_to(-L/2, Wd/2); ctx.close_path(); ctx.set_source(g); ctx.fill()
    if carrier:
        ctx.rectangle(-L/2+2, -Wd/2+1, L-Wd, Wd-2); ctx.set_source_rgb(.32, .33, .34); ctx.fill()
        ctx.move_to(-L/2+4, 0); ctx.line_to(L/2-Wd-2, 0); ctx.set_source_rgb(.95, .95, .9); ctx.set_line_width(.5); ctx.set_dash([2, 2]); ctx.stroke(); ctx.set_dash([])
        ctx.rectangle(4, Wd/2-4, 6, 3.5); ctx.set_source_rgb(.55, .57, .6); ctx.fill()
        jet(ctx, -8, -2, .35, 0); jet(ctx, 2, -2, .35, 0)
    else:
        ctx.move_to(-L/2, 0); ctx.line_to(L/2, 0); ctx.set_source_rgba(1, 1, 1, .2); ctx.set_line_width(.5); ctx.stroke()
        ctx.rectangle(-3, -2, 7, 4); ctx.set_source_rgb(.2, .22, .24); ctx.fill()
    ctx.restore()
def sub(ctx, x, y, L):
    ctx.save(); ctx.translate(x, y); ctx.scale(1, .32); ctx.arc(0, 0, L/2, 0, 2*math.pi); ctx.restore(); ctx.set_source_rgb(.12, .13, .14); ctx.fill()
    ctx.rectangle(x-2, y-4, 5, 4); ctx.set_source_rgb(.18, .19, .2); ctx.fill()
s, ctx = surf(90*SC, 40*SC); ctx.scale(SC, SC)
for k in range(3): ctx.save(); ctx.translate(45+10+k*6, 20); ctx.scale(1, .3); ctx.arc(0, 0, 6+k*3, -1.2, 1.2); ctx.restore(); ctx.set_source_rgba(1, 1, 1, .35-k*.1); ctx.set_line_width(1); ctx.stroke()
ship(ctx, 45, 20, 70, 13, True); SPR['s_ship'] = to_png(s)
s, ctx = surf(60*SC, 30*SC); ctx.scale(SC, SC)
ctx.save(); ctx.translate(30, 15); ctx.scale(1, .35); ctx.arc(0, 0, 26, 0, 2*math.pi); ctx.restore(); ctx.set_source_rgba(1, 1, 1, .25); ctx.fill()
sub(ctx, 30, 15, 40); SPR['s_sub'] = to_png(s)

# small moving sprites for FX (pointing right)
s, ctx = surf(40*SC, 30*SC); ctx.scale(SC, SC); jet(ctx, 20, 15, 1.0); SPR['jet'] = to_png(s)
s, ctx = surf(48*SC, 40*SC); ctx.scale(SC, SC); jet(ctx, 24, 20, 1.4, 0, (.36, .38, .36)); SPR['bomber'] = to_png(s)
s, ctx = surf(90*SC, 30*SC); ctx.scale(SC, SC); ship(ctx, 45, 15, 70, 13, True); SPR['ship'] = to_png(s)
s, ctx = surf(60*SC, 24*SC); ctx.scale(SC, SC); sub(ctx, 30, 12, 40); SPR['sub'] = to_png(s)
s, ctx = surf(30*SC, 14*SC); ctx.scale(SC, SC)
ctx.move_to(2, 4); ctx.line_to(24, 4); ctx.line_to(28, 7); ctx.line_to(24, 10); ctx.line_to(2, 10); ctx.close_path(); ctx.set_source_rgb(.33, .36, .3); ctx.fill()
ctx.rectangle(6, 5, 12, 4); ctx.set_source_rgb(.22, .24, .2); ctx.fill(); SPR['boat'] = to_png(s)
s, ctx = surf(16*SC, 12*SC); ctx.scale(SC, SC)
ctx.rectangle(2, 3, 11, 6); ctx.set_source_rgb(.36, .4, .28); ctx.fill(); ctx.rectangle(2, 2, 11, 1.5); ctx.rectangle(2, 8.5, 11, 1.5); ctx.set_source_rgb(.15, .15, .13); ctx.fill()
ctx.arc(7, 6, 2.2, 0, 2*math.pi); ctx.set_source_rgb(.28, .32, .22); ctx.fill(); ctx.rectangle(8, 5.4, 7, 1.2); ctx.fill(); SPR['tank'] = to_png(s)


# ---------- aerial city sprites ----------
CSC = 2.5
def city_sprite(tier, var, ruined=False):
    R = [15, 20, 25, 30][tier]; cw, ch = 2*R+26, int(2*R*0.68+52)
    cx, cy = cw/2, ch-16-R*0.68
    sf, ctx = surf(int(cw*CSC), int(ch*CSC)); ctx.scale(CSC, CSC)
    r = random.Random(1000+tier*10+var+(500 if ruined else 0))
    pts = []
    for k in range(48):
        a = k/48*2*math.pi; rad = R*(0.82+0.32*abs(math.sin(a*2+var)*0.5+math.sin(a*5+var*2)*0.3)+r.uniform(-.05, .05))
        pts.append((cx+math.cos(a)*rad, cy+math.sin(a)*rad*0.66))
    def blob():
        ctx.move_to(*pts[0]); [ctx.line_to(*p) for p in pts[1:]]; ctx.close_path()
    # ground
    g = cairo.RadialGradient(cx, cy, R*0.2, cx, cy, R*1.05)
    if ruined:
        g.add_color_stop_rgba(0, .16, .14, .12, .95); g.add_color_stop_rgba(.75, .22, .2, .17, .85); g.add_color_stop_rgba(1, .25, .22, .18, 0)
    else:
        g.add_color_stop_rgba(0, .5, .49, .46, .95); g.add_color_stop_rgba(.72, .52, .52, .47, .85); g.add_color_stop_rgba(1, .5, .52, .44, 0)
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, 0.66); ctx.translate(-cx, -cy); ctx.restore()
    blob(); ctx.set_source(g); ctx.fill()
    ctx.save(); blob(); ctx.clip()
    th = r.uniform(-.25, .25)
    if not ruined:
        for k in range(r.randint(2, 4)):  # parks
            px, py = cx+r.uniform(-.6, .6)*R, cy+r.uniform(-.4, .4)*R*.66
            ctx.save(); ctx.translate(px, py); ctx.scale(1, .6); ctx.arc(0, 0, r.uniform(2, 4.5), 0, 2*math.pi); ctx.restore()
            ctx.set_source_rgba(.33, .48, .24, .85); ctx.fill()
    # streets
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(th)
    sp = 3.6
    for k in range(-14, 15):
        for (x0, y0, x1, y1) in [(k*sp, -R, k*sp, R), (-R*1.3, k*sp*0.7, R*1.3, k*sp*0.7)]:
            ctx.move_to(x0, y0); ctx.line_to(x1, y1)
            main = k % 4 == 0
            ctx.set_source_rgba(*((.3, .3, .31, .55) if not ruined else (.35, .32, .28, .5))); ctx.set_line_width(.9 if main else .4); ctx.stroke()
    ctx.restore()
    # buildings
    B = []
    for gx in range(-14, 15):
        for gy_ in range(-14, 15):
            lx, ly = gx*sp+sp/2, gy_*sp*0.7+sp*0.35
            x = cx+lx*math.cos(th)-ly*math.sin(th); y = cy+lx*math.sin(th)+ly*math.cos(th)
            q = ((x-cx)/R)**2+((y-cy)/(R*.66))**2
            if q > 0.82: continue
            if r.random() > 0.92-0.45*q: continue
            for n in range(r.randint(1, 2)):
                w = r.uniform(1.2, 2.6); d = r.uniform(1.0, 2.0)
                core = math.exp(-q*2.6)
                hgt = 0.6+(tier+1)*1.3*core*r.uniform(.4, 1.5)
                tall = tier >= 1 and q < 0.2 and r.random() < 0.1+0.05*tier
                if tall: hgt = r.uniform(5, 7+tier*3.2); w = r.uniform(1.8, 2.8); d = w*0.8
                B.append((x+r.uniform(-.6, .6)-w/2, y+r.uniform(-.4, .4), w, d, hgt, tall))
    if not ruined:
        for k in range(int(R*R*0.25)):
            tx_, ty_ = cx+r.uniform(-1, 1)*R, cy+r.uniform(-1, 1)*R*.66
            ctx.arc(tx_, ty_, r.uniform(.4, .8), 0, 2*math.pi); ctx.set_source_rgba(.22, .36, .16, .8); ctx.fill()
    B.sort(key=lambda b: b[1])
    ctx.restore()
    pal = [(.62, .62, .6), (.78, .77, .73), (.66, .4, .3), (.38, .39, .41), (.74, .69, .58), (.86, .86, .84), (.55, .5, .45)]
    # shadows
    for (x, y, w, d, hgt, tall) in B:
        hh = hgt*(0.35 if ruined else 1); dd = d*0.62; o = (hh*0.55, hh*0.3)
        ctx.move_to(x, y+dd); ctx.line_to(x+w, y+dd); ctx.line_to(x+w+o[0], y+dd+o[1]); ctx.line_to(x+w+o[0], y+o[1]); ctx.line_to(x+w, y); ctx.line_to(x+o[0], y+dd+o[1]); ctx.close_path()
        ctx.move_to(x, y); ctx.line_to(x+w, y); ctx.line_to(x+w+o[0], y+o[1]); ctx.line_to(x+w+o[0], y+dd+o[1]); ctx.line_to(x+o[0], y+dd+o[1]); ctx.line_to(x, y+dd); ctx.close_path()
        ctx.set_source_rgba(0, 0, 0, .3); ctx.fill()
    for (x, y, w, d, hgt, tall) in B:
        dd = d*0.62
        if ruined:
            if r.random() < 0.7:
                for k in range(3):
                    ctx.rectangle(x+r.uniform(0, w), y+r.uniform(0, dd), r.uniform(.3, .9), r.uniform(.3, .7)); c = r.uniform(.18, .4); ctx.set_source_rgb(c, c*.95, c*.9); ctx.fill()
                continue
            hgt = hgt*r.uniform(.15, .5)
            col = (.28, .26, .24)
        else:
            col = r.choice([(.44, .55, .66), (.36, .5, .52), (.5, .52, .56), (.3, .36, .44)]) if tall else pal[r.randrange(len(pal))]
        top = y-hgt*0.82
        # front face
        ctx.rectangle(x, top+dd, w, hgt*0.82); ctx.set_source_rgb(col[0]*.6, col[1]*.6, col[2]*.62); ctx.fill()
        if hgt > 3 and not ruined:
            for fy in np.arange(top+dd+0.8, y+dd-0.3, 1.1):
                ctx.rectangle(x+.25, fy, w-.5, .35); ctx.set_source_rgba(.95, .9, .7, .35 if r.random() < .5 else .12); ctx.fill()
        if ruined:
            for k in range(3):
                ctx.rectangle(x+r.uniform(.1, w-.4), top+dd+r.uniform(.1, hgt*.6), .35, .35); ctx.set_source_rgb(.05, .05, .05); ctx.fill()
        # roof
        ctx.rectangle(x, top, w, dd); ctx.set_source_rgb(*col); ctx.fill()
        ctx.move_to(x, top+dd); ctx.line_to(x, top); ctx.line_to(x+w, top); ctx.set_source_rgba(1, 1, 1, .3); ctx.set_line_width(.25); ctx.stroke()
        if tall and not ruined:
            ctx.rectangle(x+w*.3, top+dd*.25, w*.35, dd*.4); ctx.set_source_rgba(.85, .9, .95, .45); ctx.fill()
    if ruined:
        for k in range(4):  # scorch / craters
            px, py = cx+r.uniform(-.5, .5)*R, cy+r.uniform(-.3, .3)*R*.66
            g = cairo.RadialGradient(px, py, 0, px, py, r.uniform(3, 6)); g.add_color_stop_rgba(0, 0, 0, 0, .7); g.add_color_stop_rgba(1, 0, 0, 0, 0)
            ctx.arc(px, py, 6, 0, 2*math.pi); ctx.set_source(g); ctx.fill()
    b = io.BytesIO(); sf.write_to_png(b)
    im = Image.open(io.BytesIO(b.getvalue())).convert('RGBA')
    im = im.quantize(256, method=Image.Quantize.FASTOCTREE)
    out = io.BytesIO(); im.save(out, 'PNG', optimize=True)
    return out.getvalue(), (cw, ch, cx, cy)
CITY_DEF = {}
for t in range(4):
    for v in range(3):
        png, dims = city_sprite(t, v); SPR['c%d_%d' % (t, v)] = png; CITY_DEF['c%d_%d' % (t, v)] = dims
    png, dims = city_sprite(t, 0, True); SPR['r%d' % t] = png; CITY_DEF['r%d' % t] = dims
Image.open(io.BytesIO(SPR['c3_0'])).save(OUT+'city_test.png')
Image.open(io.BytesIO(SPR['r2'])).save(OUT+'ruin_test.png')

# ---------- smoke / fire puff textures ----------
def puff(seed, n=96):
    rr_ = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)/n-0.5
    d = np.sqrt(x*x+y*y)*2
    wx = fbm(n, n, 3, 4, 0.5, seed)-0.5; wy = fbm(n, n, 3, 4, 0.5, seed+1)-0.5
    nn = fbm(n, n, 4, 5, 0.55, seed+2)
    nn = cv2.remap(nn, (np.mgrid[0:n, 0:n][1]+wx*20).astype(np.float32), (np.mgrid[0:n, 0:n][0]+wy*20).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    fall = np.clip(1-d, 0, 1)
    a = np.clip((nn*1.4+fall*1.5-1.25)*2.4, 0, 1)*np.clip(fall*2.2, 0, 1)
    a = cv2.GaussianBlur(a, (0, 0), 0.8)
    gy, gx = np.gradient(cv2.GaussianBlur(a, (0, 0), 2))
    shade_ = np.clip(0.78-(gx+gy)*9+(0.5-y)*0.25, 0.35, 1.15)
    g = np.clip(shade_, 0, 1)
    return Image.fromarray(np.dstack([g*255, g*255, g*255, a*255]).astype(np.uint8), 'RGBA')
puffs = [puff(200+k) for k in range(4)]

# ---------- clouds v2 ----------
def cloud2(seed, w=420, hh=250):
    y, x = np.mgrid[0:hh, 0:w].astype(np.float32)
    wx = (fbm(w, hh, 3, 4, .5, seed)-.5)*60; wy = (fbm(w, hh, 3, 4, .5, seed+1)-.5)*40
    nn = fbm(w, hh, 5, 6, .55, seed+2)
    nn = cv2.remap(nn, (x+wx).astype(np.float32), (y+wy).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    e = 1-np.clip(((x/w-.5)/.48)**2+((y/hh-.5)/.45)**2, 0, 1)
    a = np.clip((nn*e*2.1-0.62)*2.6, 0, 1)
    a = cv2.GaussianBlur(a, (0, 0), 1.2)
    gy, gx = np.gradient(cv2.GaussianBlur(a, (0, 0), 4))
    sh = np.clip(0.86-(gx+gy)*14+(1-y/hh)*0.12, 0.55, 1.05)
    rgb = np.dstack([sh, sh, sh*1.02]).clip(0, 1)*255
    return Image.fromarray(np.dstack([rgb, a*255]).astype(np.uint8), 'RGBA')
clouds = [cloud2(s_) for s_ in (31, 32, 33, 34)]

# ---------- sea glint tile ----------
gl = np.zeros((256, 256), np.float32)
rg = np.random.default_rng(77)
for k in range(260):
    x0, y0 = rg.integers(0, 256), rg.integers(0, 256); ln = rg.integers(2, 7)
    cv2.line(gl, (int(x0), int(y0)), (int(x0+ln), int(y0)), float(rg.uniform(.4, 1)), 1, cv2.LINE_AA)
gl = cv2.GaussianBlur(gl, (0, 0), .5)
glint = Image.fromarray(np.dstack([np.full_like(gl, 255), np.full_like(gl, 250), np.full_like(gl, 235), np.clip(gl, 0, 1)*255]).astype(np.uint8), 'RGBA')
# film grain for portraits
grn = np.clip(np.random.default_rng(5).normal(128, 40, (128, 128)), 0, 255).astype(np.uint8)
grain = Image.fromarray(grn)

def uri(b, mime): return 'data:%s;base64,%s' % (mime, base64.b64encode(b).decode())
def pil_bytes(im, fmt='PNG', **kw): b = io.BytesIO(); im.save(b, fmt, **kw); return b.getvalue()
A = {'terrain': uri(open(OUT+'terrain.jpg', 'rb').read(), 'image/jpeg'),
     'landmask': uri(pil_bytes(lm), 'image/png'),
     'metal': uri(pil_bytes(metal, 'JPEG', quality=70), 'image/jpeg'),
     'clouds': [uri(pil_bytes(c), 'image/png') for c in clouds], 'puffs': [uri(pil_bytes(p_), 'image/png') for p_ in puffs],
     'glint': uri(pil_bytes(glint), 'image/png'), 'grain': uri(pil_bytes(grain), 'image/png'), 'cityDef': CITY_DEF}
import json as _j
A.update(_j.load(open(OUT+'portraits.json')))
for k, v in SPR.items(): A[k] = uri(v, 'image/png')
js = 'const ASSETS=' + json.dumps(A) + ';'
open(SRC+'assets.js', 'w').write(js)
print('assets KB', len(js)//1024, {k: len(v)//1024 if isinstance(v, str) else [len(x)//1024 for x in v] for k, v in A.items()})
# separation sanity: lands labelled
lab, n = ndimage.label(land); print('land components', n)
