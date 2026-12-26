"""Turn the game's 640x480 menu backgrounds into one clean 16:9 background at 4x."""

import cv2
import numpy as np

# Frames of DATA/MENUS/*.GRL used here, with the SHA-256 of their RGBA pixels in
# the Steam version. Another build or a modded archive would give different art.
SOURCES = {
    ("OPTIONS", 0): "7d8710f9d898fa5f492f1216d67c9a493906e5ecd9d3d3736e55fd729d79c1e3",
    ("OPTIONS", 1): "749e3e3aef30cff9985553b01bc052e4bfea7516b0c2e8096a348fd31e166fc5",
    ("GAMEOPTIONS", 1): "0b805f64e9206135c451be16a33f2b550ff00d1c9f335a466bd86c7d13fc87e3",
    ("DIFICULTAD", 0): "1243a482db29e82595a61ebc6ce830626f495d99be75862e00ebaf2002fd95c2",
    ("TUTORIALLISTA", 0): "abec3c7371f041b286b637223df34d7d68993c1a588d766521fc4061d008c64c",
    ("SOUNDOPTS", 0): "c2c01f9ff823d3ceb6865d6b1327f6fb051cf91c930e2bdf794d8247c4aca10d",
}
MODELS = {
    "general": (
        "realesr-general-x4v3.pth",
        "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292",
    ),
    "swinir": (
        "002_lightweightSR_DIV2K_s64w8_SwinIR-S_x4.pth",
        "09fad24e32ae62722e1a055efde9921328f4137981bab0a42a4a3a806306c58e",
    ),
}


def descan(a):
    """Remove the scan lines drawn into the art"""
    return cv2.sepFilter2D(
        a.astype(np.float32),
        -1,
        np.array([1.0]),
        np.array([0.25, 0.5, 0.25]),
        borderType=cv2.BORDER_REFLECT_101,
    )


def u8(a):
    return np.clip(a, 0, 255).astype(np.uint8)


def clean(frames):
    """Combine the screens (BGR) into one 640x480 background without lettering"""
    O, O1, G1, D, T, S = [descan(frames[k]) for k in SOURCES]
    # base: Options on top (no ghost lettering), Game Options (in game) below; soft join
    y = np.arange(480, dtype=np.float32)[:, None, None]
    a = np.clip((y - 100) / 18, 0, 1)
    out = O * (1 - a) + G1 * a

    def patch(src, x0, y0, x1, y1, pad=3):
        """paste with the offset at the border removed (membrane blend)"""
        X0, Y0, X1, Y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
        d = (out - src)[Y0:Y1, X0:X1].copy()
        h, w = d.shape[:2]
        f = d.copy()
        f[pad:-pad, pad:-pad] = 0
        for _ in range(1500):
            b = cv2.blur(f, (3, 3))
            f[pad:-pad, pad:-pad] = b[pad:-pad, pad:-pad]
        out[y0:y1, x0:x1] = (src[Y0:Y1, X0:X1] + f)[pad:-pad, pad:-pad]

    patch(O1, 96, 212, 346, 238)
    patch(O1, 354, 212, 538, 238)
    patch(O, 96, 249, 210, 276)
    patch(S, 354, 254, 538, 276, 1)

    # title
    def ink(a, k):
        L = a.mean(2)
        bg = cv2.blur(L, (61, 41))
        m = (L > 112) | (L < 40)
        z = np.zeros_like(m)
        z[30:88, 148:504] = m[30:88, 148:504]
        z = cv2.morphologyEx(z.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
        return cv2.dilate(z, np.ones((k, k))) > 0

    hole = ink(O, 11)
    for s in (D, T):
        ok = hole & ~ink(s, 11)
        out[ok] = s[ok]
        hole &= ~ok
    inp = cv2.inpaint(u8(out), hole.astype(np.uint8) * 255, 4, cv2.INPAINT_TELEA).astype(np.float32)
    low = cv2.GaussianBlur(inp, (0, 0), 5)
    # paper grain: same spectrum as clean paper, random phase (no visible repeats)
    src = (O[92:122, 60:180] - cv2.GaussianBlur(O[92:122, 60:180], (0, 0), 4)).mean(2)
    mag = np.abs(np.fft.fft2(src, (480, 640)))
    rng = np.random.default_rng(2)
    n = np.fft.ifft2(mag * np.exp(1j * np.angle(np.fft.fft2(rng.standard_normal((480, 640)))))).real
    tile = (n / n.std() * src.std())[..., None].astype(np.float32)
    f = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1.5)[..., None]
    flat = inp * (1 - f) + (low + tile * 0.9) * f
    return u8(flat)


