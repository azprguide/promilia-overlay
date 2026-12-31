"""게임 화면 위 안내 띠 (12-20 사용자 지시 「쪽을 넘길 때마다 신규 +N개 / 총 NNN개 를 화면에 잘 보이게」)

엔진은 화면 없이 도는 프로세스(tkinter 없음)라 Win32 겹침 창을 직접 만듦 — 눌러도 아래 게임이 눌리고(클릭 통과) · 초점을 가져가지 않고 · 작업 표시줄에 안 보임.
그림은 PIL 로 그려 UpdateLayeredWindow(화소마다 투명도)로 올림. 창 일은 전부 이 파일의 스레드 하나에서 함(show · hide 는 할 일을 적어 두기만 함).
어디서든 실패하면 조용히 꺼짐 — 기록 수집은 그대로 됨.
"""
import ctypes, ctypes.wintypes as W, os, threading, time
from PIL import Image, ImageDraw, ImageFont

_S = {'want': None, 'hide': False, 'until': 0.0, 'thread': None, 'dead': False}
_L = threading.Lock()
COL = {'sp': ((178, 150, 255), (232, 220, 255)), 'ok': ((217, 181, 106), (243, 220, 160)), 'done': ((120, 200, 150), (190, 240, 205)), 'err': ((232, 96, 96), (255, 190, 190))}   # 테두리 · 큰 글자


def show(lines, kind='ok', rect=None, secs=4.0, at=0.16, arrow=None, mark=None, thumb=None):
    """lines = [큰 글자, 작은 글자…] · rect = 게임 화면 (x, y, w, h) · secs 초 뒤 사라짐 · at = 세로 자리(화면 높이 비율 · 0.5 = 가운데) · arrow = 방향 화살표 각도(도 · 오른쪽 0 · 시계 방향 · 'sp' 띠에서만)
    mark = 화면 좌표 (x, y) — 그 자리에 원을 그림(감지한 순간의 자리 · 같이 사라짐) · thumb = 띠에 넣을 작은 그림(PIL · 감지한 화면 조각 · 저장하지 않음)"""
    if _S['dead'] or not rect or not lines:
        return
    with _L:
        _S['want'] = (tuple(str(s) for s in lines if s), kind, tuple(int(v) for v in rect), float(secs), float(at), arrow, (tuple(int(v) for v in mark) if mark else None), thumb); _S['hide'] = False
        if not _S['thread']:
            _S['thread'] = threading.Thread(target=_run, daemon=True); _S['thread'].start()


def hide():
    with _L:
        _S['want'] = None; _S['hide'] = True


def _font(px, bold):
    d = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
    for f in (('malgunbd.ttf', 'malgun.ttf') if bold else ('malgun.ttf',)):
        try:
            return ImageFont.truetype(os.path.join(d, f), px)
        except Exception:
            pass
    return ImageFont.load_default()


RAINBOW = ((0.0, (112, 240, 200)), (0.36, (110, 190, 255)), (0.7, (172, 142, 255)), (1.0, (255, 152, 222)))   # 게임의 「SPECIAL」 글자 색(민트 → 파랑 → 보라 → 분홍)

RARE = ((0.0, (88, 150, 232)), (0.40, (92, 214, 196)), (0.72, (168, 226, 150)), (1.0, (248, 220, 140)))       # 진귀한 키보(12-29): 파랑 → 청록 → 연두 → 금색


def _hgrad(w, h, stops=RAINBOW):
    """가로로 색이 바뀌는 그림(RGB)"""
    import numpy as np
    x = np.linspace(0, 1, max(2, w)); pos = [s[0] for s in stops]
    a = np.stack([np.interp(x, pos, [s[1][c] for s in stops]) for c in range(3)], 1).astype(np.uint8)
    return Image.fromarray(np.repeat(a[None, :w], h, 0), 'RGB')


