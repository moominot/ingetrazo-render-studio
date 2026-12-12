"""Retouches by distance (render_studio/depth_fx.py): fog, depth of field and a new sky, on arrays: no Blender,
# (the pictures here are small, so the strengths are large: a blur of several pixels needs them)
no window. argv: <ingetrazo-src> <render-studio repo> (the first is not needed here)"""
import os, sys
REPO = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.getcwd()
sys.path[:0] = [REPO]
import numpy as np
from render_studio import depth_fx as D

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w)
    if not c: fails.append(w)

H, W = 60, 80
rng = np.random.default_rng(1)
img = rng.integers(0, 256, (H, W, 3), dtype=np.uint8)
near = np.full((H, W), 5.0, np.float32)

# --- the running-sum blur is a real box blur
a = rng.random((9, 11)).astype(np.float32)
naive = np.zeros_like(a)
pad = np.pad(a, 2, mode="edge")
for y in range(9):
    for x in range(11):
        naive[y, x] = pad[y:y + 5, x:x + 5].mean()
ok(np.allclose(D._box(a, 2), naive, atol=1e-5), "box blur of radius 2 = the mean of the 5×5 neighbourhood")
ok(D._box(a, 0) is a, "radius 0 leaves it as it is")

# --- fog
ok(np.array_equal(D.fog(img, near, start=10), img), "fog: what is nearer than the start is untouched")
ok(np.array_equal(D.fog(img, near + 100, amount=0.0), img), "fog: amount 0 changes nothing")
far = np.full((H, W), 500.0, np.float32)
f = D.fog(img, far, color=(1.0, 1.0, 1.0), start=10, thickness=50, amount=1.0)
ok((f == 255).all(), "fog: far away and full amount, it is the fog's colour")
half = D.fog(img, far, color=(1.0, 1.0, 1.0), start=10, thickness=50, amount=0.5)
ok(np.all(half >= img) and np.all(half <= 255) and half.mean() > img.mean(), "fog: half the amount lies between")
sky = np.full((H, W), 1e10, np.float32)
ok(np.array_equal(D.fog(img, sky, amount=1.0), img), "fog: the sky is left as it is")
ok(not np.array_equal(D.fog(img, sky, amount=1.0, sky_fogged=True), img), "…unless asked to fog it too")
ramp = np.tile(np.linspace(0, 200, W, dtype=np.float32), (H, 1))
fr = D.fog(np.zeros((H, W, 3), np.uint8), ramp, color=(1, 1, 1), start=20, thickness=100, amount=1.0).mean(2)[0]
ok(np.all(np.diff(fr) >= 0) and fr[0] == 0, "fog: thicker with distance, never the other way")
fl = D.fog(img.astype(np.float32) / 255, far, amount=0.3)
ok(fl.dtype == np.float32 and fl.max() <= 1.0, "fog: a float picture comes back as float, in range")

# --- depth of field
check = ((np.indices((H, W)).sum(0) % 2) * 255).astype(np.uint8)
chk = np.repeat(check[..., None], 3, 2)
d_far = np.full((H, W), 40.0, np.float32)
ok(D.depth_of_field(chk, d_far, 40.0, 1.0) is chk, "depth of field: all in focus, the picture itself")
ok(D.depth_of_field(chk, d_far, 5.0, 0.0) is chk, "depth of field: strength 0 changes nothing")
blur = D.depth_of_field(chk, d_far, 5.0, 12.0)
ok(blur.astype(float).std() < chk.astype(float).std() * 0.25, "depth of field: what is far from the focus is blurred")
ok(blur.dtype == np.uint8 and blur.shape == chk.shape, "…as the same kind of picture")
ok(abs(float(blur.mean()) - float(chk.mean())) < 4, "…without getting lighter or darker")
# a sharp object in focus in front of a far, blurred background
depth = np.full((H, W), 40.0, np.float32)
depth[20:40, 30:50] = 5.0
scene = np.repeat(check[..., None], 3, 2).copy()
scene[20:40, 30:50] = (200, 30, 30)
out = D.depth_of_field(scene, depth, 5.0, 12.0)
ok(np.array_equal(out[24:36, 34:46], scene[24:36, 34:46]), "depth of field: the object in focus keeps its own pixels")
ok(out[0:10, 0:10].astype(float).std() < scene[0:10, 0:10].astype(float).std() * 0.5, "…and the background beside it is blurred")
bigger = D.depth_of_field(chk, d_far, 5.0, 16.0).astype(float).std()
ok(bigger <= blur.astype(float).std() + 1e-6, "depth of field: more strength, more blur")
skyblur = D.depth_of_field(chk, sky, 5.0, 8.0)
ok(skyblur.astype(float).std() < chk.astype(float).std() * 0.3, "depth of field: the sky counts as very far, not as an error")
ok(np.isfinite(D.coc_px(sky, 5.0, 1.0, W)).all(), "…and its circle of confusion is finite")

