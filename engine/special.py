"""SPECIAL 키보 감지 (12-20 사용자 지시 「화면에 SPECIAL 키보 아이콘이 보이면 화면 가운데 안내 + 알림음」)

게임은 SPECIAL 키보(specialqibo)가 일정 거리 안에 들어오면 화면에 무지개 토끼 아이콘(게임 자료 tex_icon_mapnode_specialqibo_sprite · 아래에 「53m」 거리)을 띄움.
미니맵 위치 찾기와 따로, 게임 화면 전체를 0.4초마다 한 번 받아 그 아이콘을 찾음 — 화면에 그려진 그림만 보고 게임 프로세스에는 접근하지 않음.

찾는 법(numpy · PIL 만):
  1. 화면을 가로 WORK_W 화소로 줄임(아이콘 가로 ≈ 화면 가로의 2% → 줄인 뒤 약 24화소)
  2. 색으로 후보 고르기: 몸통(파랑 ~ 보라) 화소가 모인 네모 바로 아래에 받침(주황 ~ 노랑) 화소가 있는 자리
  3. 후보마다 아이콘 그림과 맞춰 봄(크기 몇 가지 · 자리 ±2화소 · 아이콘 모양 안쪽만 · 색 3채널 상관) → 점수 THR 이상이면 「보임」
  4. 연달아 NEED 번 보이면 알림 한 번 — 아이콘이 QUIET 초 넘게 안 보인 뒤 다시 보여야 또 알림(같은 키보에 계속 울리지 않게)

「진귀한 키보」(12-29 사용자 지시 · 게임 자료 world_filter_mark 9910 · tex_icon_mapnode_1001 · 물음표 표시 · 아래에 「22m」 거리)도 같은 길로 찾음 — 후보 고르기(_first_rare)와 아이콘 그림만 다르고,
연달아 본 수 · 알린 자리는 따로 셈(_K). 알림 스위치는 SPECIAL 키보와 하나.

「SPECIAL」 글자(몬스터 이름 위 · 물결치는 무지개 글자)는 모양 대신 색 배치(왼쪽 민트 · 오른쪽 보라 · 둘레에는 그 색 없음)로 찾음(_text) — 받은 화면 5장 기준이라 Beta.
"""
import os, threading, time
import numpy as np
from PIL import Image

WORK_H = 420           # 줄인 화면의 세로는 이 값 이상(정수 배로만 줄임 — 1080 → 540 · 1440 → 480 · 2160 → 432 · 720 은 그대로)
ICON_FRAC = 0.0375     # 아이콘 가로 / 화면 세로 (받은 화면 3장에서 잼 — 16:9 · 21:9 모두 세로에 비례)
SCALES = (0.62, 0.70, 0.78, 0.86, 0.93, 1.00, 1.09, 1.19)   # 화면 배율 설정 · 잰 값 오차 · 12-21 아래로 넓힘: 멀리(92m) 있는 아이콘은 가까울 때(13 ~ 53m)의 약 0.7 배 크기(사용자 화면 · 0.84 까지만 보다 놓침)
THR = 0.70             # 맞춤 점수 문턱 (test_special.py: 아이콘 있는 화면 0.8 이상 · 없는 화면 0.45 이하) — 12-21 0.62 → 0.70(오탐 줄이기)
NEED = 3               # 연달아 이만큼 보여야 알림 — 12-21 2 → 3(약 1.2초)
JUMP = 0.22            # 연달아 본 자리가 이만큼(화면 세로 대비) 넘게 튀면 처음부터 다시 셈
TEXT_ALERT = False     # 12-21 사용자 지시(오탐이 너무 많음): 「SPECIAL」 글자(색 배치만 봄)로는 알리지 않음 — 아이콘으로만
NUM_BAND = (0.05, 0.50)   # 아이콘 아래 거리 숫자(「53m」 흰 글자) 칸의 흰 화소 비율 — 받은 화면 4장 0.11 ~ 0.14 · 숫자가 없으면 0 · 흰 바탕이면 1 쪽
LAST = {'num': 0.0, 'icon': 0.0}   # 마지막 판정 근거(로그용)
QUIET = 45.0           # 이만큼 안 보인 뒤 다시 보이면 또 알림(초)
NEAR = 100.0           # 12-21 사용자 지시(같은 키보로 또 울림 막기): 알렸던 때의 내 위치에서 이만큼(m) 안이면 QUIET 가 지나 다시 보여도 같은 키보로 보고 안 알림
NEAR_KEEP = 20 * 60.0  # 알린 자리를 기억하는 시간(초) — 그 뒤에는 같은 자리라도 다시 알림(잡거나 사라진 뒤 새로 생겼을 수 있음)
# 진귀한 키보(12-29): 물음표 아이콘 tex_icon_mapnode_1001 — 위 띠 파랑 · 가운데 어두움 · 아래 띠 청록으로 후보를 고르고 아이콘 그림과 맞춤
RC = (8, 110, 4, 0.55, 0.5, 0.7)          # 후보 색 기준: 파랑 - 빨강 · 어두움 최대 밝기 · 초록 - 빨강 · 그 색이 차지할 비율(위 · 가운데 · 아래)
RARE_F = (1.12, 0.96, 0.82, 0.70)         # 맞춰 볼 크기 (SPECIAL 아이콘 가로 대비)
RARE_THR = 0.76        # 맞춤 점수 문턱
RARE_HINT = 0.74       # 이 점수 이상이면 잠깐 자주 살핌
RARE_NUM = 0.04        # 거리 숫자 칸의 흰 화소 비율 최소
RLAST = {'num': 0.0, 'icon': 0.0}
RARE_FULL = 6          # 자세히 볼 후보 수
PERIOD = 0.4           # 살피는 간격(초)
FAST = 0.1             # 아이콘 비슷한 것이 보인 직후의 간격(초)
HINT = 0.65            # 이 점수 이상이면 잠깐 자주 살핌
FAST_FOR = 1.5         # 자주 살피는 시간(초)
MIN_SEEN = 0.3         # NEED 번 연속이어도 이만큼(초)은 보여야 알림
STRONG = 0.80          # 이 점수 이상이 2번 연속이면 더 빨리 알림
MIN_STRONG = 0.15      # 그때 최소로 보인 시간(초)
MAX_CAND = 16          # 색으로 고른 후보 수
FULL = 4               # 그중 크기를 바꿔 가며 자세히 볼 수

