"""관측 기록 화면의 쪽 번호 읽기 — 「7/34」 (12-20 사용자 지시 「이미지로 된 숫자를 학습해서 페이지를 인식」)

쪽 번호는 꾸민 글꼴이라 Windows 글자 인식으로 읽히지 않음 → 숫자 0~9 의 모양(견본)을 넣어 두고 그림끼리 대조.
- 견본 = 사용자가 보내 준 1~10쪽 캡처의 큰 숫자(TEMPL · 24×24 칸 · 세로 크기를 맞춰 가운데 정렬) · 작은 숫자(전체 쪽수)도 같은 글꼴이라 같은 견본으로 읽음
- 찾는 법: 밝은 바탕에서 아주 어두운 덩어리만 남김(회색 빗금 · 흐린 글자는 빠짐) → 가장 큰 덩어리들 = 지금 쪽 · 그 오른쪽의 0.33~0.62배 높이 덩어리들 = 전체 쪽수
  큰 숫자 아래에 붙은 작은 무늬 글자는 「작은 숫자 높이 × R_BIG」 만큼만 위에서 잘라 떼어 냄
- 확실하지 않으면 None (점수가 낮음 · 1등과 2등이 비슷함 · 쪽 > 전체) — 그때는 예전 방식(넘긴 순서 + 시각)으로 이어 감
"""
import numpy as np
from PIL import Image

N = 24
R_BIG = 2.063          # 큰 숫자 높이 ÷ 작은 숫자 높이 (mkpagenum 이 견본 그림에서 잰 값으로 바꿔 넣음)
DARK = 75            # 이보다 어두운 화소만 숫자로 봄 (숫자 ≈ 24~40 · 빗금 ≈ 90~150 · 바탕 ≈ 209)
DARK_S = 115         # 작은 숫자(전체 쪽수)는 획이 가늘어 낮은 해상도에서 흐려짐 → 조금 덜 어두운 것까지 (큰 숫자 오른쪽에서만 씀 · 빗금은 대부분 이보다 밝음)
MIN_SCORE, MIN_GAP = 0.68, 0.05
TEMPL = {'0': '007e0001ff8007c7c00781e00f01f01f00f01f00f83e00f83e007c3e007c3e007c3e007c3e007c3e007c3e007c3e007c3e007c3e00f81f00f81f00f00f00e00f81c007c38003ff00', '1': '000f00007f0001ff0001ff00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00001f00003e0000fc0000f800', '2': '00fe0003ff800787c00e03e00e03e00c03f00403f00003e00003e00003e00007c0000780000f80001e00003c0000780000700000e01001c02003800007808007ff000ffe000ffc00', '3': '01fe0007ff800f07c00c03e00c03e00803f00003f00003e00003e00007c0000f80007e00007f800007c00003e00001f00001f00001f80001f01801e01801c01c03801f07000ffe00', '4': '0003c00003c00007c0000fc0000fc0001fc0003fc00077c00067c000c7c001c7c00387c00307c00607c00e07c01c07c01807c03807e03ffff83ffff00007e00007c0000f80001f80', '5': '0fffe00fffe00f80000f80000f80000f80000f80000f80001f80001ffe001fff801f87c00003e00003e00001f00001f00001f00001f01801e01803c01c03801e07000fde0003fe00', '6': '007f0001ffc003c1e00780e00f00600f00601f00201e00003e00003e3c003fff803f87c03f03e03f01f03e01f03e01f03e01f03e01f01e01f01e01e00f01c00f038007c70003fe00', '7': '1ffff01ffff01ffff01fffe01800e01801c01801c0000380000380000300000700000600000e00000e00001c00001c0000380000380000300000700000600000e00000e00001c000', '8': '00ff0003ffc007c3e00f81f01f00f81f00f81f00f81f81f81f81f00fe3e007ff8003ff8001ffc003dff00f07f81f01f83e00fc3e007c3e007c3e00783e00701f00e00f81c007ff00', '9': '00fc0003ff000787c00f01c01f01e03e01f03e00f03e00f03e00f83e00f83e00f81f01f81f01f80f83f807fff801fcf80001f00001f00001f01801e01803c01c03801e07000ffe00'}           # '0'~'9' → 16진 글자(24×24 비트)

_T = {}


def _templ():
    if not _T:
        for d, hx in TEMPL.items():
            bits = np.unpackbits(np.frombuffer(bytes.fromhex(hx), dtype=np.uint8))[:N * N].reshape(N, N).astype(np.float32)
            _T[d] = bits / (np.sqrt((bits * bits).sum()) or 1)
    return _T


