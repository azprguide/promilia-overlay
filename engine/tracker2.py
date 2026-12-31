"""프로밀리아 가이드 트래커 (2026-11-26 · 예전 이름: 맵스 트래커 2) — 게임 메모리를 읽지 않는 화면 인식 방식

게임 화면 왼쪽 위의 미니맵을 캡처해서 프로밀리아 가이드 지도 그림과 맞춰 위치를 찾고(locator.py),
기존 트래커와 같은 웹소켓(ws://127.0.0.1:46822 · 같은 메시지 형식)으로 사이트 지도(/map 「내 위치」)에 보냄 — 사이트는 그대로 씀.
- 게임 프로세스에 접근하지 않음(메모리 읽기 · 주입 없음) · 관리자 권한이 필요 없음 · 화면을 다른 곳으로 보내지 않음
- 게임 창이 화면에 보여야 함(가려지거나 최소화되면 못 읽음) · 메뉴 · 지도 · 연출 화면에서는 위치를 잠시 놓침
- 정확도는 약 1m · 초당 5~10번 · 높이는 지형 높이(건물 위 · 공중은 반영 안 됨)
- 관측 기록: 게임의 관측 기록 화면을 글자 인식(OCR)으로 읽어 모음 (gacha_ocr.py)
- 예전 트래커(promilia-tracker · 메모리 방식 · 이제 안 씀)와 같은 포트를 쓰므로 둘을 같이 켤 수 없음
지도 자료는 처음 실행할 때 사이트에서 받아 exe 옆 maps/ 에 보관 · 설정은 promilia-tracker2.json
"""
import asyncio, base64, hashlib, json, os, struct, sys, time, threading
import ctypes, ctypes.wintypes as W
import diag
import atexit, urllib.request
import tls   # 12-02: 인증서 목록(Windows + certifi) — 공용 tls.py