_SRC = []              # 아이콘 원본(RGBA · 여백 자름)
_T = {}                # 본 {가로: (화소(평균 뺌 · 정규화), mask, 세로)}
_S = {'on': False, 'thread': None, 'seen': 0, 'last': 0.0, 'alerted': False, 'hits': 0, 'alerts': 0, 'ms': 0.0, 'n': 0, 'best': 0.0, 'err': ''}
_R = {'seen': 0, 'last': 0.0, 'alerted': False, 'hits': 0, 'alerts': 0, 'best': 0.0}   # 진귀한 키보 쪽 상태
_K = {'sp': _S, 'rare': _R}


def _load(here):
    if _SRC:
        return
    import base64, io
    a, b = (Image.open(io.BytesIO(base64.b64decode(p))).convert('RGBA') for p in (ICON_PNG, RARE_PNG))
    _SRC[:] = [a.crop(a.getbbox()), b.crop(b.getbbox())]


def _tmpl(w, kind='sp'):
    t = _T.get((kind, w))
    if t is None:
        im = _SRC[kind == 'rare']; h = max(8, int(round(w * im.height / im.width)))
        a = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32); m = a[:, :, 3] > 150
        v = a[:, :, :3][m]; v = v - v.mean(0); v = v / (float(np.sqrt((v * v).sum())) or 1.0)
        t = _T[kind, w] = (v, m, h)
    return t


def _cands(a, base):
    """a = 줄인 화면(높이, 가로, 3 · uint8) · base = 거기서의 아이콘 가로 → 후보 가운데 자리 [(cx, cy)] — 몸통 색(파랑 ~ 보라) 네모 + 바로 아래 받침 색(주황 ~ 노랑)"""
    r = a[:, :, 0].astype(np.int16); g = a[:, :, 1].astype(np.int16); b = a[:, :, 2].astype(np.int16)
    body = (b > 150) & (b - r > 25) & (b - g > 15) & (r > 60)
    warm = (r > 165) & (g > 90) & (g < 240) & (r - b > 45) & (r >= g)   # 받침(주황 ~ 노랑) — 작은 화면 · 영상 압축에서는 색이 빠지므로 넉넉하게
    bw = max(4, int(round(base * 0.62))); bh = max(5, int(round(bw * 1.15))); ph = max(2, int(round(bw * 0.5)))

    def box(m, hh, ww):
        s = np.zeros((m.shape[0] + 1, m.shape[1] + 1), np.int32); s[1:, 1:] = m.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
        return s[hh:, ww:] - s[:-hh, ww:] - s[hh:, :-ww] + s[:-hh, :-ww]
    B = box(body, bh, bw); Wm = box(warm, ph, bw)
    H = min(B.shape[0], Wm.shape[0] - bh)
    if H <= 0:
        return []
    sc = (B[:H] >= bh * bw * 0.30) & (Wm[bh:bh + H, :B.shape[1]] >= max(2, ph * bw * 0.06))
    ys, xs = np.nonzero(sc)
    if not len(ys):
        return []
    val = B[ys, xs] + 3 * Wm[ys + bh, xs]
    out = []
    for i in np.argsort(-val)[:4000]:
        cx = int(xs[i]) + bw // 2; cy = int(ys[i]) + (bh + ph) // 2
        if any(abs(cx - x) < bw and abs(cy - y) < bh for x, y in out):
            continue
        out.append((cx, cy))
        if len(out) >= MAX_CAND:
            break
    return out