# --- the sharp zone
near_f = np.full((H, W), 5.0, np.float32); near_f[:, W // 2:] = 6.0               # a fifth farther than the focus on the right
a0 = D.depth_of_field(chk, near_f, 5.0, 40.0)
a1 = D.depth_of_field(chk, near_f, 5.0, 40.0, zone=0.5)
ok(a0[:, W // 2 + 5:].astype(float).std() < chk.astype(float).std() * 0.6, "sharp zone 0: a fifth beyond the focus is already blurred")
ok(np.array_equal(a1[:, W // 2:], chk[:, W // 2:]), "…a sharp zone of half the distance keeps it sharp")
ok(D.is_neutral({"fog": 0, "dof": 0, "zone": 0.7}) and not D.is_neutral({"dof": 0.3}), "a sharp zone alone is no retouch")

# --- a new sky
sky_rgb = np.full((H, W, 3), (10, 20, 30), np.uint8)
d = np.full((H, W), 12.0, np.float32)
d[:20] = 1e10
n = D.new_sky(img, d, sky_rgb)
ok((n[:17] == (10, 20, 30)).all() and np.array_equal(n[24:], img[24:]), "new sky: the sky is replaced, the rest is as it was")
ok(not np.array_equal(n[19:21], img[19:21]), "…with a soft edge between them")
alpha = np.ones((H, W), np.float32)
alpha[:10] = 0.0
n2 = D.new_sky(img, np.full((H, W), 12.0, np.float32), sky_rgb, alpha=alpha)
ok((n2[:8] == (10, 20, 30)).all(), "new sky: where the render is transparent it counts as sky too")
ok(np.array_equal(D.new_sky(img, near, sky_rgb), img), "new sky: no sky in the picture, nothing changes")

# --- picking the focus
pd = np.full((H, W), 7.0, np.float32)
pd[0, 0] = 1e10
ok(D.pick(pd, 40, 30) == 7.0, "pick: the distance where the user clicks")
ok(D.pick(pd, 1, 1) == 7.0, "pick: a stray pixel does not decide (median of the neighbourhood)")
ok(D.pick(d, 5, 5) is None, "pick: the sky has no distance")
ok(D.pick(pd, -10, 999) == 7.0, "pick: a click outside the picture is taken at its edge")

# --- glass: the depth looks through it, a second depth (every see-through material made opaque) stops at it
def glass_case(h, w):
    see = np.full((h, w), 1e10, np.float32)                # sky all over…
    see[h // 2:, :] = 40.0                                 # …and far ground below
    solid = see.copy()
    solid[h // 6:5 * h // 6, w // 4:3 * w // 4] = 8.0      # a pane 8 m away
    return see, solid
see, solid = glass_case(H, W)
gm = D.glass_mask(see, solid)
ok(gm[H // 6:5 * H // 6, W // 4:3 * W // 4].all() and not gm[:H // 6].any() and not gm[:, :W // 4].any(), "glass: found where the second depth stops short of the first")
ok(not D.glass_mask(see, see).any() and not D.glass_mask(see, None).any(), "glass: none when both depths agree or there is no second one")

GH, GW = 60, 400                                          # wide enough for a blur of several pixels
stripes = np.random.default_rng(3).integers(0, 256, (GH, GW, 3), dtype=np.uint8)   # noise: more blur is always less contrast
gsee, gsolid = glass_case(GH, GW)
dg = D.depth_of_field(stripes, gsee, 8.0, 1.5, solid=gsolid)
dn = D.depth_of_field(stripes, gsee, 8.0, 1.5)
ok(dg[15:45, 120:280].astype(float).std() > dn[15:45, 120:280].astype(float).std(), "depth of field: a pane at the focus is blurred less than what is behind it")
ok(np.isfinite(dg).all(), "…and nothing breaks")

sky_new = np.full((H, W, 3), (240, 120, 40), np.uint8)
base_pic = np.full((H, W, 3), (100, 150, 230), np.uint8)
base_pic[gm] = (190, 215, 240)                             # the glass, lighter than the sky
sky_only = np.full((H, W), 1e10, np.float32)               # the render's depth sees the sky through the pane
res = D.new_sky(base_pic, sky_only, sky_new, solid=np.where(gm, 8.0, 1e10).astype(np.float32))
ok((res[:5, :5] == (240, 120, 40)).all(), "new sky: the open sky is the new one")
inner = (slice(H // 4, 3 * H // 4), slice(W // 3, 2 * W // 3))
ok(not np.array_equal(res[inner], base_pic[inner]) and not (res[inner] == (240, 120, 40)).all(), "new sky: glass in front keeps its own look, taking the new light")
wiped = D.new_sky(base_pic, sky_only, sky_new)
ok((wiped[inner] == (240, 120, 40)).all(), "…where without the second depth it would have been wiped out")
fz = D.fog(img, see, start=1, thickness=10, amount=1.0, color=(1, 1, 1), solid=solid)
ok(fz[inner].astype(float).mean() > img[inner].astype(float).mean(), "fog: glass is fogged by its own distance, though the sky behind is not fogged")

# --- the smaller copy for the live sliders
big = np.repeat(np.repeat(img, 4, 0), 4, 1)
bd = np.full(big.shape[:2], 9.0, np.float32)
bd[:8, :8] = 1e10
sm, sd, k = D.shrink(big, bd, max_width=100)
ok(k == 4 and sm.shape == (H, W, 3) and sd.shape == (H, W), "shrink: whole-number steps down to the width asked")
ok(np.array_equal(sm, img), "…the picture averaged")
ok(sd[0, 0] >= D.SKY and sd[5, 5] == 9.0, "…the depth taken as it is, never averaged with the sky")
ok(D.shrink(img, near, 1200)[2] == 1 and D.shrink(img, near, 1200)[0] is img, "shrink: a small picture is left alone")

print(f"\n{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
