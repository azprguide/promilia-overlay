"""상자 자동 체크용 화면 감지 (2026-12-27 사용자 지시 · 오버레이 1.1.7~)

게임 창 그림(capture.py)에서 두 가지만 봄 — 게임 메모리 · 게임 프로세스에는 접근하지 않음 · 그림은 저장하지 않음
  ① 화면 가운데 오른쪽의 「F 보물상자」 안내(흰 막대의 글자 · 상자를 열 수 있을 만큼 가까울 때만 뜸)
  ② 화면 왼쪽의 아이템 획득 목록(「땅 원소 입자 x2」 줄 · 등급 색 글자 + 왼쪽 끝이 둥근 막대)
판단(어느 상자를 발견으로 할지)은 지도 페이지(map-page.js 「상자 자동 체크」)가 함 — 내 위치 · 발견 안 한 상자를 아는 쪽이 페이지라서.
페이지가 안 연 상자 가까이에 있을 때만 { t:'chest', on:1 } 을 2초마다 보내고, 그동안만(ASK_KEEP 초) 살핌 → 평소에는 CPU 를 쓰지 않음
위치 메시지에 loot = [안내가 보임 0/1, 지금 보이는 상자 보상 줄 수, 새 상자 보상 줄이 생긴 횟수, 무엇인지 모르는 새 줄 횟수] 를 붙임(살피는 동안만)

줄마다 무슨 아이템인지(12-27 사용자 지시 「채집물 · 광석 제외」): 줄 왼쪽 아이콘을 게임 아이템 아이콘 전체(chest_items.py · make_chest_items.py 가 사이트 자료에서 뽑음)와 견줌
  상자 보상 · 채집물 · 그 밖 중 어디에 드는지만 씀 — 게임 채집 표의 아이템 48종과 상자 보상 63종은 겹치는 것이 없음(12-27 대조) → 채집물 줄은 아예 세지 않음
  새 줄이 생긴 순간에만 견줌(같은 줄은 다시 안 봄)

근거(12-27 사용자 사진 8장 · 다른 필드 화면 12장): 안내 글자 일치 0.93 ~ 1.00 · 상자가 아닌 화면은 0.48 이하(「황금 밀」 안내 포함)
상자 이펙트는 쓰지 않음 — 상자마다 색이 다르고 전투 이펙트와 구분할 근거가 없음. 안내가 사라진 것으로 「열었음」을 봄
"""
import base64
import io
import threading
import time

import numpy as np
from PIL import Image

ASK_KEEP = 5.0         # 지도가 마지막으로 살펴 달라고 한 뒤 이만큼(초)만 살핌
PERIOD = 0.2           # 살피는 간격(초)
P_THR = 0.72           # 「보물상자」 안내 글자 일치 문턱
R_THR = 0.80           # 획득 줄 막대 모양 일치 문턱
IC_THR, IC_GAP = 0.58, 0.05   # 획득 줄 아이콘: 상자 보상으로 볼 최소 점수 · 다른 갈래와의 최소 차이
GAP = (36, 46)         # 이웃한 획득 줄 사이 간격(1080 기준 화소)
_S = {'thread': None, 'until': 0.0, 'n': 0, 'ms': 0.0, 'err': '', 'prompt': 0.0, 'rows': 0, 'seq': 0, 'useq': 0, 'best': 0.0, 'seen': [], 'k': None}
PROMPT_PNG = (
    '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'
)
PROFILE = np.array([-0.42, -0.42, -0.42, -0.43, -0.44, -0.42, -1.1, -1.12, -1.04, -1.03, -1.01, -1.01, -1.0, -0.99, -0.95, -0.91, -0.86, -0.77, -0.67, -0.55, -0.42, -0.23, -0.05, 0.11, 0.29, 0.49, 0.69, 0.9, 1.11, 1.31, 1.49, 1.65, 1.78, 1.91, 1.98, 1.95, 1.8, 0.29, -0.35, -0.37, -0.39, -0.37], np.float32)   # 획득 줄 막대의 세로 밝기 모양(평균 0 · 표준편차 1)
_T = None