def widen(flat):
    """Extend 640x480 to 854x480 with paper taken from the picture itself"""
    A = flat.astype(np.float32)
    H, W = 480, 640
    N = 107
    WW = W + 2 * N
    yy = np.arange(H)
    cl = np.full(H, 30)
    cr = np.where(yy < 338, 612, 506)
    out = np.zeros((H, WW, 3), np.float32)
    hole = np.zeros((H, WW), bool)
    srcs = np.zeros_like(out)
    P2 = A[112:350, 512:626]  # cracked paper, right side
    P1 = A[16:290, 16:130]  # stained paper, left side

    def stack(parts, fade):
        S = np.zeros((H, N, 3), np.float32)
        w = np.zeros((H, 1, 1), np.float32)
        for p, y0 in parts:
            h = min(p.shape[0], H - y0)
            i = np.arange(h, dtype=np.float32)
            k = np.ones(h, np.float32)
            if y0 > 0:
                k = np.minimum(k, (i + 1) / fade)
            if y0 + h < H:
                k = np.minimum(k, (h - i) / fade)
            k = k[:, None, None]
            S[y0 : y0 + h] += p[:h, :N] * k
            w[y0 : y0 + h] += k
        return S / np.maximum(w, 1e-6)

    hf = lambda p: p - cv2.GaussianBlur(p, (0, 0), 30) + np.array([62, 86, 97], np.float32)  # even out tone
    P1, P2 = hf(A[12:300, 14:130]), hf(A[104:352, 512:632])
    P3 = hf(A[352:470, 392:506])
    SL = stack([(P2[:, ::-1], 0), (P3[::-1, ::-1], 224), (P1[::-1][30:200], 318)], 24)
    SR = stack([(P1[:, ::-1], 0), (P2[::-1], 262)], 26)
    for S, x0, x1 in ((SL, 40, 250), (SR, 400, 330)):  # torn borders, faded into the paper
        k = np.clip((20 - np.arange(H)) / 8, 0, 1)[:, None, None]
        S[:] = S * (1 - k) + hf(A[:, x0 : x0 + N]) * k
        k = np.clip((np.arange(H) - 458) / 8, 0, 1)[:, None, None]
        S[:] = S * (1 - k) + hf(A[:, x1 : x1 + N]) * k
    for r in yy:
        a, b = cl[r], cr[r]
        out[r, :a] = A[r, :a]
        out[r, a + N : b + N] = A[r, a:b]
        out[r, b + 2 * N :] = A[r, b:]
        srcs[r, a : a + N] = SL[r]
        srcs[r, b + N : b + 2 * N] = SR[r]
        hole[r, a : a + N] = 1
        hole[r, b + N : b + 2 * N] = 1
    srcs[~hole] = 0

    def membrane(hole, out, srcs):
        k = np.ones((3, 3), np.uint8)
        h8 = hole.astype(np.uint8)
        ring = ~hole & (cv2.dilate(h8, k) > 0)
        inner = hole & (cv2.erode(h8, k) == 0)

        def edge(img, m):  # mean over the known side only, smoothed along the edge
            q = m.astype(np.float32)
            return cv2.blur(img * q[..., None], (5, 15)) / np.maximum(cv2.blur(q, (5, 15)), 1e-4)[..., None]

        f = np.where(
            ring[..., None],
            edge(out, ~hole & (cv2.dilate(h8, k, iterations=3) > 0))
            - edge(srcs, hole & (cv2.erode(h8, k, iterations=3) == 0)),
            0,
        )
        q = ring.astype(np.float32)
        acc = np.zeros_like(f)
        wt = np.zeros(q.shape, np.float32)
        for s in (4, 8, 16, 32, 64):
            c = 0.25 ** np.log2(s)
            acc += c * cv2.GaussianBlur(f, (0, 0), s)
            wt += c * cv2.GaussianBlur(q, (0, 0), s)
        g = np.where(hole[..., None], acc / np.maximum(wt, 1e-6)[..., None], f)
        for _ in range(400):
            g = np.where(hole[..., None], cv2.blur(g, (3, 3)), g)
        return g.astype(np.float32)

    g = membrane(hole, out, srcs)
    res = np.where(hole[..., None], srcs + g, out)
    # soften the join by a pixel or so
    m = hole.astype(np.uint8)
    e = cv2.dilate(m, np.ones((3, 3))) - cv2.erode(m, np.ones((3, 3)))
    bl = cv2.GaussianBlur(res, (3, 3), 0)
    res = np.where(e[..., None] > 0, bl, res)
    res = np.clip(res, 0, 255).astype(np.uint8)
    return res


def load_model(path, device):
    import torch
    from spandrel import ModelLoader

    state = torch.load(path, map_location="cpu", weights_only=True)
    return ModelLoader().load_from_state_dict(state).eval().to(device)


def predict(model, picture, device):
    """4x prediction (BGR in and out), in overlapping tiles to bound the memory"""
    import torch

    x = torch.from_numpy(picture[..., ::-1].copy()).permute(2, 0, 1)[None].float() / 255
    x = torch.nn.functional.pad(x, (32, 32, 32, 32), "reflect")
    H, W = x.shape[2:]
    out = torch.zeros(3, 4 * H, 4 * W)
    with torch.inference_mode():
        for y in range(32, H - 32, 160):
            for q in range(32, W - 32, 160):
                y1, q1 = min(H, y + 192), min(W, q + 192)
                t = x[:, :, y - 32 : y1, q - 32 : q1]
                ph, pw = -t.shape[2] % 8, -t.shape[3] % 8
                p = model(torch.nn.functional.pad(t, (0, pw, 0, ph), "replicate").to(device))[0].cpu()
                h, w = min(160, H - 32 - y), min(160, W - 32 - q)
                out[:, 4 * y : 4 * (y + h), 4 * q : 4 * (q + w)] = p[:, 128 : 128 + 4 * h, 128 : 128 + 4 * w]
    out = out[:, 128:-128, 128:-128].clamp(0, 1)
    if not torch.isfinite(out).all():
        raise ValueError("Non-finite model output")
    return (out * 255).round().byte().permute(1, 2, 0).numpy()[..., ::-1]
