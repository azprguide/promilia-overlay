"""화면의 한 부분만 빠르게 캡처

12-18 (사용자 지시 「게임 창만 캡처」): 오버레이 · 브라우저 등 다른 창이 미니맵을 덮으면 화면 복사(BitBlt)는 덮은 창을 읽어 위치를 못 찾던 것 →
  Windows 화면 캡처 기능(Windows.Graphics.Capture · windows-capture 패키지)으로 게임 창 하나의 내용만 받음 — 위에 무엇이 떠 있어도 게임 화면.
  - set_game(hwnd) 로 게임 창을 알려 주면(tracker2.game_rect) 그 창 캡처를 켜 두고, grab(box) 가 게임 창 안쪽이면 그 그림에서 자름
  - 필요할 때만 자름: grab 이 요청을 걸어 두면 다음 프레임이 올 때 그 네모만 복사(요청이 없는 프레임은 바로 버림) · 최대 초당 20 프레임
  - 안 되는 환경(Windows 10 1903 미만 · 패키지 없음 · 캡처 시작 실패 · 프레임이 안 옴 · 창 크기 계산이 안 맞음)은 예전 방식(BitBlt)으로 자동으로 돌아감
  - 커서 · 노란 테두리는 넣지 않음(테두리 끄기를 못 하는 Windows 면 테두리가 생길 수 있음)
예전 방식: GDI BitBlt — 필요한 네모만 바로 복사하면 몇 ms(PIL ImageGrab 전체 화면은 0.4초). 두 방식 모두 화면에 그려진 그림을 받을 뿐, 게임 프로세스에는 접근하지 않음.
"""
import ctypes, ctypes.wintypes as W, sys, threading, time, types
from PIL import Image

u32, g32 = ctypes.windll.user32, ctypes.windll.gdi32
u32.GetDC.restype = W.HDC; u32.GetDC.argtypes = [W.HWND]
u32.ReleaseDC.argtypes = [W.HWND, W.HDC]
u32.IsWindow.argtypes = [W.HWND]; u32.IsIconic.argtypes = [W.HWND]
g32.CreateCompatibleDC.restype = W.HDC; g32.CreateCompatibleDC.argtypes = [W.HDC]
g32.CreateCompatibleBitmap.restype = W.HBITMAP; g32.CreateCompatibleBitmap.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int]
g32.SelectObject.restype = W.HGDIOBJ; g32.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
g32.BitBlt.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HDC, ctypes.c_int, ctypes.c_int, W.DWORD]
g32.GetDIBits.argtypes = [W.HDC, W.HBITMAP, W.UINT, W.UINT, ctypes.c_void_p, ctypes.c_void_p, W.UINT]
g32.DeleteObject.argtypes = [W.HGDIOBJ]; g32.DeleteDC.argtypes = [W.HDC]
SRCCOPY = 0x00CC0020
try:
    dwm = ctypes.windll.dwmapi
    dwm.DwmGetWindowAttribute.argtypes = [W.HWND, W.DWORD, ctypes.c_void_p, W.DWORD]
except Exception:
    dwm = None
DWMWA_EXTENDED_FRAME_BOUNDS = 9


class BMI(ctypes.Structure):
    _fields_ = [('biSize', W.DWORD), ('biWidth', W.LONG), ('biHeight', W.LONG), ('biPlanes', W.WORD), ('biBitCount', W.WORD), ('biCompression', W.DWORD),
                ('biSizeImage', W.DWORD), ('biXPelsPerMeter', W.LONG), ('biYPelsPerMeter', W.LONG), ('biClrUsed', W.DWORD), ('biClrImportant', W.DWORD)]