def comps(mask):
    """붙어 있는 어두운 덩어리들 → [(x0, y0, x1, y1, 점들 배열)] · 어두운 화소가 너무 많으면(밝은 바탕이 아님) None"""
    ys, xs = np.nonzero(mask)
    if len(ys) > 60000:
        return None
    left = set(zip(ys.tolist(), xs.tolist())); out = []
    while left:
        p = left.pop(); st = [p]; pts = [p]
        while st:
            y, x = st.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy, x + dx)
                    if q in left:
                        left.remove(q); st.append(q); pts.append(q)
        a = np.array(pts)
        out.append((int(a[:, 1].min()), int(a[:, 0].min()), int(a[:, 1].max()) + 1, int(a[:, 0].max()) + 1, a))
    return out


def norm(c, hcut=None):
    """덩어리 → 24×24 (세로를 24 로 맞추고 가로는 비율대로 · 가운데) · hcut = 위에서 이만큼만(아래에 붙은 무늬 떼기)"""
    x0, y0, x1, y1, a = c
    if hcut:
        a = a[a[:, 0] < y0 + hcut]
        if not len(a):
            return None
        x0, x1, y1 = int(a[:, 1].min()), int(a[:, 1].max()) + 1, int(a[:, 0].max()) + 1
    g = np.zeros((y1 - y0, x1 - x0), np.uint8); g[a[:, 0] - y0, a[:, 1] - x0] = 255
    w = max(1, min(N, int(round(g.shape[1] * N / g.shape[0]))))
    im = Image.fromarray(g).resize((w, N), Image.BILINEAR)
    out = np.zeros((N, N), np.float32); o = (N - w) // 2
    out[:, o:o + w] = np.asarray(im, np.float32) / 255
    return out


def classify(v):
    """24×24 → (숫자 글자, 점수, 2등과의 차) · 못 읽으면 None"""
    if v is None:
        return None
    n = np.sqrt((v * v).sum())
    if not n:
        return None
    sc = sorted(((float((v * t).sum() / n), d) for d, t in _templ().items()), reverse=True)
    return sc[0][1], sc[0][0], sc[0][0] - sc[1][0]


def find(img):
    """그림(PIL) → (큰 숫자 덩어리들, 작은 숫자 덩어리들, 큰 숫자 높이) · 그런 모양이 없으면 None"""
    g = np.asarray(img.convert('L'))
    if np.median(g) < 150:
        return None
    cs = comps(g < DARK)
    if not cs:
        return None
    cs = [c for c in cs if c[3] - c[1] >= 8]
    if not cs:
        return None
    h = lambda c: c[3] - c[1]
    top = max(cs, key=h); hm = h(top)
    big = sorted((c for c in cs if h(c) > 0.62 * hm and abs(c[1] - top[1]) < 0.25 * hm), key=lambda c: c[0])
    i = big.index(top); a = b = i                                    # 가장 큰 덩어리와 옆으로 이어진 것들만
    while a > 0 and big[a][0] - big[a - 1][2] < 0.5 * hm:
        a -= 1
    while b < len(big) - 1 and big[b + 1][0] - big[b][2] < 0.5 * hm:
        b += 1
    big = big[a:b + 1]; bx1 = big[-1][2]; by0 = min(c[1] for c in big); by1 = max(c[3] for c in big)
    cs2 = comps((g < DARK_S)[:, bx1:]) or []                          # 작은 숫자는 큰 숫자 오른쪽에서 덜 엄격한 기준으로 다시 찾음
    cs = [(c[0] + bx1, c[1], c[2] + bx1, c[3], c[4] + np.array([0, bx1])) for c in cs2 if c[3] - c[1] >= 8 and len(c[4]) >= 0.18 * (c[3] - c[1]) * (c[2] - c[0])]   # 가늘게 비스듬한 빗금 조각은 뺌(칸을 채운 비율이 낮음)
    small = sorted((c for c in cs if 0.33 * hm <= h(c) <= 0.62 * hm and bx1 <= c[0] + 0.1 * hm and c[0] - bx1 < 2.2 * hm and c[1] >= by0 and c[3] <= by1 + 0.1 * hm), key=lambda c: c[0])
    if not small or len(big) > 3 or len(small) > 3:
        return None
    hs = float(np.median([h(c) for c in small]))
    return big, small, hs * R_BIG


def read(img):
    """그림(PIL) → (지금 쪽, 전체 쪽수) · 확실하지 않으면 None"""
    f = find(img)
    if f and f[2] < 75:                                               # 숫자가 작으면(낮은 해상도) 큰 숫자가 75px 쯤 되게 키워 다시 — 작은 숫자의 모양이 뭉개지지 않게
        up = min(4, int(np.ceil(75 / max(1.0, f[2]))))
        f = find(img.resize((img.width * up, img.height * up), Image.LANCZOS)) or f
    if not f:
        return None
    big, small, hb = f; out = []
    for grp, cut in ((big, int(round(hb))), (small, None)):
        s = ''
        for c in grp:
            r = classify(norm(c, cut))
            if not r or r[1] < MIN_SCORE or r[2] < MIN_GAP:
                return None
            s += r[0]
        out.append(int(s))
    page, total = out
    return (page, total) if 1 <= page <= total else None