APP = '프로밀리아 맵스 트래커 - 이미지'
VER = '2.4.5'   # 12-20 (2.4.5 · 오버레이 1.1.4): 관측 기록 쪽 번호 읽기(pagenum.py) · 화면 안내 띠(toast.py) · 인식 범위 맞추기(gcalib) · 이전 2.4.4:12-14 (2.4.4 · 사용자 지시 · 모험맵 오버레이 1.0.2 에 들어감): 미니맵 위치 맞추기 — 해상도 · 화면 비율 때문에 미니맵 테두리를 자동으로 못 찾는 PC 에서 지도 창이 게임 화면 왼쪽 위를 받아 원을 맞추면(웹소켓 calib · calib_msg) 그 창 크기에서는 그 자리를 씀(설정 geom_user) · 위치 메시지에 calib · ring 추가 · 12-06 (2.4.3): 메모리 트래커와 버전 맞춤 — 공용 진단 로그(diag.py)에서 사용자 이름이 admin 인 PC 의 로그 칸 이름이 가려지던 것만 고침 (화면 인식 쪽 수집 항목 · 동의는 그대로) · (2.4.2) 12-06 (2.4.2 · 사용자 지시): 트래커 안에서 업데이트 — 켤 때 새 버전이 있으면 창에 GitHub 릴리스 본문을 그대로 보여 주고 「업데이트」(받아서 해시 확인 · 바꿔 끼우고 다시 켬) · 「그대로 사용」 (updater.py · gui.py) · (2.4.1) 12-05 (2.4.1 · 사용자 지시): 관측 기록 카드에 빨간 「관측 기록 삭제하기」(이 PC 의 기록 파일을 비움 — 잘못 읽힌 기록이 사이트에 중복으로 들어가는 것 방지) · 게임을 끄면 트래커도 자동 종료(고급 설정에서 끌 수 있음) · (2.4.0) 12-05 (2.4.0) 두 트래커 함께 배포(사용자 지시): exe 이름 PromiliaTracker_image.exe · 창 위 제목 「프로밀리아 맵스 트래커 - 이미지」 · 두 트래커 버전 2.4.0 으로 맞춤(저장소는 그대로) · 12-04 (2.3.4): 2.3.2 뒤 미니맵을 전혀 못 찾던 PC(사용자 진단) — 먼 자리 · 덜 뚜렷한 후보의 두 번째 확인이 「4초 안 · 지도 1% 안」이라 지도 전체 찾기 한 번이 8초쯤 걸리는 PC 에선 늘 어긋났음 → 20초 안 · 움직인 만큼(초당 15m) 허용(locator.same_pend) · 12-04 (2.3.3): 관측 기록 10연 안 순서 바로잡음 — 게임 기록 화면은 10연 안에서도 최근이 위인데 위가 먼저 뽑힌 것으로 보내 (2쪽, 1쪽) · (4쪽, 3쪽) … 으로 쌓이고 5성 카운트가 틀렸음(사용자 제보) · 화면 순서를 통째로 뒤집어 보냄(gacha_ocr.chrono · 메시지 v 3) · 12-03: 미니맵이 없는 화면(연출 · 키보 포획 · 지도 없는 던전)에서 내 위치가 엉뚱한 곳(마을 등)으로 튀던 것 — 테두리가 안 보이면 새로 찾지 않음 · 마지막 위치에서 먼 자리는 두 번 확인 · 12-02: 인증서 검사 실패(certificate has expired) PC 에서도 지도 자료를 받게 — 최신 인증서 목록(certifi)을 함께 씀(tls.py) · 11-28: 다른 기기 연결(사이트 서버 중계 · 연결 코드 6자리) · 인식 통계 스위치가 눌리지 않던 것 고침 · 2.2.2: 지도 그림 판이 바뀌면 받아 둔 그림을 버리고 다시 받음 · 2.2.1: 통계 전송 중복 방지 · 조각 그림을 뒤에서 받음(받는 동안 위치 인식이 멈추지 않게) · 2.2.0: 원본 해상도 조각 그림으로 정밀 비교 · 후보 여러 곳 비교 · 익명 인식 통계 · 2.1.2: 덜 뚜렷한 후보도 두 번 연속 같은 자리면 붙음 (3440×1440 진단) · 2.1.1: 미니맵 테두리 오인식 거르기 · 기본 자리 번갈아 시험
PORT = 46822
MAP_URL = 'https://azprguide.xyz/map'   # 11-27: 사이트 새 주소 (지도 자료는 locator.py 가 받음)
# 새 버전 안내 (updater.py · 11-27): 이 저장소 Releases 에서 앞말 없는 태그(2.1.0 · v2.1.0)만 이 트래커의 새 버전으로 봄 — 메모리 트래커는 'mem-' 태그
REPO = 'azprguide/promilia-tracker-image'   # 12-05: 저장소 이름 바뀜(promilia-tracker → promilia-tracker-image · 옛 이름은 GitHub 가 넘겨줌)
TAG_PREFIX = ''
ORIGINS = ('https://azur-promilia.pages.dev', 'https://azprguide.xyz', 'https://www.azprguide.xyz', 'http://localhost:8791', 'http://127.0.0.1:8791')   # 11-27: 새 도메인 azprguide.xyz 추가   # 이 사이트에서만 연결 허용
WINDOW_TITLE = 'AzurPromilia'
HOLD_SEC = 3.0   # 12-18: 놓친 뒤 이 시간(초)까지는 마지막 위치를 그대로 보냄(잠깐 가려져도 지도에서 안 사라짐)
HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
CFG_PATH = os.path.join(HERE, 'promilia-tracker2.json')
u32 = ctypes.windll.user32
u32.FindWindowW.restype = W.HWND; u32.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]


class St:
    game = 'off'             # off · on
    state = 'idle'           # idle · nogame · search · lock
    msg = '시작하는 중…'
    pos = None
    since = 0.0
    t_lost = 0.0             # 12-18: 놓치기 시작한 시각 (끊김 시간 통계)
    est = False              # 12-20: 바다(물만 보임)라 마지막 위치를 추정으로 유지하는 중
    city = None
    score = 0.0
    gacha_count = 0
    gacha_status = ''
    debug = ''
    clients = 0
    server = 'off'           # off · on · error
    error = ''
    reacquire = threading.Event()
    reconnect = threading.Event()
    regeom = threading.Event()   # 12-14 미니맵 위치 맞추기: 맞춘 자리가 바뀜 → worker 가 자리를 다시 정함
    loc = None                   # worker 가 만든 Locator (calib_msg 가 씀)
    ring = 'none'                # 미니맵 자리: user(맞춘 자리) · auto(자동으로 찾음) · none(못 찾아 기본 자리)
    quit = False
    cfg = {'auto': True}
    hwnd = None
    remote = 'off'           # 다른 기기 연결: off · wait(연결 중) · on · error
    viewers = 0
    remote_msg = ''
    remote_restart = False


def load_cfg():
    try:
        St.cfg.update(json.load(open(CFG_PATH, encoding='utf-8')))
    except Exception:
        pass