def render_ring(h, stops=RAINBOW):
    """12-20 사용자 지시: 감지한 순간 아이콘이 있던 화면 자리 표시 → (그림, 원 가운데의 y)
    디자인(다시 · 알림 띠와 한 벌): 가는 무지개 원 + 부드러운 번짐 · 네 귀에 짧은 호 · 아래에 작은 알약 「감지 위치」(남색 바탕 + 무지개 테두리)"""
    from PIL import ImageFilter
    S = 3; u = h / 1080 * S; R = lambda v: max(1, int(round(v * u)))
    r = R(62); st = R(2.6); pad = R(26)
    f = _font(R(15), True); t = '감지 위치'; d0 = ImageDraw.Draw(Image.new('L', (8, 8))); tb = d0.textbbox((0, 0), t, font=f)
    pw, ph = tb[2] - tb[0] + R(26), R(27); gap = R(9)
    D = 2 * (r + pad); Wd = max(D, pw + pad); Hd = D + gap + ph + R(10); cx, cy = Wd // 2, D // 2
    im = Image.new('RGBA', (Wd, Hd), (0, 0, 0, 0)); grad = _hgrad(Wd, Hd, stops).convert('RGBA')
    m1 = Image.new('L', (Wd, Hd), 0); d1 = ImageDraw.Draw(m1)
    d1.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=st)                                  # 가는 원
    ro = r + R(11)
    for a0 in (20, 110, 200, 290):                                                                       # 바깥 네 귀의 짧은 호
        d1.arc((cx - ro, cy - ro, cx + ro, cy + ro), a0, a0 + 50, fill=255, width=R(4.2))
    sh = Image.new('RGBA', (Wd, Hd), (14, 10, 32, 0)); sh.putalpha(m1.filter(ImageFilter.GaussianBlur(R(2.2))).point(lambda v: min(255, int(v * 1.5)))); im.alpha_composite(sh)   # 어두운 그림자(밝은 풍경에서도 보이게)
    gl = grad.copy(); gl.putalpha(m1.filter(ImageFilter.GaussianBlur(R(7))).point(lambda v: min(255, int(v * 1.25)))); im.alpha_composite(gl)                                       # 무지개 번짐
    ln = grad.copy(); ln.putalpha(m1); im.alpha_composite(ln)
    hi = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(hi).ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=max(1, st // 3))
    wl = Image.new('RGBA', (Wd, Hd), (255, 255, 255, 0)); wl.putalpha(hi.point(lambda v: int(v * 0.55))); im.alpha_composite(wl)                                                   # 원 위 흰 빛줄
    px, py = cx - pw // 2, D + gap - R(14); rad = ph // 2; bw = max(2, R(1.5))
    pm = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(pm).rounded_rectangle((px, py, px + pw - 1, py + ph - 1), rad, fill=255)
    pi = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(pi).rounded_rectangle((px + bw, py + bw, px + pw - 1 - bw, py + ph - 1 - bw), rad - bw, fill=255)
    eg = grad.copy(); eg.putalpha(pm); im.alpha_composite(eg)
    bd = Image.new('RGBA', (Wd, Hd), (24, 20, 52, 255)); bd.putalpha(pi.point(lambda v: int(v * 0.96))); hole = Image.new('RGBA', (Wd, Hd), (0, 0, 0, 0))
    im = Image.composite(hole, im, pi); im.alpha_composite(bd)
    ImageDraw.Draw(im).text((cx - (tb[2] - tb[0]) // 2 - tb[0], py + (ph - (tb[3] - tb[1])) // 2 - tb[1]), t, font=f, fill=(255, 255, 255, 255))
    return im.resize((Wd // S, Hd // S), Image.LANCZOS), cy // S


def render_sp(lines, h, arrow=None, thumb=None, rare=False):
    """12-20 사용자 지시(디자인 다시): SPECIAL 키보 알림 — 왼쪽에 게임의 무지개 토끼 아이콘 · 「SPECIAL」 은 무지개 글자 · 무지개 테두리 + 보랏빛 번짐
    2배로 그려 줄임(가장자리 매끈하게)
    12-20 사용자 지시(방향 강조): 둘째 줄의 탭 앞부분(「오른쪽 위」)은 금색 굵은 글자 · arrow(각도)가 있으면 오른쪽에 금색 동그라미 + 그쪽을 가리키는 큰 화살표"""
    import base64, io as _io
    import numpy as np
    from PIL import ImageFilter
    import special
    k = max(0.75, h / 720); S = 2; K = k * S; R = lambda v: int(round(v * K))
    stops = RARE if rare else RAINBOW; key = '진귀한' if rare else 'SPECIAL'
    t = lines[0]; ta, tb = (key, t[len(key):].strip()) if t.upper().startswith(key) else ('', t); sub = lines[1] if len(lines) > 1 else ''
    sa, sub = sub.split('\t', 1) if '\t' in sub else ('', sub)
    fa, fb, f2, f2b = _font(R(27), True), _font(R(23), True), _font(R(13.5), False), _font(R(16.5), True)
    d0 = ImageDraw.Draw(Image.new('L', (8, 8))); sp_ = R(2.4)                 # 「SPECIAL」 글자 사이를 조금 벌림
    wa = sum(d0.textlength(c, font=fa) for c in ta) + sp_ * max(0, len(ta) - 1); wb = d0.textlength(tb, font=fb); wsa = d0.textlength(sa, font=f2b) + R(6) if sa else 0; w2 = wsa + d0.textlength(sub, font=f2)
    ic = Image.open(_io.BytesIO(base64.b64decode(special.RARE_PNG if rare else special.ICON_PNG))).convert('RGBA'); ic = ic.crop(ic.getbbox())
    ih = R(62); iw = int(round(ic.width * ih / ic.height)); ic = ic.resize((iw, ih), Image.LANCZOS)
    m, pad, gap = R(14), R(15), R(15); tw = int(max(wa + (R(9) if ta and tb else 0) + wb, w2))
    ad = R(60) if arrow is not None else 0                                    # 방향 동그라미 지름
    th = ih if thumb is not None else 0                                       # 감지한 화면 조각(무엇을 보고 알렸는지)
    PW, PH = pad + iw + gap + tw + pad + R(8) + (gap + ad if ad else 0) + (gap + th if th else 0), ih + R(22); Wd, Hd = PW + m * 2, PH + m * 2; rad = R(15); bw = max(2, R(1.8))
    mask = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(mask).rounded_rectangle((m, m, m + PW - 1, m + PH - 1), rad, fill=255)
    inner = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(inner).rounded_rectangle((m + bw, m + bw, m + PW - 1 - bw, m + PH - 1 - bw), max(1, rad - bw), fill=255)
    im = Image.new('RGBA', (Wd, Hd), (0, 0, 0, 0))
    glow = _hgrad(Wd, Hd, stops).convert('RGBA'); glow.putalpha(mask.filter(ImageFilter.GaussianBlur(m * 0.45)).point(lambda v: int(v * 0.5))); im.alpha_composite(glow)   # 둘레 번짐
    y = np.linspace(0, 1, Hd)[:, None, None]; body = (np.array([18, 17, 40]) * (1 - y) + np.array([18, 50, 66] if rare else [40, 27, 78]) * y).astype(np.uint8)                       # 남색 → 보라
    body = Image.fromarray(np.repeat(body, Wd, 1), 'RGB').convert('RGBA'); body.putalpha(inner.point(lambda v: int(v * 0.93))); 
    edge = _hgrad(Wd, Hd, stops).convert('RGBA'); edge.putalpha(mask); im.alpha_composite(edge); 
    hole = Image.new('RGBA', (Wd, Hd), (0, 0, 0, 0)); im = Image.composite(hole, im, inner); im.alpha_composite(body)                                         # 테두리만 무지개 · 안쪽은 반투명 바탕
    ix, iy = m + pad, m + (PH - ih) // 2
    halo = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(halo).ellipse((ix - R(10), iy - R(6), ix + iw + R(10), iy + ih + R(6)), fill=150)
    hl = Image.new('RGBA', (Wd, Hd), (110, 214, 200, 0) if rare else (176, 150, 255, 0)); hl.putalpha(Image.composite(halo.filter(ImageFilter.GaussianBlur(R(9))), Image.new('L', (Wd, Hd), 0), inner)); im.alpha_composite(hl)   # 아이콘 뒤 빛
    im.alpha_composite(ic, (ix, iy))
    tx = ix + iw + gap; d = ImageDraw.Draw(im)
    h1, h2, lg = R(34), R(19), R(3); ty = m + (PH - (h1 + lg + h2 if sub else h1)) // 2
    if ta:
        tm = Image.new('L', (Wd, Hd), 0); dm = ImageDraw.Draw(tm); x = float(tx); ba = d0.textbbox((0, 0), ta, font=fa)
        for c in ta:
            dm.text((x, ty + (h1 - (ba[3] - ba[1])) // 2 - ba[1]), c, font=fa, fill=255); x += d0.textlength(c, font=fa) + sp_
        g = Image.new('RGB', (Wd, Hd)); g.paste(_hgrad(int(wa) + 2, Hd, stops), (tx, 0)); gi = g.convert('RGBA'); gi.putalpha(tm); im.alpha_composite(gi)
    if tb:
        bb = d0.textbbox((0, 0), tb, font=fb); d.text((tx + (wa + R(9) if ta else 0), ty + (h1 - (bb[3] - bb[1])) // 2 - bb[1] + R(1)), tb, font=fb, fill=(255, 255, 255, 255))
    if sub:
        if sa:
            b3 = d0.textbbox((0, 0), sa, font=f2b); d.text((tx + R(1), ty + h1 + lg + (h2 - (b3[3] - b3[1])) // 2 - b3[1]), sa, font=f2b, fill=(255, 214, 110, 255))
        b2 = d0.textbbox((0, 0), sub, font=f2); d.text((tx + R(1) + wsa, ty + h1 + lg + (h2 - (b2[3] - b2[1])) // 2 - b2[1]), sub, font=f2, fill=(205, 204, 232, 255))
    if th:
        qx, qy = m + PW - pad - th - R(2), m + (PH - th) // 2; tq = thumb.convert('RGB').resize((th, th), Image.LANCZOS).convert('RGBA')
        qm = Image.new('L', (th, th), 0); ImageDraw.Draw(qm).rounded_rectangle((0, 0, th - 1, th - 1), R(7), fill=255); tq.putalpha(qm); im.alpha_composite(tq, (qx, qy))
        ImageDraw.Draw(im).rounded_rectangle((qx, qy, qx + th - 1, qy + th - 1), R(7), outline=(255, 214, 96, 255), width=max(2, R(1.6)))
    if ad:
        ax, ay = m + PW - pad - ad - R(2) - (gap + th if th else 0), m + (PH - ad) // 2
        gl = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(gl).ellipse((ax - R(5), ay - R(5), ax + ad + R(5), ay + ad + R(5)), fill=200)
        g2 = Image.new('RGBA', (Wd, Hd), (255, 196, 84, 0)); g2.putalpha(Image.composite(gl.filter(ImageFilter.GaussianBlur(R(6))), Image.new('L', (Wd, Hd), 0), inner)); im.alpha_composite(g2)   # 금빛 번짐
        yy = np.linspace(0, 1, ad)[:, None, None]; cg = (np.array([255, 226, 130]) * (1 - yy) + np.array([246, 160, 52]) * yy).astype(np.uint8)
        disc = Image.fromarray(np.repeat(cg, ad, 1), 'RGB').convert('RGBA'); cm = Image.new('L', (ad, ad), 0); ImageDraw.Draw(cm).ellipse((0, 0, ad - 1, ad - 1), fill=255); disc.putalpha(cm); im.alpha_composite(disc, (ax, ay))
        am = Image.new('L', (ad, ad), 0)
        ImageDraw.Draw(am).polygon([(ad * x, ad * y) for x, y in ((0.17, 0.41), (0.50, 0.41), (0.50, 0.22), (0.86, 0.50), (0.50, 0.78), (0.50, 0.59), (0.17, 0.59))], fill=255)   # 오른쪽을 가리키는 화살표 → 돌림
        am = am.rotate(-float(arrow), Image.BICUBIC); ar = Image.new('RGBA', (ad, ad), (30, 22, 56, 255)); ar.putalpha(am); im.alpha_composite(ar, (ax, ay))
    return im.resize((Wd // S, Hd // S), Image.LANCZOS)


def render(lines, kind, h, arrow=None, thumb=None):
    """안내 띠 그림(RGBA) — 글자 크기는 게임 화면 높이에 비례"""
    if kind in ('sp', 'rare'):
        try:
            return render_sp(lines, h, arrow, thumb, kind == 'rare')
        except Exception:
            lines = tuple(s.replace('\t', ' ') for s in lines)
    line, big = COL.get(kind, COL['ok']); k = max(0.75, h / 720)
    f1 = _font(int(round(19 * k)), True); f2 = _font(int(round(13 * k)), False)
    d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    sz = [d0.textbbox((0, 0), s, font=f1 if i == 0 else f2) for i, s in enumerate(lines)]
    px, py, gap = int(22 * k), int(11 * k), int(5 * k)
    w = max(b[2] - b[0] for b in sz) + px * 2
    hh = [int((27 if i == 0 else 19) * k) for i in range(len(lines))]
    H = sum(hh) + gap * (len(lines) - 1) + py * 2
    im = Image.new('RGBA', (w, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); r = int(8 * k)
    d.rounded_rectangle((0, 0, w - 1, H - 1), r, fill=(16, 20, 34, 238), outline=line + (255,), width=max(1, int(round(1.5 * k))))
    y = py
    for i, s in enumerate(lines):
        b = sz[i]
        d.text(((w - (b[2] - b[0])) // 2 - b[0], y + (hh[i] - (b[3] - b[1])) // 2 - b[1]), s, font=f1 if i == 0 else f2, fill=(big if i == 0 else (214, 219, 232)) + (255,))
        y += hh[i] + gap
    return im


class _BMI(ctypes.Structure):
    _fields_ = [('biSize', W.DWORD), ('biWidth', W.LONG), ('biHeight', W.LONG), ('biPlanes', W.WORD), ('biBitCount', W.WORD), ('biCompression', W.DWORD),
                ('biSizeImage', W.DWORD), ('biXPelsPerMeter', W.LONG), ('biYPelsPerMeter', W.LONG), ('biClrUsed', W.DWORD), ('biClrImportant', W.DWORD)]


class _BLEND(ctypes.Structure):
    _fields_ = [('BlendOp', ctypes.c_byte), ('BlendFlags', ctypes.c_byte), ('SourceConstantAlpha', ctypes.c_ubyte), ('AlphaFormat', ctypes.c_byte)]


def _run():
    try:
        _loop()
    except Exception:
        pass
    _S['dead'] = True


def _loop():
    u, g, k32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
    u.DefWindowProcW.restype = LRESULT; u.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]

    class WNDCLASS(ctypes.Structure):
        _fields_ = [('style', W.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int), ('hInstance', W.HINSTANCE),
                    ('hIcon', W.HANDLE), ('hCursor', W.HANDLE), ('hbrBackground', W.HANDLE), ('lpszMenuName', W.LPCWSTR), ('lpszClassName', W.LPCWSTR)]
    proc = WNDPROC(lambda h, m, w, l: u.DefWindowProcW(h, m, w, l))
    k32.GetModuleHandleW.restype = W.HMODULE; k32.GetModuleHandleW.argtypes = [W.LPCWSTR]
    inst = k32.GetModuleHandleW(None)
    wc = WNDCLASS(); wc.lpfnWndProc = proc; wc.hInstance = inst; wc.lpszClassName = 'PromiliaGachaToast'
    u.RegisterClassW(ctypes.byref(wc))
    u.CreateWindowExW.restype = W.HWND
    u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
    # 겹침(LAYERED) · 클릭 통과(TRANSPARENT) · 맨 위(TOPMOST) · 작업 표시줄에 없음(TOOLWINDOW) · 초점 안 가져감(NOACTIVATE)
    hwnd = u.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000, 'PromiliaGachaToast', '', 0x80000000, 0, 0, 1, 1, None, None, inst, None)
    if not hwnd:
        return
    for f, a in ((u.GetDC, [W.HWND]), (g.CreateCompatibleDC, [W.HDC]), (g.SelectObject, [W.HDC, W.HANDLE])):
        f.restype = W.HANDLE; f.argtypes = a
    g.CreateDIBSection.restype = W.HANDLE; g.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD]
    g.DeleteObject.argtypes = [W.HANDLE]; g.DeleteDC.argtypes = [W.HDC]; u.ReleaseDC.argtypes = [W.HWND, W.HDC]
    u.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, ctypes.POINTER(W.POINT), ctypes.POINTER(W.SIZE), W.HDC, ctypes.POINTER(W.POINT), W.DWORD, ctypes.POINTER(_BLEND), W.DWORD]
    u.ShowWindow.argtypes = [W.HWND, ctypes.c_int]
    u.PeekMessageW.argtypes = [ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT]
    hwnd2 = u.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000, 'PromiliaGachaToast', '', 0x80000000, 0, 0, 1, 1, None, None, inst, None)   # 12-20 감지 자리 표시(원)
    import numpy as np

    def put(hw, im, x, y):
        """그림을 창에 올리고 보임 — UpdateLayeredWindow 는 색에 투명도를 미리 곱한 값을 받음"""
        w, h = im.size; a = bytearray(im.tobytes('raw', 'BGRA'))
        px = np.frombuffer(a, np.uint8).reshape(h, w, 4); al = px[:, :, 3:4].astype(np.uint16)
        px[:, :, :3] = (px[:, :, :3].astype(np.uint16) * al // 255).astype(np.uint8)
        bmi = _BMI(); bmi.biSize = ctypes.sizeof(_BMI); bmi.biWidth = w; bmi.biHeight = -h; bmi.biPlanes = 1; bmi.biBitCount = 32
        sdc = u.GetDC(None); mdc = g.CreateCompatibleDC(sdc); bits = ctypes.c_void_p(); ok = False
        hb = g.CreateDIBSection(sdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        if hb and bits:
            ctypes.memmove(bits, bytes(a), w * h * 4)
            old = g.SelectObject(mdc, hb)
            pos = W.POINT(int(x), int(y)); size = W.SIZE(w, h); src = W.POINT(0, 0); bl = _BLEND(0, 0, 255, 1)
            u.UpdateLayeredWindow(hw, sdc, ctypes.byref(pos), ctypes.byref(size), mdc, ctypes.byref(src), 0, ctypes.byref(bl), 2)
            u.ShowWindow(hw, 4)                                                 # SW_SHOWNOACTIVATE
            g.SelectObject(mdc, old); g.DeleteObject(hb); ok = True
        g.DeleteDC(mdc); u.ReleaseDC(None, sdc); return ok
    shown = False; msg = W.MSG()
    while True:
        while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            u.TranslateMessage(ctypes.byref(msg)); u.DispatchMessageW(ctypes.byref(msg))
        with _L:
            want, _S['want'] = _S['want'], None; hide_now, _S['hide'] = _S['hide'], False
        if want:
            lines, kind, (gx, gy, gw, gh), secs, at, arrow, mark, thumb = want
            im = render(lines, kind, gh, arrow, thumb); w, h = im.size
            # 자리: 가로 가운데 · 세로는 화면 위에서 16% 쯤(기록 표 · 쪽 번호를 가리지 않는 곳)
            ty = gy + int(gh * at) - h // 2
            if mark and abs(mark[0] - (gx + gw // 2)) < w // 2 + gh * 0.09 and ty - gh * 0.09 < mark[1] < ty + h + gh * 0.09:   # 감지 자리 원을 가리면 아래쪽으로(위쪽이 가려지면 화면 72%)
                ty = gy + int(gh * (0.72 if mark[1] < gy + gh * 0.55 else 0.2)) - h // 2
            if put(hwnd, im, gx + (gw - w) // 2, ty):
                shown = True; _S['until'] = time.time() + secs
            done = False
            if mark and hwnd2:
                try:
                    rg, cy = render_ring(gh, RARE if kind == 'rare' else RAINBOW); done = put(hwnd2, rg, mark[0] - rg.width // 2, mark[1] - cy)
                except Exception:
                    pass
            if hwnd2 and not done:
                u.ShowWindow(hwnd2, 0)
        elif shown and (hide_now or time.time() > _S['until']):
            u.ShowWindow(hwnd, 0); shown = False
            if hwnd2:
                u.ShowWindow(hwnd2, 0)
        time.sleep(0.03)