def _first_rare(a, base):
    """진귀한 키보 아이콘 후보 → [(점수, x, y, 가로)] — 큰 크기는 반으로 줄인 그림에서 · 작은 크기는 그대로"""
    L = []
    for p in (2, 1):
        fs = [f for f in RARE_F if (2 if base * f >= 14 else 1) == p]
        if not fs:
            continue
        L += _scan_rare(a if p == 1 else np.asarray(Image.fromarray(a).reduce(2), np.uint8), base, p, fs)
    out = []
    for c in sorted(L, reverse=True):
        if any(abs(c[1] - o[1]) < base * 0.3 and abs(c[2] - o[2]) < base * 0.3 for o in out):
            continue
        out.append(c)
        if len(out) >= RARE_FULL:
            break
    return [_match(a, c[1], c[2], c[3], 3, 'rare') + (c[3],) for c in out]


def _scan_rare(q, base, p, fs):
    """q = 살필 그림(uint8 · p 배 줄인 것) → 색 배치가 맞는 자리마다 아이콘 그림과 맞춘 점수 [(점수, x, y, 가로)] (자리 · 가로는 줄이기 전 기준)"""
    r = q[:, :, 0].astype(np.int16); g = q[:, :, 1].astype(np.int16); b = q[:, :, 2].astype(np.int16); H, W = r.shape
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)

    def integ(m):
        s = np.zeros((H + 1, W + 1), np.int32); s[1:, 1:] = m.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32); return s
    blue = integ((b - r > RC[0]) & (b >= g) & (b > 60)); dark = integ((mx < RC[1]) & (mx - mn < 45)); teal = integ((g - r > RC[2]) & (g > 80) & (g - b < 60))
    fl = q.reshape(-1, 3).astype(np.float32); L = []
    for f in fs:
        w = int(round(base * f / p)); tv, m, h = _tmpl(w, 'rare'); ny, nx = H - h, W - w
        if ny <= 0 or nx <= 0:
            continue
        ww = max(3, int(round(w * 0.6))); th = max(2, int(round(w * 0.24))); dw = max(3, int(round(w * 0.44))); cx = (w - ww) // 2; dx = (w - dw) // 2

        def box(s, y, x, hh, kw):
            return s[y + hh:y + hh + ny, x + kw:x + kw + nx] - s[y:y + ny, x + kw:x + kw + nx] - s[y + hh:y + hh + ny, x:x + nx] + s[y:y + ny, x:x + nx]
        ok = (box(blue, 0, cx, th, ww) >= RC[3] * th * ww) & (box(dark, dx, dx, dw, dw) >= RC[4] * dw * dw) & (box(teal, w - th, cx, th, ww) >= RC[5] * th * ww)
        ys, xs = np.nonzero(ok)
        if not len(ys):
            continue
        my, mx_ = np.nonzero(m); off = my * W + mx_; at = ys * W + xs
        for k in range(0, len(at), 4000):
            v = fl[at[k:k + 4000, None] + off]; v -= v.mean(1, keepdims=True)
            s = np.einsum('nkc,kc->n', v, tv) / np.maximum(np.sqrt((v * v).sum((1, 2))), 1e-3)
            for n in np.argsort(-s)[:RARE_FULL * 4]:
                L.append((float(s[n]), (int(xs[k + n]) + w // 2) * p, (int(ys[k + n]) + h // 2) * p, int(round(base * f))))
    return L


def _match(a, cx, cy, w, R, kind='sp'):
    """(cx, cy) 둘레 ±R 화소를 한꺼번에 맞춰 봄 → (가장 높은 점수, 그 자리 x, y)"""
    tv, m, h = _tmpl(w, kind); H, W = a.shape[:2]
    x0 = max(0, cx - w // 2 - R); y0 = max(0, cy - h // 2 - R); x1 = min(W, cx - w // 2 + R + w); y1 = min(H, cy - h // 2 + R + h)
    if x1 - x0 < w or y1 - y0 < h:
        return -1.0, cx, cy
    v = np.lib.stride_tricks.sliding_window_view(a[y0:y1, x0:x1], (h, w), axis=(0, 1))      # (ny, nx, 3, h, w)
    p = v[:, :, :, m].astype(np.float32)                                                      # (ny, nx, 3, K)
    p = p - p.mean(3, keepdims=True)
    n = np.sqrt((p * p).sum((2, 3)))
    s = np.einsum('yxck,kc->yx', p, tv) / np.maximum(n, 1e-3)
    i = int(s.argmax()); iy, ix = divmod(i, s.shape[1])
    return float(s[iy, ix]), x0 + ix + w // 2, y0 + iy + h // 2


TEXT_H = (0.020, 0.027, 0.036, 0.048, 0.064)   # 「SPECIAL」 글자 네모 높이 / 화면 세로 (멀면 작고 가까우면 큼 — 받은 화면 5장: 0.026 ~ 0.050)
TEXT_MIN = (0.20, 0.24, 0.05)                   # 왼쪽 1/3 의 민트색 · 오른쪽 1/3 의 보라색 최소 비율 · 반대쪽에 섞여도 되는 최대 비율


def _text(a):
    """몬스터 이름 위의 「SPECIAL」 글자: 글자가 물결쳐 모양은 못 맞추므로 색 배치로 찾음 — 왼쪽은 민트(청록) · 오른쪽은 보라 · 사이에 흰 글자,
    그리고 그 색이 글자 둘레에만 있음(바로 위 · 아래 띠에는 거의 없음 — 넓은 풍경 · 이펙트를 거름)
    받은 화면 5장: 왼쪽 민트 0.24 ~ 0.69 · 오른쪽 보라 0.30 ~ 0.53 · 반대쪽은 0.01 이하 → (점수, cx, cy) (점수 1 이상이면 「보임」)"""
    a = a[::2, ::2]; H, W = a.shape[:2]                              # 색 덩어리만 보므로 화소를 하나 건너 봄(빠르게)
    r = a[:, :, 0].astype(np.int16); g = a[:, :, 1].astype(np.int16); b = a[:, :, 2].astype(np.int16)
    mint = (g > 150) & (g - r > 25) & (g >= b - 25)
    vio = (b > 170) & (r > 130) & (b - g > 30) & (r - g > 5)
    wh = (r > 195) & (g > 195) & (b > 195)

    def integ(m):
        s = np.zeros((H + 1, W + 1), np.int32); s[1:, 1:] = m.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32); return s
    Im, Iv, Iw = integ(mint), integ(vio), integ(wh)
    best = (0.0, 0, 0)
    for fh in TEXT_H:
        h = max(4, int(round(fh * H))); t = max(3, int(round(h * 0.9))); w = 3 * t; e = max(2, h // 2)   # 네모 = 가로 3칸 × 높이 h · 위아래 띠 높이 e
        ny, nx = H - h - 2 * e + 1, W - w + 1
        if ny <= 0 or nx <= 0:
            continue

        def box(I, x0, ww, y0, hh):   # (y0, x0) 에서 시작하는 ww × hh 네모의 합 — 모든 자리에서 한꺼번에
            return I[y0 + hh:y0 + hh + ny, x0 + ww:x0 + ww + nx] - I[y0:y0 + ny, x0 + ww:x0 + ww + nx] - I[y0 + hh:y0 + hh + ny, x0:x0 + nx] + I[y0:y0 + ny, x0:x0 + nx]
        n = t * h
        mL, mR = box(Im, 0, t, e, h), box(Im, 2 * t, t, e, h); vL, vR = box(Iv, 0, t, e, h), box(Iv, 2 * t, t, e, h); wA = box(Iw, 0, w, e, h)
        ok = (mL >= TEXT_MIN[0] * n) & (vR >= TEXT_MIN[1] * n) & (mR <= TEXT_MIN[2] * n) & (vL <= TEXT_MIN[2] * n) & (wA >= 0.015 * 3 * n) & (wA <= 0.45 * 3 * n)
        # 12-20 오탐(사용자 화면): 오른쪽 편성 칸(청록 체력 막대 + 흰 막대 + 보라 머리 초상)이 「왼쪽 민트 · 오른쪽 보라」로 보였음 → 그 칸(오른쪽 끝에서 화면 세로의 22.5% 안 · 세로 15 ~ 47%)에 가운데가 있는 네모는 글자로 안 봄(아이콘 감지는 그대로)
        cxs = np.arange(nx) + w // 2; cys = np.arange(ny) + e + h // 2
        ok &= ~((cxs[None, :] > W - 0.225 * H) & (cys[:, None] > 0.15 * H) & (cys[:, None] < 0.47 * H))
        if not ok.any():
            continue
        ys, xs = np.nonzero(ok)
        # 위 · 아래 띠(네모 폭 × e)에 같은 색이 안쪽의 1/4 이하
        up = box(Im, 0, w, 0, e)[ys, xs] + box(Iv, 0, w, 0, e)[ys, xs]; dn = box(Im, 0, w, e + h, e)[ys, xs] + box(Iv, 0, w, e + h, e)[ys, xs]
        inn = (mL + vR)[ys, xs].astype(np.float32) / (2 * n); out = np.maximum(up, dn).astype(np.float32) / (w * e)
        sc = np.where(out <= inn * 0.25, np.minimum(mL[ys, xs] / (TEXT_MIN[0] * n), vR[ys, xs] / (TEXT_MIN[1] * n)), 0.0)
        i = int(sc.argmax())
        if sc[i] > best[0]:
            best = (float(sc[i]), (int(xs[i]) + w // 2) * 2, (int(ys[i]) + e + h // 2) * 2)
    return best


def _num(a, cx, cy, iw, white=185):
    """아이콘 바로 아래의 거리 숫자(「53m」 · 흰 글자)가 있는지 — a = 줄인 화면 · (cx, cy) = 아이콘 가운데 · iw = 아이콘 가로(화소)
    아이콘 가운데에서 0.5 ~ 1.7 iw 아래 · 가로 ±0.6 iw 안에서 높이 0.4 iw 띠를 내려 가며 흰 화소 비율이 가장 높은 값 (화면 비율에 따라 숫자 높이가 다름)"""
    H, W = a.shape[:2]; x0 = max(0, int(cx - iw * 0.6)); x1 = min(W, int(cx + iw * 0.6) + 1); bh = max(3, int(round(iw * 0.4)))
    y0 = int(cy + iw * 0.5); y1 = min(H, int(cy + iw * 1.7) + 1)
    if x1 - x0 < 4 or y1 - y0 < bh:
        return 0.0
    r = a[y0:y1, x0:x1]; wh = (r.min(2) > white).mean(1)                 # 줄마다 흰 화소 비율
    c = np.concatenate(([0.0], np.cumsum(wh)))
    return float(((c[bh:] - c[:-bh]) / bh).max())


def detect(img, here=None, text=True, num=True, kind='sp'):
    """img = 게임 화면(PIL RGB) → (보임?, 점수, (x, y) 화면 비율 자리 또는 None) — 점수: 아이콘이면 0 ~ 1 · 「SPECIAL」 글자로 찾았으면 음수 · text=False 면 글자는 안 봄
    num=True(기본): 아이콘 모양이 맞아도 바로 아래에 거리 숫자가 없으면 「안 보임」(2단계 확인 · 12-21)"""
    _load(here or os.path.dirname(os.path.abspath(__file__)))
    W0, H0 = img.size
    if W0 < 640 or H0 < 360:
        return False, 0.0, None
    k = max(1, H0 // WORK_H)
    if k == 1 and H0 > 640:                                        # 정수 배로 못 줄이는 크기(900p 창 등)는 세로 540 으로 맞춤
        k = H0 / 540.0; a = np.asarray(img.resize((int(round(W0 / k)), 540), Image.BILINEAR), np.uint8)
    else:
        a = np.asarray(img.reduce(k) if k > 1 else img, np.uint8)
    base = ICON_FRAC * H0 / k; w0 = int(round(base)); R = max(3, int(round(base * 0.22)))
    p = 2 if base >= 14 else 1                                    # 후보 고르기는 한 번 더 성기게(화소를 하나 건너) — 여기가 가장 오래 걸림
    cs = []                                                        # 후보: 가까울 때 크기 + 멀 때 크기(0.7 배) 두 번 찾아 합침
    for f in (1.0, 0.7) if kind == 'sp' else ():
        for cx, cy in _cands(a[::p, ::p], base * f / p):
            if not any(abs(cx - x) < 2 and abs(cy - y) < 2 for x, y in cs):
                cs.append((cx, cy))
    first = sorted((_match(a, cx * p, cy * p, w0, R) + (w0,) for cx, cy in cs), reverse=True)[:FULL] if kind == 'sp' else _first_rare(a, base)
    best = 0.0; at = None; bxy = (0, 0); bw = w0; R2 = max(2, int(round(base * 0.12)))
    for s, cx, cy, w1 in first:
        for sc in SCALES:
            w = int(round(base * sc))
            if w != w0 or kind != 'sp':
                s2, x2, y2 = _match(a, cx, cy, w, R2, kind)
                if s2 > s:
                    s, cx, cy, w1 = s2, x2, y2, w
        if s > best:
            best = s; at = (cx / a.shape[1], cy / a.shape[0]); bxy = (cx, cy); bw = w1
    if kind == 'rare':
        n = _num(a, bxy[0], bxy[1], bw, 165) if best >= RARE_THR else 0.0; RLAST['icon'] = best; RLAST['num'] = n
        return best >= RARE_THR and (not num or n >= RARE_NUM), best, at
    LAST['icon'] = best; LAST['num'] = _num(a, bxy[0], bxy[1], bw) if best >= THR else 0.0   # 숫자 칸은 맞은 아이콘 크기 기준
    if best >= THR and (not num or NUM_BAND[0] <= LAST['num'] <= NUM_BAND[1]):
        return True, best, at
    ts, tx, ty = _text(a) if text else (0.0, 0, 0)                 # 아이콘이 없으면 「SPECIAL」 글자
    if ts >= 1.0:
        return True, -ts, (tx / a.shape[1], ty / a.shape[0])     # 글자로 찾았으면 점수를 음수로(구분용)
    return False, best, at


DIR8 = ('오른쪽', '오른쪽 아래', '아래', '왼쪽 아래', '왼쪽', '왼쪽 위', '위', '오른쪽 위')


def direction(at, w, h):
    """at = 아이콘 자리(화면 비율) → (각도(도 · 오른쪽 0 · 시계 방향 · 화면 가운데에서 본 방향) 또는 None, 이름) — 12-20 사용자 지시 「어느 쪽에서 떴는지 같이 표시」
    화면 가운데(캐릭터 둘레 · 화면 세로의 9% 안)면 각도 None · '가운데' · 자리를 모르면 None"""
    if not at:
        return None
    import math
    dx = (at[0] - 0.5) * w; dy = (at[1] - 0.5) * h
    if math.hypot(dx, dy) < 0.09 * h:
        return None, '가운데'
    deg = math.degrees(math.atan2(dy, dx)) % 360
    return deg, DIR8[int((deg + 22.5) // 45) % 8]


def dir_lines(d, kind='sp'):
    """알림 띠 글자 — 둘째 줄의 탭 앞부분은 강조해서 그림(toast.render_sp)"""
    nm = '진귀한 키보' if kind == 'rare' else 'SPECIAL 키보'
    if not d:
        return [f'{nm} 감지', f'주변에 {nm}가 나타났습니다'], None
    if d[0] is None:
        return [f'{nm} 감지', '화면 가운데\t부근에 나타났습니다'], None
    return [f'{nm} 감지', f'{d[1]}\t방향에 나타났습니다'], d[0]


def beep():
    """알림음 — Windows 기본 소리(파일 없음 · 소리 장치가 없으면 조용히 넘어감)"""
    def run():
        try:
            import winsound
            for f, d in ((1319, 110), (1760, 110), (2093, 220)):
                winsound.Beep(f, d)
        except Exception:
            try:
                import winsound; winsound.MessageBeep(0x40)
            except Exception:
                pass
    threading.Thread(target=run, daemon=True).start()


def _where(f):
    try:
        p = f() if f else None
        return (float(p[0]), float(p[1]), p[2]) if p else None
    except Exception:
        return None


def test_fire():
    """12-20 시험용: 다음 차례에 알림을 한 번 냄(엔진 제어 op 'sp_test' · 알림이 켜져 있고 게임 화면을 받을 때만)"""
    _S['test'] = True


def set_on(v):
    _S['on'] = bool(v)
    if not v:
        _S['seen'] = 0; _S['alerted'] = False; _S['spots'] = []; _S.pop('shot', None); _S.pop('crop', None)
        _R.update(seen=0, alerted=False, spots=[]); _R.pop('shot', None); _R.pop('crop', None)
        try:                                                        # 12-20 사용자 지시: 끄면 임시로 둔 알림 순간 화면도 지움
            import diag; diag.S['shots'].clear()
        except Exception:
            pass


def status():
    return {'rare': {'alerts': _R['alerts'], 'same': _R.get('same', 0), 'icon': round(RLAST['icon'], 3), 'num': round(RLAST['num'], 3), 'ms': round(_R.get('ms', 0.0), 1), 'at': _R.get('at')},
            'same': _S.get('same', 0), 'spots': len(_S.get('spots', [])), 'icon': round(LAST['icon'], 3), 'num': round(LAST['num'], 3), 'none': _S.get('none', 0), 'why': _S.get('why', ''), 'test': bool(_S.get('test')), 'loops': _S.get('loops', 0), 'at': [round(v, 3) for v in (_S.get('at') or ())], 'score': round(float(_S.get('sc', 0.0)), 3), 'on': _S['on'], 'alerts': _S['alerts'], 'ms': round(_S['ms'], 1), 'n': _S['n'], 'best': round(_S['best'], 3), 'err': _S['err']}


def _crop(img, at):
    """감지한 자리 둘레의 화면 조각(알림 띠에 보여 줌 — 무엇을 보고 알렸는지 · 파일로 저장하지 않음)"""
    if not at:
        return None
    try:
        W0, H0 = img.size; q = int(H0 * 0.065); x = int(at[0] * W0); y = int(at[1] * H0)
        x = max(q, min(W0 - q, x)); y = max(q, min(H0 - q, y))
        return img.crop((x - q, y - q, x + q, y + q)).copy()
    except Exception:
        return None


def _near(pos, now, _Q=_S):
    """pos = 지금 내 위치 (x, z, 지역 번호) → 최근 NEAR_KEEP 초 안에 알렸던 자리 중 같은 지역 · NEAR m 안이 있는가"""
    _Q['spots'] = [s for s in _Q.get('spots', []) if now - s[3] < NEAR_KEEP]
    if not pos:
        return False
    return any(s[2] == pos[2] and (s[0] - pos[0]) ** 2 + (s[1] - pos[1]) ** 2 < NEAR * NEAR for s in _Q['spots'])


def step(img, now=None, pos=None, kind='sp'):
    """한 번 살핌 → 지금 알려야 하면 True (연달아 NEED 번 · 한 번 알린 뒤에는 QUIET 초 안 보일 때까지 조용히)
    pos = 지금 내 위치 (x, z, 지역 번호) 또는 None(모름) — 알린 자리 NEAR m 안에서 다시 보이면 같은 키보로 보고 안 알림(위치를 모르면 이전처럼 알림)"""
    _Q = _K[kind]; now = time.time() if now is None else now
    _Q['tick'] = _Q.get('tick', 0) + 1; tx = kind == 'sp' and TEXT_ALERT and _Q['tick'] % 2 == 0   # 글자는 한 번 걸러 한 번(0.8초마다) — 그 사이에는 지난 결과를 씀 · TEXT_ALERT 가 꺼져 있으면 아예 안 봄
    ok, s, _at = detect(img, text=tx, kind=kind)
    if (LAST if kind == 'sp' else RLAST)['icon'] >= (HINT if kind == 'sp' else RARE_HINT):
        _Q['hint'] = now                                                # 비슷한 것이 보임 → 잠깐 자주 살핌
    if ok and _at:
        _Q['at'] = _at; _Q['wh'] = img.size; _Q['sc'] = s             # 12-20: 알림에 방향 · 자리를 같이 보여 주려고 마지막으로 본 자리를 적어 둠
    if tx:
        _Q['txt'] = ok and s < 0
    elif not ok and _Q.get('txt'):
        ok = True
    _Q['best'] = max(_Q['best'] * 0.98, abs(s))
    if ok:
        p = _Q.get('prev'); _Q['prev'] = _at
        if p and _at and _Q['seen'] and ((p[0] - _at[0]) * img.size[0] / img.size[1]) ** 2 + (p[1] - _at[1]) ** 2 > JUMP ** 2:
            _Q['seen'] = 0                                              # 자리가 튐 → 같은 것이 아님(처음부터 다시 셈)
        if not _Q['seen']:
            _Q['t0'] = now; _Q['strong'] = 0
        _Q['seen'] += 1; _Q['last'] = now; _Q['hits'] += 1; _Q['strong'] = _Q['strong'] + 1 if s >= STRONG else 0; dur = now - _Q['t0']
        if not _Q['alerted'] and (_Q['seen'] >= NEED and dur >= MIN_SEEN or _Q['strong'] >= 2 and dur >= MIN_STRONG):
            _Q['alerted'] = True
            if _near(pos, now, _Q):
                _Q['same'] = _Q.get('same', 0) + 1; return False         # 같은 근처에서 알렸던 키보 → 조용히(로그용 수만 셈)
            if pos:
                _Q['spots'].append((pos[0], pos[1], pos[2], now))
            _Q['alerts'] += 1
            _Q['crop'] = _crop(img, _Q.get('at')); _Q['shot'] = img
            return True
    else:
        _Q['seen'] = 0; _Q['prev'] = None
        if _Q['alerted'] and now - _Q['last'] > QUIET:
            _Q['alerted'] = False
    return False


def start(St, here, game_rect, grab, notify, enabled=None, where=None):
    """엔진이 부름: grab(box) → PIL 그림 · notify(게임 화면 네모) = 화면 안내 + 알림음 · enabled() = 설정에서 켜 두었는지 · where() = 내 위치 (x, z, 지역 번호) 또는 None"""
    if _S['thread']:
        return
    try:
        _load(here)
    except Exception as e:
        _S['err'] = f'{type(e).__name__}: {e}'; return

    def run():
        while not getattr(St, 'quit', False):
            t0 = time.time()
            try:
                on = bool(enabled()) if enabled else _S['on']
                if on != _S['on']:
                    set_on(on)
                r = game_rect() if on and getattr(St, 'game', '') == 'on' else None
                _S['loops'] = _S.get('loops', 0) + 1; _S['why'] = '' if r else ('꺼짐' if not on else f'게임 화면 없음({getattr(St, "game", "?")})')   # 진단용(엔진 dump 에 나감)
                if r and r[2] >= 640 and r[3] >= 360:
                    img = grab((r[0], r[1], r[0] + r[2], r[1] + r[3]))
                    if img is None:
                        _S['none'] = _S.get('none', 0) + 1; _S['why'] = '게임 창 그림을 못 받음'
                    if img is not None:
                        t1 = time.time()
                        if _S.pop('test', None):                     # 시험 신호(test_fire): 지금 화면 가운데 위를 감지한 것처럼 알림 · 캡처까지 같은 길로
                            _S['at'] = (0.5, 0.33); _S['wh'] = img.size; _S['sc'] = 0.0; _S['crop'] = _crop(img, _S['at']); _S['shot'] = img; _S['alerts'] += 1
                            at = _S['at']; notify(r, direction(at, *img.size), (r[0] + at[0] * r[2], r[1] + at[1] * r[3]), _S.pop('crop', None), _S.pop('shot', None))
                        elif step(img, t1, _where(where)):
                            at = _S.get('at'); notify(r, direction(at, *_S.get('wh', (r[2], r[3]))), (r[0] + at[0] * r[2], r[1] + at[1] * r[3]) if at else None, _S.pop('crop', None), _S.pop('shot', None))
                        d = (time.time() - t1) * 1000; _S['n'] += 1; _S['ms'] += (d - _S['ms']) / min(_S['n'], 50)
                        if _S['n'] % 2 == 0 or t1 - _R.get('hint', 0) < FAST_FOR:   # 12-29 진귀한 키보: 한 번 걸러 한 번(비슷한 것이 보이면 매번)
                            t2 = time.time()
                            if step(img, t2, _where(where), 'rare'):
                                at = _R['at']; _R.pop('shot', None); notify(r, direction(at, *img.size), (r[0] + at[0] * r[2], r[1] + at[1] * r[3]), _R.pop('crop', None), None, 'rare')
                            _R['ms'] = _R.get('ms', 0.0) * 0.9 + (time.time() - t2) * 100
            except Exception as e:
                import traceback
                _S['err'] = f'{type(e).__name__}: {e} @ ' + ' < '.join(f'{f.name}:{f.lineno}' for f in traceback.extract_tb(e.__traceback__)[-3:])
            fast = _S['on'] and any(not q['alerted'] and time.time() - q.get('hint', 0) < FAST_FOR for q in (_S, _R))
            time.sleep(max(0.02, (FAST if fast else PERIOD) - (time.time() - t0)))
    _S['thread'] = threading.Thread(target=run, daemon=True); _S['thread'].start()


# 게임 자료 tex_icon_mapnode_1001 (진귀한 키보 · 물음표 아이콘)
RARE_PNG = (
    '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'
)
# 게임 자료 UI/Icon/MapNode/tex_icon_mapnode_specialqibo_sprite.png (70×81)
ICON_PNG = (
    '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'
)