def save_cfg():
    try:
        json.dump(St.cfg, open(CFG_PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass


# ---------- 인식 통계 (11-28 · 2.2.0): 성공 · 실패 이유 · 지도별 횟수만 익명으로 사이트에 보냄 (화면 · 위치 · 기기 정보 없음 · 설정에서 끌 수 있음) ----------
STATS_URL = os.environ.get('PG_STATS') or 'https://azprguide.xyz/api/tracker/stats'   # 시험할 땐 PG_STATS 로 로컬 서버 (운영에 쓰지 않게)
STATS_APP = ''   # 12-14: 모험맵 오버레이가 엔진으로 켰을 때 overlay.py 가 'overlay' 로 바꿈 → 통계 본문 'app' (사이트가 오버레이로 켠 것을 따로 셈)
class Stats:
    lock = threading.Lock(); ok = 0; fail = {}; maps = {}; hi = {}; res = ''; last = time.time()

    @classmethod
    def add(cls, d, k, n=1):
        with cls.lock:
            d[k] = d.get(k, 0) + n

    @classmethod
    def send(cls, force=False):
        if not St.cfg.get('stats', True):
            return
        with cls.lock:
            if not cls.res or (cls.ok == 0 and not cls.fail):
                return
            if not force and time.time() - cls.last < 900:
                return
            body = {'ver': VER, 'res': cls.res, 'ok': cls.ok, 'fail': cls.fail, 'maps': cls.maps, 'hi': cls.hi, 'app': STATS_APP}
            cls.ok = 0; cls.fail = {}; cls.maps = {}; cls.hi = {}; cls.last = time.time()
        try:
            req = urllib.request.Request(STATS_URL, data=json.dumps(body, ensure_ascii=False).encode(), headers={'content-type': 'application/json', 'User-Agent': 'PromiliaTracker2/' + VER}, method='POST')
            tls.urlopen(req, timeout=8).read()
        except Exception:
            pass


atexit.register(lambda: Stats.send(True))


def setstate(s, msg=''):
    St.state, St.msg = s, msg


def game_rect():
    """게임 창의 화면 안쪽 영역 (x, y, w, h) — 없거나 최소화면 None"""
    h = u32.FindWindowW(None, WINDOW_TITLE); St.hwnd = h
    try:   # 12-18 사용자 지시 「게임 창만 캡처」: 게임 창을 알려 주면 capture.grab 이 그 창 내용만 받음(오버레이 등 위에 덮인 창 무시 · 안 되면 예전 화면 복사)
        import capture
        capture.set_game(h)
    except Exception:
        pass
    if not h or u32.IsIconic(h):
        return None
    rc = W.RECT(); pt = W.POINT(0, 0)
    if not u32.GetClientRect(h, ctypes.byref(rc)) or not u32.ClientToScreen(h, ctypes.byref(pt)) or rc.bottom < 300:
        return None
    return pt.x, pt.y, rc.right, rc.bottom


def calib_msg(d):
    """12-14 미니맵 위치 맞추기 (사용자 지시 · 해상도 · 화면 비율에 따라 미니맵 자리가 달라 자동으로 못 찾는 경우) — 이 PC 의 지도 연결(127.0.0.1 웹소켓 · 허용된 사이트)에서만
    받음 { t:'calib', a:'shot' } → 게임 창 왼쪽 위(가로 35% · 세로 50% · 넓은 화면은 예상 자리까지)를 줄인 그림 + 지금 자리   · 그림은 이 PC 의 지도 창에만 가고 저장 · 전송하지 않음(다른 기기 연결로도 안 감)
    받음 { a:'set', w, h, cx, cy, R } → 둘레에서 실제 테두리에 붙여(snap_ring) 설정 geom_user['가로x세로'] 에 저장 — 그 창 크기에서는 자동 찾기 대신 이 자리
    받음 { a:'clear' } → 지금 창 크기의 맞춘 자리를 지우고 자동 찾기로"""
    import io
    import numpy as np
    import capture, locator
    a = str(d.get('a') or ''); r = game_rect(); loc = getattr(St, 'loc', None)
    if not r or not loc:
        return {'t': 'calib', 'a': a, 'ok': False, 'err': '게임 창을 찾지 못했습니다. 게임 화면이 보이게 한 뒤 다시 시도하십시오.'}
    x, y, w, h = r; key = f'{w}x{h}'
    if a == 'shot':
        ex = loc.expected(w, h)
        cw = int(min(w, max(w * 0.35, max(e[0] + e[2] * 1.6 for e in ex)))); ch = int(min(h, max(h * 0.5,max(e[1] + e[2] * 1.6 for e in ex))))
        img = capture.grab((x, y, x + cw, y + ch)).convert('RGB'); sc = min(1.0, 1600 / cw)
        if sc < 1:
            img = img.resize((max(1, round(cw * sc)), max(1, round(ch * sc))))
        buf = io.BytesIO(); img.save(buf, 'JPEG', quality=80)
        g = (loc.user.get((w, h)) or loc.geom or ex[0])[:3]
        return {'t': 'calib', 'a': 'shot', 'ok': True, 'img': 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode(), 'scale': sc, 'w': w, 'h': h,
                'geom': [float(v) for v in g], 'found': bool(loc.geom), 'user': (w, h) in loc.user}
    if a == 'set':
        try:
            cx, cy, R = (int(round(float(d.get(k)))) for k in ('cx', 'cy', 'R'))
            ok = (int(d.get('w')), int(d.get('h'))) == (w, h)
        except Exception:
            return {'t': 'calib', 'a': a, 'ok': False, 'err': '값이 올바르지 않습니다.'}
        if not ok:
            return {'t': 'calib', 'a': a, 'ok': False, 'err': '게임 창 크기가 바뀌었습니다. 창을 닫고 다시 맞춰 주십시오.'}
        if not (16 <= R <= min(w, h) // 2 and 0 <= cx < w and 0 <= cy < h):
            return {'t': 'calib', 'a': a, 'ok': False, 'err': '원이 게임 화면을 벗어났습니다.'}
        m = R + int(R * 0.27) + 24; x0, y0 = max(0, cx - m), max(0, cy - m); sc = 0.0
        try:
            g = np.asarray(capture.grab((x + x0, y + y0, x + min(w, cx + m), y + min(h, cy + m))).convert('L'), np.float32) / 255
            sx, sy, sR, s2 = locator.snap_ring(g, cx - x0, cy - y0, R)
            if s2 >= 0.05:
                cx, cy, R, sc = x0 + sx, y0 + sy, sR, float(s2)
        except Exception as e:
            diag.log('error', where='calib', err=f'{type(e).__name__}: {e}')
        St.cfg.setdefault('geom_user', {})[key] = [cx, cy, R, round(sc, 3)]; save_cfg()
        loc.user[(w, h)] = (cx, cy, R, sc); St.regeom.set()
        diag.log('calib', set=[cx, cy, R], score=round(sc, 3), w=w, h=h)
        return {'t': 'calib', 'a': 'done', 'ok': True, 'geom': [cx, cy, R], 'snap': sc > 0, 'user': True}
    if a == 'clear':
        St.cfg.get('geom_user', {}).pop(key, None); save_cfg()
        loc.user.pop((w, h), None); loc.geom = None; loc.geom_ok = False; St.regeom.set()
        diag.log('calib', clear=True, w=w, h=h)
        return {'t': 'calib', 'a': 'done', 'ok': True, 'geom': None, 'user': False}
    return {'t': 'calib', 'a': a, 'ok': False, 'err': '알 수 없는 요청입니다.'}


def worker():
    import capture
    import locator
    try:
        loc = locator.Locator(os.path.join(HERE, 'maps'), lambda s: setstate('idle', s), float(St.cfg.get('px_per_m') or locator.MM_PX_PER_M))
        for k, v in (St.cfg.get('geom_user') or {}).items():           # 12-14 미니맵 위치 맞추기: 저장해 둔 자리 {'가로x세로': [cx, cy, R, 점수]}
            try:
                kw, kh = (int(n) for n in k.split('x')); loc.user[(kw, kh)] = (int(v[0]), int(v[1]), int(v[2]), float(v[3]) if len(v) > 3 else 0.0)
            except Exception:
                pass
        St.loc = loc
    except Exception as e:
        St.error = f'지도 자료를 받지 못했어요 (인터넷 연결 확인): {type(e).__name__}'; setstate('idle', '지도 자료 없음'); diag.log('maps', ok=False, err=f'{type(e).__name__}: {e}'); return
    diag.log('maps', ok=True, maps=[f'{m.name}({m.id}) tex={m.tex} size={m.size[0]:.0f}m ppm={loc.ppm(m):.2f}' for m in loc.maps])
    names = {m.id: m.name for m in loc.maps}
    St.scenes = names
    miss = 0; t_lock = 0.0; wsize = None; alt_again = False
    while not St.quit:
        t0 = time.time()
        if St.reacquire.is_set() or St.reconnect.is_set():
            St.reacquire.clear(); St.reconnect.clear(); loc.cur = None
        if St.regeom.is_set():                                           # 12-14: 미니맵 위치를 맞췄거나 지움 → 자리를 다시 정하고 처음부터 찾음
            St.regeom.clear(); wsize = None; loc.cur = None; miss = 0
        r = game_rect()
        diag.game(getattr(St, 'hwnd', None), r)
        if not r:
            St.game = 'off'; St.pos = None; loc.cur = None; setstate('nogame', '게임 창을 찾는 중…'); time.sleep(1); continue
        St.game = 'on'; x, y, w, h = r
        Stats.res = f'{w}x{h}'
        if time.time() - Stats.last > 900:
            Stats.last = time.time()   # 2.2.1: 먼저 시각을 찍어 전송 스레드가 여러 개 뜨지 않게 (보낼 것이 없어도 15분 뒤에 다시 봄)
            threading.Thread(target=Stats.send, args=(True,), daemon=True).start()
        if (w, h) != wsize or miss % 40 == 12:                         # 창 크기가 바뀌었거나 오래 못 찾으면 미니맵 테두리를 다시 찾음 (21:9 등)
            wsize = (w, h)
            try:
                g, sc = loc.detect(lambda b: capture.grab((x + b[0], y + b[1], x + b[2], y + b[3])), w, h)
                St.ring = 'user' if (w, h) in loc.user else 'auto' if g else 'none'
                St.debug = f'미니맵 자리 {g} (맞춘 자리 · 테두리 {sc:.2f})' if St.ring == 'user' else f'미니맵 자리 {g} (테두리 {sc:.2f})' if g else f'미니맵 테두리를 못 찾아 기본 자리를 씀 ({sc:.2f})'
                if not g:
                    Stats.add(Stats.fail, '테두리 못 찾음')
                diag.log('ring', w=w, h=h, ratio=diag.ratio(w, h), found=bool(g), geom=[int(v) for v in g] if g else None, score=round(sc, 3), crop=list(loc.crop_box(w, h)),
                         cand=loc.cand, expect=[[round(v) for v in e] for e in loc.expected(w, h)], win=[x, y, w, h])   # 11-28: 후보 · 버린 이유 · 예상 자리 · 게임 창
            except Exception as e:
                loc.geom = None; St.debug = f'미니맵 자리 찾기 실패: {type(e).__name__}'; diag.log('error', where='ring', err=f'{type(e).__name__}: {e}')
        try:
            # 11-28: 찾은 테두리 자리로 6번 넘게 못 찾으면 기본 자리도 번갈아 시험 → 기본 자리에서 찾으면 찾은 테두리를 버림 (테두리 오인식에 묶여 있지 않게)
            #   12-03: 위치를 찾은 적 있는 테두리 자리(geom_ok)는 번갈아 시험하지 않음 — 미니맵이 없는 화면에서 기본 자리의 배경이 엉뚱한 곳과 맞던 것
            #   12-20: 기본 자리에서 「먼 자리 확인 중」(한 번 더 같은 자리면 붙음)이 나오면 다음 프레임도 기본 자리로 — 번갈아 보면 사이의 테두리 자리 프레임이 「테두리 안 보임」으로 확인을 지워
            #          다음 테두리 재탐색(약 1분)까지 못 붙던 것(순간 이동 · 로딩 중에 테두리를 8px 어긋나게 잡은 뒤 · 진단 로그 12-20 17:34)
            alt = bool(loc.geom) and not loc.geom_ok and miss >= 6 and (miss % 2 == 1 or alt_again)
            bx = loc.crop_box(w, h, use_geom=not alt); img = capture.grab((x + bx[0], y + bx[1], x + bx[2], y + bx[3]))
            # 12-03 (2.3.2): 지도 전체에서 새로 찾기 전에 미니맵 테두리가 보이는지 확인 (테두리 자리를 알 때만)
            rok = (lambda: loc.ring_present(lambda b: capture.grab((x + b[0], y + b[1], x + b[2], y + b[3])))) if loc.geom and not alt and loc.gate else None   # 12-14: 손으로 맞춘 자리가 테두리에 안 붙었으면(gate 꺼짐) 이 검사를 하지 않음
            res = loc.locate(img, rok)
            alt_again = alt and not res and getattr(loc, 'pend', None) is not None
            if res and alt:
                diag.log('ring', drop=[int(v) for v in loc.geom], why='기본 자리에서 찾음'); loc.geom = None
            elif res and loc.geom:
                loc.geom_ok = True
            cs = capture.status()   # 12-18: 캡처 방식(wgc = 게임 창만 · gdi = 화면 복사)이 바뀌면 진단 로그에 남김
            if cs['mode'] != getattr(St, 'cap_mode', None):
                St.cap_mode = cs['mode']; diag.log('capture', mode=cs['mode'], frames=cs['frames'], size=cs['size'], err=cs['err'])
            diag.frame(res, img, loc.info)
            if res:
                Stats.ok += 1; Stats.add(Stats.maps, res[1].name); Stats.add(Stats.hi, getattr(loc, 'via', '') or 'base')
            else:
                Stats.add(Stats.fail, (loc.info or {}).get('why') or '알 수 없음')
        except Exception as e:
            res = None; St.debug = f'화면을 읽지 못했어요: {type(e).__name__}'; diag.once('caperr', 'error', where='capture', err=f'{type(e).__name__}: {e}')
        if res:
            s, mp, u, v = res; St.score = s
            if miss and St.t_lost:   # 12-18: 끊겼다 다시 찾기까지 걸린 시간(익명 통계 · 1분 넘게는 메뉴 · 자리 비움으로 보고 안 셈) — 고친 뒤 나아졌는지 숫자로 봄
                g = time.time() - St.t_lost
                if g < 60:
                    Stats.add(Stats.hi, '끊김 1초 미만' if g < 1 else '끊김 1~3초' if g < 3 else '끊김 3~10초' if g < 10 else '끊김 10~60초')
            miss = 0; St.t_lost = 0.0; St.est = False
            if not t_lock:
                t_lock = time.time()
            St.pos = mp.world(u, v); St.city = int(mp.id); St.since = time.time()
            setstate('lock', f'미니맵으로 위치 찾음 (일치 {s * 100:.0f}%)')
            time.sleep(max(0.0, 0.1 - (time.time() - t0)))                 # 초당 10번까지
        else:
            miss += 1; t_lock = 0.0
            if miss == 1:
                St.t_lost = time.time()
            # 12-18 (사용자 지시 「끊김 개선」): 4번 놓치면(약 1초) 바로 위치를 지우던 것 → 마지막으로 찾은 뒤 HOLD_SEC 초까지는 마지막 위치를 그대로 보냄(이펙트 · 아이콘이 잠깐 가려도 안 끊김)
            if getattr(loc, 'hold', False) and St.pos:                    # 12-20 (사용자 지시 「바다 — 근처 찾기 완화 + 유지」): 물만 보이면 마지막 위치를 「추정」으로 유지
                St.est = True; setstate('lock', '바다 위 — 마지막 위치를 유지하는 중(추정)')
            elif time.time() - St.since > HOLD_SEC:
                St.est = False; St.pos = None; setstate('search', '미니맵을 찾는 중 — 게임 화면(미니맵)이 보이게 해 주세요')
            time.sleep(0.1 if miss < 10 else 0.25 if miss < 30 else 0.8)   # 놓친 직후엔 빨리 다시 · 오래 못 찾으면 천천히 (CPU 아낌)


# ---------- 웹소켓 서버 (표준 라이브러리 · 기존 트래커와 같은 메시지) ----------
GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'


def frame(text):
    b = text.encode(); n = len(b)
    hdr = bytes([0x81, n]) if n < 126 else bytes([0x81, 126]) + struct.pack('>H', n) if n < 65536 else bytes([0x81, 127]) + struct.pack('>Q', n)
    return hdr + b


async def read_frame(r):
    h = await r.readexactly(2); op = h[0] & 0x0F; n = h[1] & 0x7F
    if n == 126:
        n = struct.unpack('>H', await r.readexactly(2))[0]
    elif n == 127:
        n = struct.unpack('>Q', await r.readexactly(8))[0]
    mask = await r.readexactly(4) if h[1] & 0x80 else b'\0\0\0\0'
    data = bytearray(await r.readexactly(n))
    for i in range(n):
        data[i] ^= mask[i % 4]
    return op, bytes(data)


CHEST = None   # 상자 자동 체크 모듈 (켜졌으면 chest)


def pos_msg():
    """지도에 보내는 위치 메시지 (이 PC 의 지도 연결 · 다른 기기 연결 공용 · 예전 트래커와 같은 형식)"""
    msg = {'t': 'pos', 'app': 'promilia-tracker', 'v': 1, 'ver': VER, 'state': St.state, 'msg': St.msg, 'src': 'screen', 'gacha': St.gacha_count,
           'calib': 1, 'gcalib': 1, 'ring': St.ring, 'sp': 1 if St.cfg.get('special', False) else 0}   # 12-14: calib = 「미니맵 위치 맞추기」를 받을 수 있음(사이트가 버튼을 보여 줌) · ring = 지금 미니맵 자리(user · auto · none)
    if St.state == 'lock' and St.pos and (time.time() - St.since < HOLD_SEC or St.est):   # 12-20: est = 바다라 마지막 위치를 유지하는 중
        msg.update(x=round(float(St.pos[0]), 2), y=round(float(St.pos[1]), 2), z=round(float(St.pos[2]), 2))
        if St.est:
            msg['est'] = 1
        if St.city:
            msg['scene'] = St.city
    if CHEST:                                                  # 12-27 상자 자동 체크 (chest.py · 지도가 살펴 달라고 했을 때만 loot 가 붙음)
        msg['chest'] = 1; lt = CHEST.loot()
        if lt:
            msg['loot'] = lt
    return json.dumps(msg, ensure_ascii=False)


async def client(r, w):
    counted = False
    try:
        req = (await r.readuntil(b'\r\n\r\n')).decode('latin-1')
        hdr = {k.strip().lower(): v.strip() for k, v in (l.split(':', 1) for l in req.split('\r\n')[1:] if ':' in l)}
        if hdr.get('origin') not in ORIGINS or 'sec-websocket-key' not in hdr:
            diag.log('ws', ok=False, origin=hdr.get('origin', '')[:80], reason='허용 안 된 사이트' if hdr.get('origin') not in ORIGINS else '웹소켓 아님')
            w.write(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n'); await w.drain(); w.close(); return
        acc = base64.b64encode(hashlib.sha1((hdr['sec-websocket-key'] + GUID).encode()).digest()).decode()
        w.write(f'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {acc}\r\n\r\n'.encode())
        await w.drain(); St.clients += 1; counted = True; diag.log('ws', ok=True, origin=hdr.get('origin'), clients=St.clients)

        async def rx():
            while True:
                op, data = await read_frame(r)
                if op == 8:
                    return
                if op == 1:
                    try:
                        t = json.loads(data).get('t')
                        if t == 'reacquire':
                            St.reacquire.set()
                        elif t == 'calib':                                # 12-14 미니맵 위치 맞추기 (캡처 · 저장은 다른 스레드에서 — 위치 보내기를 막지 않게)
                            rep = await asyncio.to_thread(calib_msg, json.loads(data))
                            w.write(frame(json.dumps(rep, ensure_ascii=False))); await w.drain()
                        elif t == 'special':                              # 12-20 SPECIAL 키보 알림 켜기 · 끄기 (special.py)
                            St.cfg['special'] = bool(json.loads(data).get('on')); save_cfg()
                        elif t == 'chest':                                # 12-27 상자 자동 체크: 안 연 상자가 가까움
                            if CHEST:
                                CHEST.ask()
                        elif t == 'gcalib':                               # 12-20 관측 기록 인식 범위 맞추기 (gacha_ocr.calib_msg)
                            import gacha_ocr
                            rep = await asyncio.to_thread(gacha_ocr.calib_msg, json.loads(data), game_rect, save_cfg)
                            w.write(frame(json.dumps(rep, ensure_ascii=False))); await w.drain()
                        elif t == 'gacha_get':                            # 관측 기록 (gacha_ocr.py · 화면 글자 인식으로 모은 것)
                            import gacha_ocr
                            rep = gacha_ocr.on_message(data)
                            if rep:
                                w.write(frame(rep)); await w.drain()
                    except Exception:
                        pass
        task = asyncio.create_task(rx()); last = None
        while not task.done() and not St.quit:
            s = pos_msg()
            if s != last:
                w.write(frame(s)); await w.drain(); last = s
            await asyncio.sleep(0.05)
    except (asyncio.IncompleteReadError, ConnectionError, OSError):
        pass
    finally:
        if counted:
            St.clients -= 1
        try:
            w.close()
        except Exception:
            pass


def server_thread():
    async def run():
        try:
            srv = await asyncio.start_server(client, '127.0.0.1', PORT)
        except OSError as e:
            St.server = 'error'; St.error = f'웹소켓 포트 {PORT} 를 열 수 없어요 (트래커가 이미 켜져 있는지 확인해 주세요): {e}'; diag.log('server', ok=False, port=PORT, err=str(e)); return
        St.server = 'on'
        async with srv:
            while not St.quit:
                await asyncio.sleep(0.3)
    asyncio.run(run())


def main():
    global CHEST
    import updater
    UPDATED = updater.after_update()                                   # 2.4.2: 트래커 안에서 업데이트하고 다시 켜졌으면 옛 트래커가 끝나길 기다리고(포트) 옛 exe 를 지움
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)                     # 화면 좌표를 실제 px 로
    except Exception:
        pass
    load_cfg()
    diag.init(St.cfg, HERE, VER)                                         # 진단 로그 (동의했을 때만 · diag.py)
    threading.Thread(target=server_thread, daemon=True).start()
    threading.Thread(target=worker, daemon=True).start()
    import relay                                                     # 다른 기기 연결 (2.3.0 · 공용 relay.py · 켜 두었을 때만 사이트 서버에 붙음)
    relay.start(St, pos_msg, VER, diag.log)
    try:                                                             # 관측 기록 모으기 (화면 글자 인식)
        import gacha_ocr
        gacha_ocr.start(St, HERE, game_rect)
    except Exception as e:
        St.debug = f'관측 기록 기능을 켜지 못했어요: {e}'
    try:                                                             # 12-20 SPECIAL 키보 감지 (special.py · 게임 화면 전체를 0.4초마다 살핌 · 설정 special 로 끔)
        import special, toast, capture   # 12-20: capture 를 안 불러와 NameError 로 감지가 아예 안 켜지던 것(이미지 엔진) 수정

        def sp_notify(r, d=None, mark=None, crop=None, img=None, kind='sp'):   # kind 'rare' = 진귀한 키보(순간 화면은 남기지 않음)
            if img is not None:
                diag.shot(img, d[1].replace(' ', '') if d else '')
            ln, ar = special.dir_lines(d, kind); toast.show(ln, kind, r, 8.0, at=0.4, arrow=None if mark else ar, mark=mark, thumb=crop); special.beep(); st = special.status(); diag.log('special', what=kind, rare=st['rare'], alerts=st['alerts'], ms=st['ms'], dir=(d[1] if d else ''), at=st['at'], score=st['score'], num=st['num'], win=r[2:])   # score: 아이콘 0 ~ 1 · 글자로 찾았으면 음수
        special.start(St, HERE, game_rect, capture.grab_once, sp_notify, lambda: St.cfg.get('special', False), lambda: (St.pos[0], St.pos[2], St.city) if St.state == 'lock' and St.pos else None)   # 12-20 사용자 지시: 기본 꺼짐(Beta)
    except Exception as e:
        St.debug = f'SPECIAL 키보 감지를 켜지 못했어요: {e}'; diag.log('special_fail', err=f'{type(e).__name__}: {e}')
    try:                                                             # 12-27 상자 자동 체크 (chest.py · 지도가 살펴 달라고 한 동안만)
        import chest, capture
        chest.start(St, game_rect, capture.grab_hot); CHEST = chest
    except Exception as e:
        diag.log('chest_fail', err=f'{type(e).__name__}: {e}')
    if '--nogui' in sys.argv:
        try:
            while True:
                time.sleep(1); print(St.state, St.msg, St.city, [round(float(v), 1) for v in St.pos] if St.pos else None, St.error, flush=True)
        except KeyboardInterrupt:
            St.quit = True
    else:
        import gui, updater
        upd = updater.Updater(St, St.cfg.get('repo') or REPO, VER, APP, prefix=TAG_PREFIX, auto=lambda: St.cfg.get('autoupdate', True), asset='PromiliaTracker_image.exe')
        upd.start_auto()                                             # 켤 때 + 켜 둔 동안 6시간마다 조용히 확인 (설정에서 끌 수 있음)
        ico = os.path.join(getattr(sys, '_MEIPASS', HERE), 'assets', 'tracker.ico')
        gui.App(St, save_cfg, {'app': APP, 'ver': VER, 'port': PORT, 'map': MAP_URL, 'ico': ico, 'admin': lambda: True, 'diag': diag,
                               'upd': upd, 'repo_url': upd.repo_page(), 'remote': {'new_code': __import__('relay').new_code}, 'toggles': [('auto', '게임 창 자동 찾기'), ('stats', '인식 통계 익명으로 보내기')],
                               'gacha_clear': gacha_ocr.clear if 'gacha_ocr' in sys.modules else None, 'updated': UPDATED,
                               'game_alive': lambda: bool(u32.FindWindowW(None, WINDOW_TITLE)),   # 2.4.1 게임을 끄면 트래커도 종료 (창이 최소화돼도 있으면 켜진 것)
                               'info': f'웹소켓 ws://127.0.0.1:{PORT} · 연결 허용: azprguide.xyz · azur-promilia.pages.dev\n게임 화면의 미니맵만 캡처해요 (메모리 읽기 없음 · 화면은 PC 밖으로 보내지 않음)\n인식 통계: 성공 · 실패 횟수와 이유 · 지도 이름 · 화면 해상도만 15분마다 익명으로 보내요 (위치 · 화면 없음 · 위 스위치로 끌 수 있음)\n다른 기기 연결: 켜 둔 동안만 위치를 사이트 서버(azprguide.xyz)를 거쳐 코드로 연결한 기기에 전달해요 (저장하지 않음)'}).run()


if __name__ == '__main__':
    main()