def grab_screen(box):
    """예전 방식: box = (왼쪽, 위, 오른쪽, 아래) 화면 좌표 → PIL RGB 그림 (화면에 보이는 그대로 · 위에 덮인 창도 같이)"""
    x0, y0, x1, y1 = (int(v) for v in box); w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        raise ValueError('empty box')
    sdc = u32.GetDC(None); mdc = g32.CreateCompatibleDC(sdc); bmp = g32.CreateCompatibleBitmap(sdc, w, h); old = g32.SelectObject(mdc, bmp)
    try:
        if not g32.BitBlt(mdc, 0, 0, w, h, sdc, x0, y0, SRCCOPY):
            raise OSError('BitBlt failed')
        bi = BMI(ctypes.sizeof(BMI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(w * h * 4)
        g32.SelectObject(mdc, old)
        if not g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0):
            raise OSError('GetDIBits failed')
        return Image.frombuffer('RGB', (w, h), buf, 'raw', 'BGRX', 0, 1)
    finally:
        g32.DeleteObject(bmp); g32.DeleteDC(mdc); u32.ReleaseDC(None, sdc)


def _frame_origin(hwnd):
    """캡처 프레임의 왼쪽 위(화면 좌표)와 크기 — 창 캡처 프레임 = 그림자를 뺀 창 테두리(DWM extended frame bounds)"""
    r = W.RECT()
    if dwm is None or dwm.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        if not u32.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


class _GameCap:
    FPS_MS = 50            # 프레임 최소 간격(ms) — 트래커는 초당 10번까지 읽음
    WAIT = 0.25            # grab 이 다음 프레임을 기다리는 시간(초) — 넘기면(화면이 멈춰 프레임이 안 옴) 예전 방식
    RETRY = 20.0           # 캡처가 끊기거나 시작 실패하면 이만큼 뒤 다시 시도

    def __init__(self):
        self.lock = threading.Lock()
        self.hwnd = 0; self.ctl = None; self.req = []
        self.size = (0, 0); self.t_frame = 0.0; self.frames = 0
        self.retry_at = 0.0; self.starting = False; self.border = False
        self.err = ''; self.lib_ok = None; self.used = {'wgc': 0, 'gdi': 0}
        self.hot = {}          # 최근 1초 안에 쓴 자리 {네모: 시각} — 프레임마다 미리 잘라 둠
        self.cache = {}        # 마지막으로 잘라 준 그림 {(프레임 크기, 네모): 그림} — 화면이 안 바뀌면 Windows 가 새 프레임을 안 보내므로 그동안은 이것을 씀

    # ---------- 캡처 세션 ----------
    def _lib(self):
        if self.lib_ok is False:
            return None
        try:
            if 'cv2' not in sys.modules:   # windows-capture 는 그림 파일 저장에만 OpenCV 를 씀 → exe 에서는 빼고(--exclude-module cv2) 빈 모듈로
                try:
                    import cv2  # noqa: F401
                except Exception:
                    sys.modules['cv2'] = types.ModuleType('cv2')
            from windows_capture import WindowsCapture
            self.lib_ok = True
            return WindowsCapture
        except Exception as e:
            self.lib_ok = False; self.err = f'캡처 기능 없음: {type(e).__name__}: {e}'
            return None

    def set_game(self, hwnd):
        hwnd = int(hwnd or 0)
        with self.lock:
            if hwnd == self.hwnd:
                return
            old, self.ctl, self.hwnd = self.ctl, None, hwnd
            self.size = (0, 0); self.t_frame = 0.0; self.frames = 0; self.retry_at = 0.0; self.border = False; self.cache = {}; self.hot = {}
            for r in self.req:
                r['ev'].set()
            self.req = []
        self._stop(old)

    def _stop(self, ctl):
        if ctl is not None:
            try:
                ctl.stop()
            except Exception:
                pass

    def _ensure(self):
        """캡처가 없거나 끊겼으면 (다시 시도할 때가 됐을 때) 백그라운드에서 시작"""
        with self.lock:
            if not self.hwnd or self.starting or time.time() < self.retry_at:
                return
            if self.ctl is not None:
                try:
                    if not self.ctl.is_finished():
                        return
                except Exception:
                    pass
                self.ctl = None; self.err = self.err or '캡처가 끊김'
            self.starting = True; hwnd = self.hwnd
        threading.Thread(target=self._start, args=(hwnd,), daemon=True).start()

    def _start(self, hwnd):
        ctl = None
        try:
            WC = self._lib()
            if WC is None:
                return
            self.frames = 0   # 다시 시작할 때 예전 세션의 프레임 수로 「첫 프레임 왔음」이 되지 않게
            # 노란 테두리 끄기(draw_border=False)가 안 되는 Windows 면 실패할 수 있음 → 한 번 실패한 뒤에는 기본값으로
            wc = WC(cursor_capture=False, draw_border=None if self.border else False, minimum_update_interval=self.FPS_MS, window_hwnd=int(hwnd))

            @wc.event
            def on_frame_arrived(frame, capture_control):
                self._on_frame(hwnd, frame)

            @wc.event
            def on_closed():
                pass

            ctl = wc.start_free_threaded()
            t0 = time.time()
            while time.time() - t0 < 2.0 and self.frames == 0:   # 첫 프레임 확인
                if ctl.is_finished():
                    break
                time.sleep(0.05)
            if self.frames == 0:
                raise RuntimeError('첫 프레임이 오지 않음' if not ctl.is_finished() else '캡처가 바로 끝남')
            with self.lock:
                if hwnd == self.hwnd:
                    self.ctl, ctl = ctl, None; self.err = ''
        except Exception as e:
            with self.lock:
                self.err = f'창 캡처 시작 실패: {type(e).__name__}: {e}'
                if not self.border:
                    self.border = True; self.retry_at = time.time() + 1.0   # 테두리 끄기 빼고 한 번 더
                else:
                    self.border = False; self.retry_at = time.time() + self.RETRY
        finally:
            self._stop(ctl)
            with self.lock:
                self.starting = False

    def _on_frame(self, hwnd, frame):
        if hwnd != self.hwnd:
            return
        now = time.time(); self.frames += 1; self.size = (int(frame.width), int(frame.height))
        for fb in [k for k, t in list(self.hot.items()) if now - t > 1.0]:   # 1초 넘게 안 쓴 자리는 미리 자르지 않음
            self.hot.pop(fb, None)
        with self.lock:
            reqs, self.req = self.req, []
        want = set(list(self.hot)) | {r['fb'] for r in reqs}   # list(): grab 이 다른 스레드에서 hot 을 바꿔도 안전하게
        if want:
            buf = frame.frame_buffer          # (높이, 가로, BGRA) — 이 콜백 안에서만 유효 → 필요한 네모만 복사
            done = {}
            for fb in want:
                x0, y0, x1, y1 = fb
                if 0 <= x0 < x1 <= frame.width and 0 <= y0 < y1 <= frame.height:
                    done[fb] = buf[y0:y1, x0:x1, 2::-1].copy()   # BGRA → RGB
            if len(self.cache) > 16:
                self.cache = {}
            for fb, img in done.items():
                self.cache[(self.size, fb)] = (img, now)
            for r in reqs:
                r['img'] = done.get(r['fb'])
        self.t_frame = now
        for r in reqs:
            r['ev'].set()

    # ---------- 자르기 ----------
    def grab(self, box, hot=True):
        """hot=False 면 이 자리를 프레임마다 미리 잘라 두지 않음(화면 전체를 가끔 한 번 받을 때 — special.py). box(화면 좌표)가 게임 창 안이면 게임 창 캡처에서 잘라 PIL 그림 · 못 하면 None(→ 예전 방식)"""
        hwnd = self.hwnd
        if not hwnd or self.lib_ok is False:
            return None
        self._ensure()
        if self.ctl is None or not self.frames:
            return None
        o = _frame_origin(hwnd)
        if not o or (self.size[0] and (o[2], o[3]) != self.size):   # 창 크기 계산이 프레임과 안 맞음(배율 · 막 크기를 바꿈) → 예전 방식
            return None
        x0, y0, x1, y1 = (int(v) for v in box)
        fb = (x0 - o[0], y0 - o[1], x1 - o[0], y1 - o[1])
        if fb[0] < 0 or fb[1] < 0 or fb[2] > o[2] or fb[3] > o[3] or fb[2] <= fb[0] or fb[3] <= fb[1]:
            return None
        now = time.time()
        if hot:
            self.hot[fb] = now
        c = self.cache.get((self.size, fb))
        if c is not None and (c[1] >= self.t_frame or now - self.t_frame > 0.5):
            # 가장 최근 프레임에서 이미 잘라 둔 그림(자주 쓰는 자리는 프레임마다 미리 자름) — 기다리지 않음
            # 프레임이 멈춤(화면이 안 바뀜)이면 마지막 그림이 지금 화면과 같음
            return Image.fromarray(c[0], 'RGB')
        if now - self.t_frame > 0.5:   # 프레임이 멈췄는데 이 자리 그림이 없음 → 예전 방식
            return None
        r = {'fb': fb, 'ev': threading.Event(), 'img': None}
        with self.lock:
            self.req.append(r)
        r['ev'].wait(self.WAIT)
        if r['img'] is None:
            with self.lock:
                if r in self.req:
                    self.req.remove(r)
            return None
        return Image.fromarray(r['img'], 'RGB')

    def status(self):
        live = self.ctl is not None and self.frames > 0   # 화면이 멈춰 프레임이 안 와도 캡처는 살아 있음
        return {'mode': 'wgc' if live else 'gdi', 'frames': self.frames, 'size': list(self.size), 'err': self.err, 'used': dict(self.used)}


GAME = _GameCap()


def set_game(hwnd):
    """게임 창(HWND)을 알려 줌 — 0/None 이면 게임 창 캡처를 끔 (tracker2.game_rect 가 부름)"""
    try:
        GAME.set_game(hwnd)
    except Exception:
        pass


def status():
    return GAME.status()


def grab_once(box):
    """grab 과 같지만 그 자리를 프레임마다 미리 잘라 두지 않음 — 화면 전체를 0.4초에 한 번 받는 SPECIAL 키보 감지용(12-20)
    12-20 사용자 지시 「게임 창 그림만 · 위에 뭐가 있건」: 게임 창 캡처에서만 받음 — 이번에 못 받으면 None(그 차례는 건너뜀 · 화면 복사로 대신하지 않음 → 오버레이 · 알림 띠 · 다른 창을 보지 않음)
    창 캡처 기능 자체가 없는 PC(패키지 없음 · 옛 Windows)에서만 화면 복사"""
    try:
        img = GAME.grab(box, hot=False)
    except Exception:
        img = None
    if img is None and GAME.lib_ok is False:
        return grab_screen(box)
    return img


def grab_hot(box):
    """grab 과 같지만 창 캡처로 못 받은 차례는 None — 자리를 프레임마다 잘라 둠(상자 자동 체크용 · 12-27)"""
    try:
        img = GAME.grab(box)
    except Exception:
        img = None
    if img is None and GAME.lib_ok is False:
        return grab_screen(box)
    return img


def grab(box):
    """box = (왼쪽, 위, 오른쪽, 아래) 화면 좌표 → PIL RGB 그림. 게임 창 안쪽이면 게임 창 캡처(위에 덮인 창 무시), 아니면 · 안 되면 화면 복사"""
    try:
        img = GAME.grab(box)
    except Exception as e:
        img = None; GAME.err = f'창 캡처 오류: {type(e).__name__}: {e}'
    if img is not None:
        GAME.used['wgc'] += 1
        return img
    GAME.used['gdi'] += 1
    return grab_screen(box)