def _tmpl():
    global _T
    if _T is None:
        a = np.asarray(Image.open(io.BytesIO(base64.b64decode(PROMPT_PNG))).convert('L'), np.float32); a = a - a.mean(); _T = a / np.sqrt((a * a).sum())
    return _T


def _boxmean(a, h, w):
    """h × w 네모의 평균을 모든 자리에서 한꺼번에"""
    s = np.pad(a.astype(np.float64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    return (s[h:, w:] - s[:-h, w:] - s[h:, :-w] + s[:-h, :-w]) / (h * w)


def scales(w, h):
    """화면 배율 후보(1920 × 1080 = 1) — 16:9 면 하나 · 아니면 세로 기준과 가로 기준 둘"""
    a, b = h / 1080, w / 1920
    return [a] if abs(a - b) < 0.02 * a else [b, a]


def boxes(w, h, k):
    """살필 자리 (안내 글자 칸, 획득 목록 칸) — 화면 안 좌표"""
    cx, cy = w / 2, h / 2
    p = (cx + 236 * k, cy - 110 * k, cx + 336 * k, cy + 170 * k); l = (0, cy - 100 * k, 214 * k, cy + 330 * k)
    f = lambda b: (max(0, round(b[0])), max(0, round(b[1])), min(w, round(b[2])), min(h, round(b[3])))
    return f(p), f(l)


def _norm(im, k):
    return im.convert('RGB').resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.BILINEAR)


def prompt(im, k):
    """「보물상자」 안내 글자 일치 점수(0 ~ 1)"""
    a = np.asarray(_norm(im, k).convert('L'), np.float32); T = _tmpl(); h, w = T.shape
    if a.shape[0] < h or a.shape[1] < w:
        return 0.0
    m = _boxmean(a, h, w); v = _boxmean(a * a, h, w) - m * m
    ys, xs = np.nonzero((m > 125) & (v > 150))                       # 흰 막대 위의 글자만
    if not len(ys):
        return 0.0
    if len(ys) > 1500:                                               # 후보가 많으면 한 칸 걸러 보고 가장 높은 자리 둘레만 다시
        j = (ys % 2 == 0) & (xs % 2 == 0); y2, x2 = ys[j], xs[j]; q = _ncc(a, T, y2, x2, v); i = int(q.argmax()) if len(q) else 0
        if not len(q):
            return 0.0
        j = (abs(ys - y2[i]) <= 2) & (abs(xs - x2[i]) <= 2); ys, xs = ys[j], xs[j]
    return float(_ncc(a, T, ys, xs, v).max())


def _ncc(a, T, ys, xs, v):
    h, w = T.shape; V = np.lib.stride_tricks.sliding_window_view(a, (h, w)); out = []
    for i in range(0, len(ys), 512):
        out.append(np.tensordot(V[ys[i:i + 512], xs[i:i + 512]], T, 2))
    return np.concatenate(out) / np.sqrt(np.maximum(v[ys, xs] * h * w, 1)) if out else np.zeros(0)


def rows(im, k):
    """획득 목록 줄 → [(세로 자리, 점수, 글자 모양(같은 줄인지 볼 때), 아이콘 칸)]"""
    a = np.asarray(_norm(im, k), np.float32); H, W = a.shape[:2]
    if H < 60 or W < 200:
        return []
    g = a.max(2); p = g[:, 69:76].mean(1); n = len(PROFILE); V = np.lib.stride_tricks.sliding_window_view(p, n); sd = V.std(1)
    q = (V - V.mean(1, keepdims=True)) @ PROFILE / np.maximum(sd, 1) / n; q[sd < 9] = 0
    I = V[:, 7:34]; ip = PROFILE[7:34]; ip = (ip - ip.mean()) / ip.std(); isd = I.std(1)          # 막대 안쪽만으로도 한 번 더(위아래가 다른 그림과 붙은 줄)
    qi = (I - I.mean(1, keepdims=True)) @ ip / np.maximum(isd, 1) / 27; qi[(isd < 7) | (np.abs(V[:, 31:34].mean(1) - V[:, 37:40].mean(1)) < 12)] = 0
    q = np.maximum(q, qi - 0.08)
    r = 11; gp = np.pad(g, r, mode='edge'); t = g - _boxmean(gp, 2 * r + 1, 2 * r + 1).astype(np.float32); m = t > 20     # 둘레보다 밝은 화소 = 글자
    out = []
    for i in np.argsort(-q)[:90]:
        if q[i] < R_THR - 0.15:
            break
        y = int(i) + 20
        if any(abs(y - o[0]) < 25 for o in out) or y < 12 or y > H - 12:
            continue
        w = m[y - 11:y + 11]; tx = w[:, 78:118]; d = float(tx.mean())
        if not 0.13 < d < 0.62 or float(w[:, 69:76].mean()) > 0.24:                                # 글자가 있을 자리의 밝은 화소 비율
            continue
        px = a[y - 11:y + 11, 78:118][tx & (t[y - 11:y + 11, 78:118] > 34)]
        if len(px) < 40 or float(np.abs(px - np.median(px, 0)).mean()) > 24:                       # 한 줄의 글자는 한 색(등급 색)
            continue
        up = m[max(0, y - 15):y - 9, 78:170].mean(1); dn = m[y + 10:min(H, y + 16), 78:170].mean(1)
        if len(up) == 0 or len(dn) == 0 or float(up.min()) > 0.1 or float(dn.min()) > 0.1:         # 글자 위아래는 비어 있음
            continue
        out.append((y, round(float(q[i]), 3), w[:, 78:206:2].copy(), a[max(0, y - 22):y + 20, 29:72].copy()))
    good = [o for o in out if o[1] >= R_THR]
    for o in out:                                                                                  # 점수가 조금 모자라도 확실한 줄과 간격이 맞으면 같은 목록
        if o not in good and any(GAP[0] <= abs(o[0] - b[0]) <= GAP[1] for b in good):
            good.append(o)
    return sorted(good, key=lambda o: o[0])


_I = None


def _items():
    """게임 아이템 아이콘 전체(chest_items.py) → 맞춰 보기 좋은 꼴"""
    global _I
    if _I is None:
        import chest_items as ci
        n = ci.SZ; sh = np.asarray(Image.open(io.BytesIO(base64.b64decode(ci.SHEET))).convert('RGBA'), np.float32)
        t = np.stack([sh[i // ci.COLS * n:(i // ci.COLS + 1) * n, i % ci.COLS * n:(i % ci.COLS + 1) * n] for i in range(ci.N)])
        a = t[..., 3:] / 255; c = t[..., :3]; w = a.sum((1, 2, 3)) * 3; m = (c * a).sum((1, 2, 3)) / w; z = (c - m[:, None, None, None]) * a
        _I = (z.reshape(ci.N, -1), a.reshape(ci.N, -1), w, np.sqrt(((c - m[:, None, None, None]) ** 2 * a).sum((1, 2, 3))), np.array([int(x) for x in ci.CLS]), n)
    return _I


def what(ic, full=False):
    """획득 줄 아이콘 → 1 상자 보상 · 2 채집물 · 0 그 밖 · None 모름"""
    Z, A, W, V, C, n = _items()
    if ic.shape[0] < 40 or ic.shape[1] < 43:
        return None
    im = Image.fromarray(ic.clip(0, 255).astype(np.uint8)); r = n / 36.5; g = np.asarray(im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS), np.float32); P = []
    for y in range(g.shape[0] - n + 1):
        for x in range(g.shape[1] - n + 1):
            P.append(g[y:y + n, x:x + n])
    P = np.stack(P); k = len(P)
    m = A @ P.sum(3).reshape(k, -1).T / W[:, None]; v = A @ (P * P).sum(3).reshape(k, -1).T - W[:, None] * m * m
    q = (Z @ P.reshape(k, -1).T / (np.sqrt(np.maximum(v, 1)) * V[:, None])).max(1); b = [float(q[C == c].max()) for c in (0, 1, 2)]; o = max(b[0], b[2])
    cls = 1 if b[1] >= IC_THR and b[1] - o >= IC_GAP else (2 if b[2] >= b[0] else 0) if o >= 0.45 and o - b[1] >= IC_GAP else None
    return (cls, b, int(q.argmax())) if full else cls


def ask():
    """지도: 안 연 상자가 가까움 → 잠시 살핌"""
    _S['until'] = time.time() + ASK_KEEP


def active():
    return bool(_S['thread']) and time.time() < _S['until']


def loot():
    """위치 메시지에 붙일 값 (살피는 동안만)"""
    return [1 if _S['prompt'] >= P_THR else 0, _S['rows'], _S['seq'], _S['useq']] if active() else None


def status():
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in _S.items() if k in ('n', 'ms', 'err', 'prompt', 'rows', 'seq', 'useq', 'best', 'k', 'icms')} | {'on': active()}


def _same(a, b):
    """글자 모양이 같은 줄인가"""
    u = np.logical_or(a, b).sum(); return u and np.logical_and(a, b).sum() / u > 0.55


def step(p, rs, now):
    """한 번 살핀 결과 정리: 새로 생긴 줄만 아이콘을 견줘 상자 보상인지 정함"""
    _S['prompt'] = p; _S['best'] = max(_S['best'], p); chest = 0
    _S['seen'] = [s for s in _S['seen'] if now - s[1] < 2.0]; new = un = False
    for o in rs:
        s = next((s for s in _S['seen'] if _same(s[0], o[2])), None)
        if s:
            s[0], s[1], s[2] = o[2], now, s[2] + 1
        else:
            s = [o[2], now, 1, None]; _S['seen'].append(s)
        if s[2] >= 2 and s[3] is None:                               # 두 번 연속 보인 줄만 한 번 견줌
            t = time.time(); c = what(o[3]); _S['icms'] = round((time.time() - t) * 1000, 1)
            if c is None and s[2] >= 6:
                c = -1                                               # 여러 번 봐도 모름
            s[3] = c; new = new or c == 1; un = un or c == -1
        chest += s[3] == 1
    _S['rows'] = int(chest); _S['seq'] += new; _S['useq'] += un


def start(St, game_rect, grab):
    if _S['thread']:
        return

    def run():
        was = False
        while not getattr(St, 'quit', False):
            if time.time() >= _S['until']:
                if was:
                    was = False; _S.update(prompt=0.0, rows=0, seen=[], k=None)
                time.sleep(0.1); continue
            t0 = time.time(); was = True
            try:
                r = game_rect()
                if r and r[2] >= 640 and r[3] >= 360:
                    best = None; ks = scales(r[2], r[3])
                    for k in [_S['k']] if _S['k'] in ks else ks:
                        bp, bl = boxes(r[2], r[3], k); ip, il = (grab((r[0] + b[0], r[1] + b[1], r[0] + b[2], r[1] + b[3])) for b in (bp, bl))
                        if ip is None or il is None:
                            continue
                        t1 = time.time(); p, rs = prompt(ip, k), rows(il, k); d = (time.time() - t1) * 1000; _S['n'] += 1; _S['ms'] += (d - _S['ms']) / min(_S['n'], 50)
                        if p >= P_THR and len(ks) > 1:
                            _S['k'] = k                              # 이 화면에 맞는 배율을 기억
                        if best is None or (p >= P_THR, len(rs), p) > (best[0] >= P_THR, len(best[1]), best[0]):
                            best = (p, rs)
                    if best:
                        step(best[0], best[1], time.time())
            except Exception as e:
                _S['err'] = f'{type(e).__name__}: {e}'
            time.sleep(max(0.02, PERIOD - (time.time() - t0)))
    _S['thread'] = threading.Thread(target=run, daemon=True); _S['thread'].start()
