# -*- coding: utf-8 -*-
"""프로밀리아 가이드 모험맵 오버레이 (2026-12-13 사용자 지시)

1차: 「오버레이 실행 → 로그인 화면(회원 · 비회원) → 지도만 게임 위에 · 항목(모험맵 / 파밍루트) 선택은 별도 창 · 트래커(메모리 · 이미지 · 화면 공유) 내장」
2차(같은 날): 「모험맵을 그냥 옮겨 둔 것 같음 → 화면 왼쪽 툴바 · 사이트 아이콘(Sparkle)을 누르면 펼쳐지며 사이트 메뉴(가이드 · 모험맵 · 도감 · 관측 · 캠프 · 자료실)
  · 고르면 그 페이지를 오버레이 창으로 · 창마다 위 막대(_ㅁX 왼쪽)에 투명도 조절 막대(규칙 통일) · 모험맵 내 위치를 직관적으로 · 설정의 지도 창 투명도 삭제」
주요 목적: 모험맵 항목 체크 + 파밍 루트를 게임 위에 띄워 놓고 플레이

창 (모두 WebView2 = Windows 내장 엣지 엔진 · 같은 브라우저 저장소 · 모두 '항상 위')
- 시작 화면  /ov?v=start — 회원 로그인 · 비회원으로 시작 → 툴바
- 툴바      /ov?v=bar — 화면 왼쪽 · 접힘 = Sparkle 한 칸 · 펼침 = 사이트 메뉴 + 계정 · 클릭 통과 · 모두 숨기기 · 설정 · 끄기 (창 크기 = 페이지가 알려 준 내용 크기)
- 페이지 창  툴바에서 고른 사이트 페이지 (프로그램이 문서를 만들 때 html.pg-embed → 사이트 탑바 · 바닥 없이 내용만)
- 모험맵    항목 창 /map?ov=1 + 지도 창(항목 창 페이지가 window.open('', 'pgOvMap') 으로 연 창을 받아 넣으면 페이지가 지도 칸만 옮김 · 작은 창 PiP 방식)
- 설정 · 계정 /ov?v=set · /ov?v=start&acct=1
- 창 규칙(툴바 빼고 모두): 위 막대 = ✦ 제목(끌어 옮기기 · 두 번 = 최대화) · 투명도 막대(끌기 · 휠) · _ 숨기기(툴바에서 다시) · ㅁ 최대화 · X 닫기 · 가장자리 = 크기
- 클릭 통과(툴바 · 설정 · 단축키): 페이지 · 모험맵 창을 눌러도 아래 게임이 눌림 (툴바 · 시작 · 설정 · 계정 창은 그대로)
- 사이트 쪽 코드: promilia-guide/ov.html · assets/ov.js|css · map-page.js 「오버레이 프로그램」 묶음 · common.js PG_EMBED · theme.css html.pg-embed

내 위치(트래커) 엔진: 이 exe 를 `--engine mem|img` 로 한 번 더 켜서 트래커(engine\\tracker.py 메모리 · engine\\tracker2.py 이미지)의 main() 을 화면 없이(--nogui) 돌림
- 12-31 사용자 지시: 예전 트래커 폴더 세 개(promilia-tracker · -tracker2 · -tracker-common)는 없앰 → 엔진 소스는 engine\\ 하나 · `--engine sp` = SPECIAL 키보 감지만(위치 · 웹소켓 없음 · 트래커가 꺼져 있을 때)
- 같은 웹소켓 ws://127.0.0.1:46822 → 사이트 「내 위치」가 그대로 붙음 · 메모리 = 게임이 관리자 권한이라 고를 때만 관리자 권한(UAC)으로 켬
- 엔진 설정 · 지도 자료 · 진단 로그는 %LOCALAPPDATA%\\PromiliaOverlay\\engine-<mem|img>\\ · 오버레이가 꺼지면 엔진도 꺼짐(부모 프로세스 · 끄기 이벤트 감시)
- 이미 따로 켠 트래커가 포트를 쓰고 있으면 그 트래커에 붙음(external) · 화면 공유 = 사이트 방식 그대로
게임은 건드리지 않음: 오버레이는 별도 창일 뿐(주입 없음) · 메모리 엔진은 기존 메모리 트래커와 같이 읽기만

자료 폴더 %LOCALAPPDATA%\\PromiliaOverlay — settings.json(창 자리 · 투명도 · 단축키 · 클릭 통과) · overlay.log · WebView2\\(로그인 · 비회원 기록) · engine-*\\
실행 인수: --site <주소>(시험: http://127.0.0.1:8791) · --debug(개발자 도구 · 원격 디버깅 9333)
"""
import os
# 12-21 사용자 지시(램 줄이기): numpy 의 계산 라이브러리(OpenBLAS)가 코어 수만큼 스레드 · 버퍼를 잡아 약 480MB 를 예약함 → 1개로(엔진은 FFT · 작은 계산만 써서 속도 차이 없음)
# numpy 를 불러오기 전에 정해야 함 · 엔진(--engine)도 이 exe 라 같이 적용
for _k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
import sys
import json
import re
import time
import ctypes
import socket
import threading
import traceback
import subprocess
import webbrowser
from ctypes import wintypes
from urllib.parse import urlparse

VER = '1.1.9'   # 12-31(사용자 지시): SPECIAL 키보 알림을 트래커 없이도(--engine sp · 「트래커 연결 시에만 작동」) · 트래커 자동 실행 · 트래커 소스를 engine\ 으로 통합
# 이전 1.1.8: 12-29 다시 빌드(사용자 지시 「다시 빌드」 · 첫 빌드 b8a7b480 은 GitHub 에 안 올라감): 진귀한 키보 알림 · 12-29(사용자 지시 「1.1.8 빌드」): 창마다 잠금 · 투명도 막대 Sparkle · 게임 실행 시 자동 실행(--wait) · 게임 종료 시 자동 종료 · SPECIAL 알림 등 설정이 껐다 켜면 사라지던 것 · Alt+Tab 목록에 창이 나오던 것 · 1.1.7 은 GitHub 배포됨(dist 폴더 덮어쓰지 않음) · 그 앞 → 12-27 다시 빌드(사용자 지시 「1.1.7로 빌드해」): 게임 중 단축키(단축키만 받는 관리자 권한 도우미 --keys) · 근처 항목 단축키 기본 4 · 이름 「프로밀리아 오버레이」 · 12-27 첫 빌드 963d06df 도 1.1.7 로 배포됐음(구분 = state.hka) · 12-27 1.1.7(사용자 지시): 상자 자동 체크(Beta · chest.py · 두 엔진 공용) · 12-26 1.1.7(사용자 지시): 근처 항목 창(pgOvNear · 내 위치 50m 안 미발견 항목 · 클릭 통과를 켜도 눌림 · 단축키 기본 Z) · 1.1.6 은 GitHub 배포됨(dist 폴더 덮어쓰지 않음) · 그 앞 → 12-21 1.1.6(사용자 지시 「1.1.6으로 빌드」): SPECIAL 감지 기준 변경(글자 알림 뺌 · 아이콘 + 거리 숫자 + 3연속) · 그 앞 → 12-20 1.1.5(사용자 지시): SPECIAL 키보 감지(이미지 엔진 special.py · 화면 가운데 안내 + 알림음) · 파밍 루트 방향 안내 창(pgOvNav · 게임 화면 위 작은 띠 · 위 막대 없음 · 끌어서 옮김 · 초점 안 뺏음) · 1.1.4 는 GitHub 배포됨(dist 폴더 덮어쓰지 않음) · 이전: 12-20 1.1.4(사용자 지시): 관측 기록 이미지 방식 — 쪽 번호 「7/34」 를 숫자 모양으로 읽어 번호 자리에 놓음(pagenum.py) · 게임 화면 위 안내 띠 「신규 +N건 · 총 N건」(toast.py) · 다시 읽으면 틀린 순서 고쳐짐 · 인식 범위 맞추기(gcalib) · 1.1.3 은 GitHub 배포됨(dist 폴더 덮어쓰지 않음) · 이전: 12-20 1.1.3(사용자 지시): 이미지 엔진 바다 인식 — 미니맵이 물빛뿐이면 마지막 위치 근처만 낮은 기준으로 찾고, 못 찾으면 마지막 위치를 추정으로 유지(최대 90초 · locator.py SEA_*) · 이전: 12-19 1.1.2(사용자 지시): 메모리 방식 다시 넣음 — 사이트가 「이용 시 주의사항」 동의(「동의합니다」 입력) 뒤에만 켜고, 켤 때만 관리자 권한(실행 파일 자체는 관리자 권한 없음) · 메모리 로그 수집 범위 복구 · state.mem=1
# 이전: 12-18 1.1.1(사용자 지시): 이미지 트래커가 게임 창만 캡처(Windows.Graphics.Capture · engine\capture.py) — 오버레이 툴바 등이 미니맵을 덮어도 인식 · 1.1.0 은 dist 폴더 덮어쓰지 않음
# 이전: 12-18 1.1.0(사용자 지시): 메모리 방식 트래커(관리자 권한 · 게임 메모리 읽기) 삭제 — 이미지 방식만 · 사이트는 1.1.0 미만을 필수 업데이트로 막음 · 1.0.0~1.0.5 는 dist 폴더 덮어쓰지 않음
NAME = '프로밀리아 오버레이'


def _arg(name):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else ''


SITE = (_arg('--site') or 'https://azprguide.xyz').rstrip('/')
PANEL_URL = SITE + '/map?ov=1'
IN_HOSTS = {urlparse(SITE).hostname or '', 'azprguide.xyz', 'www.azprguide.xyz'}
LOGIN_HOSTS = ('accounts.google.com', 'accounts.google.co.kr')   # 구글 로그인(사이트 → 구글 → 사이트)은 창 안에서
DEBUG = '--debug' in sys.argv
PORT = 46822
FROZEN = getattr(sys, 'frozen', False)
BASE = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.abspath(__file__))
ENGINE_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'engine')   # 개발: 트래커 엔진 소스 (exe 에는 함께 들어 있음)
PROFILE = ''.join(c for c in _arg('--profile') if c.isalnum())[:20]   # 시험: 따로 도는 오버레이(자료 폴더 · 한 번만 실행 이름이 따로) — 켜 둔 오버레이를 건드리지 않고 확인
DATA = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'PromiliaOverlay' + ('-' + PROFILE if PROFILE else ''))
os.makedirs(DATA, exist_ok=True)
CFG_PATH = os.path.join(DATA, 'settings.json')
LOG_PATH = os.path.join(DATA, 'overlay.log')

DEF_CFG = dict(wins={}, alpha={}, bar_pos=None, click_through=False, diag='',   # diag = 로그 수집 동의 'yes' · 'no' (기존 트래커와 같은 동의 · 엔진 설정에도 같이 적음)      # wins = 창 자리 { 키: [x, y, w, h] } · alpha = 창 투명도 { 키: 0.2~1 }
               hk_toggle='Ctrl+Shift+M', hk_click='Ctrl+Shift+L', hk_near='4', hk_adm=False,
               # 12-29 사용자 제보 「SPECIAL 알림을 켰는데 껐다 켜면 꺼져 있음」: load_cfg 는 여기 있는 항목만 되살리는데 아래 넷이 빠져 있어 저장해도 켤 때마다 사라졌음 → 새 설정은 꼭 여기에도 적을 것
               special=None, diag_ver=None, icons={}, gacha_wh=0,
               sp_trk=False, trk_auto=False, trk_kind='',   # 12-31: SPECIAL 알림을 트래커가 켜져 있을 때만 · 다음에 켤 때 트래커 자동 실행(그때 쓸 방식 mem · img)
               locks={}, game_run=False, game_quit=False)        # 단축키: 오버레이 창 모두 숨기기 · 보이기 / 클릭 통과 / 가장 가까운 근처 항목 발견 처리(12-26)
C = dict(bg=(11, 11, 13), bar=(19, 19, 23), hov=(40, 40, 48), line=(42, 42, 49), tx=(241, 238, 230), tx2=(162, 159, 151),
         gold=(217, 181, 106), danger=(140, 35, 35))


# ── 기록 · 설정 ───────────────────────────────────────
def log(*a):
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 512 * 1024:
            os.replace(LOG_PATH, LOG_PATH + '.old')
        with open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')
    except Exception:
        pass


def load_cfg():
    cfg = json.loads(json.dumps(DEF_CFG))
    try:
        with open(CFG_PATH, encoding='utf-8') as f:
            cfg.update({k: v for k, v in json.load(f).items() if k in DEF_CFG})
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    try:
        tmp = CFG_PATH + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CFG_PATH)
    except Exception as e:
        log('설정 저장 실패', e)


# ── Win32 ─────────────────────────────────────────────
user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
shell32 = ctypes.WinDLL('shell32', use_last_error=True)
LONG_PTR = ctypes.c_ssize_t
user32.GetWindowLongPtrW.restype = LONG_PTR
user32.GetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int)
user32.SetWindowLongPtrW.restype = LONG_PTR
user32.SetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int, LONG_PTR)
user32.SetLayeredWindowAttributes.argtypes = (wintypes.HWND, wintypes.COLORREF, wintypes.BYTE, wintypes.DWORD)
user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
user32.SetTimer.restype = ctypes.c_size_t
user32.SetTimer.argtypes = (wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p)
user32.KillTimer.argtypes = (wintypes.HWND, ctypes.c_size_t)
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
user32.IsIconic.argtypes = (wintypes.HWND,)
user32.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.SendMessageW.restype = LONG_PTR
user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.OpenEventW.restype = wintypes.HANDLE
kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel32.WaitForMultipleObjects.argtypes = (wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL, wintypes.DWORD)
kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

class CURSORINFO(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('flags', wintypes.DWORD), ('hCursor', wintypes.HANDLE), ('pt', wintypes.POINT)]


user32.GetCursorInfo.argtypes = (ctypes.POINTER(CURSORINFO),)
user32.GetCapture.restype = wintypes.HWND
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_NOACTIVATE = 0x80000, 0x20, 0x08000000
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = 0x80, 0x40000
LWA_ALPHA = 2
HWND_TOPMOST, HWND_TOP = wintypes.HWND(-1), wintypes.HWND(0)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW, SWP_HIDEWINDOW = 1, 2, 0x10, 0x40, 0x80
SW_SHOWNOACTIVATE, SW_RESTORE = 4, 9
WM_NCLBUTTONDOWN, HTCAPTION, WM_HOTKEY, WM_QUIT, WM_APP, WM_TIMER = 0xA1, 2, 0x312, 0x12, 0x8000, 0x113
MOD = {'alt': 1, 'ctrl': 2, 'control': 2, 'shift': 4, 'win': 8}
MOD_NOREPEAT = 0x4000
SYNCHRONIZE = 0x00100000

try:   # 화면 배율을 직접 다룸 (4K 에서 흐려지지 않게)
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def parse_hotkey(spec):
    """'Ctrl+Shift+M' → (mods, vk) · 잘못되면 None"""
    if not spec:
        return None
    mods, vk = 0, None
    for p in [x.strip().lower() for x in str(spec).split('+') if x.strip()]:
        if p in MOD:
            mods |= MOD[p]
        elif len(p) == 1 and p.isalnum():
            vk = ord(p.upper())
        elif p[0] == 'f' and p[1:].isdigit() and 1 <= int(p[1:]) <= 24:
            vk = 0x70 + int(p[1:]) - 1
        else:
            return None
    return (mods, vk) if vk else None


def is_admin():
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def port_open():
    try:
        with socket.create_connection(('127.0.0.1', PORT), timeout=0.25):
            return True
    except OSError:
        return False


# ── 트래커 엔진 (이 exe 를 --engine 으로 켰을 때) ─────────
def run_engine():
    """기존 트래커(main · --nogui)를 그대로 돌림 — 웹소켓 서버 + 좌표 찾기 · 오버레이(부모)가 꺼지거나 끄기 이벤트가 오면 끝"""
    kind = _arg('--engine')
    parent = int(_arg('--parent') or 0)
    stop = _arg('--stop')
    eng_dir = os.path.join(DATA, 'engine-' + kind)
    os.makedirs(eng_dir, exist_ok=True)

    def elog(*a):
        try:
            with open(os.path.join(eng_dir, 'engine.log'), 'a', encoding='utf-8') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')
        except Exception:
            pass

    # 12-13 사용자 제보 「이미지 트래커 사용 중에 꺼짐으로 돌아감」: 트래커 main(--nogui)은 1초마다 상태를 print 하는데, exe 를 출력 연결(DEVNULL)과 함께 켜면
    #   그 출력이 cp949 로 열려 「미니맵을 찾는 중 — …」의 긴 줄표(—)를 못 써서 UnicodeEncodeError 로 엔진이 죽었음 → 출력은 UTF-8 로 버림
    try:
        sys.stdout = sys.stderr = open(os.devnull, 'w', encoding='utf-8', errors='replace')
    except Exception:
        pass

    def watch():
        hs = []
        if parent:
            h = kernel32.OpenProcess(SYNCHRONIZE, False, parent)
            if h:
                hs.append(h)
        if stop:
            h = kernel32.OpenEventW(SYNCHRONIZE, False, stop)
            if h:
                hs.append(h)
        if hs:
            arr = (wintypes.HANDLE * len(hs))(*hs)
            kernel32.WaitForMultipleObjects(len(hs), arr, False, 0xFFFFFFFF)
        else:
            while True:
                time.sleep(2)
                h = kernel32.OpenProcess(SYNCHRONIZE, False, parent) if parent else None
                if not h:
                    break
                kernel32.CloseHandle(h)
        # 12-14 사용자 지시: 이미지 엔진은 모아 둔 인식 통계를 15분마다 · 끌 때 보내는데, 여기서 os._exit 로 끝내면 「끌 때」(atexit)가 돌지 않아
        #   15분 안에 끈 사용은 한 번도 안 보내졌음 → 끝내기 전에 한 번 보냄(최대 4초 기다림 · 실패해도 조용히 · 설정에서 껐으면 안 보냄)
        try:
            S = getattr(ENG.get('T'), 'Stats', None)
            if S:
                th = threading.Thread(target=S.send, args=(True,), daemon=True)
                th.start(); th.join(4)
        except Exception:
            pass
        elog('끝 (오버레이 종료 또는 끄기)')
        os._exit(0)

    ENG = {}   # 불러온 트래커 모듈 (watch 가 끝낼 때 씀)
    threading.Thread(target=watch, daemon=True).start()
    if not FROZEN:   # 개발: 엔진 소스 폴더에서 불러옴
        sys.path.insert(0, ENGINE_SRC)
    sys.argv = [sys.argv[0], '--nogui']
    try:
        if kind == 'sp':
            return run_special(eng_dir, elog)
        import importlib
        T = importlib.import_module('tracker' if kind == 'mem' else 'tracker2')
        T.HERE = eng_dir
        T.STATS_APP = 'overlay'   # 12-14: 익명 통계에 「오버레이로 켬」 표시 (사이트 설정 → 트래커 통계 「켠 방식별」)
        ENG['T'] = T
        T.CFG_PATH = os.path.join(eng_dir, os.path.basename(T.CFG_PATH))
        if hasattr(T, 'SCENES_PATH'):   # 메모리 트래커의 장면 이름표 — exe 옆이 아니라 엔진 자료 폴더에
            T.SCENES_PATH = os.path.join(eng_dir, os.path.basename(T.SCENES_PATH))
        elog('시작', kind, getattr(T, 'VER', ''), '관리자' if is_admin() else '일반 권한')
        threading.Thread(target=engine_ctl, args=(T, eng_dir, elog), daemon=True).start()
        if kind == 'mem':   # 12-20 사용자 지시: 메모리 방식에서도 SPECIAL 키보 감지(화면 인식)를 함께 돌림 — 이미지 엔진은 스스로 켬
            threading.Thread(target=mem_special, args=(T, elog), daemon=True).start()
        T.main()
    except SystemExit:
        pass
    except Exception:
        elog('오류', traceback.format_exc())
        os._exit(3)


def run_special(eng_dir, elog):
    """12-31 사용자 지시 「SPECIAL 키보 알림은 트래커를 꺼도 사용 가능하도록」: 트래커 없이 감지만 돌리는 프로세스(--engine sp)
    감지는 게임 창 그림만 보므로 내 위치 · 관리자 권한 · 웹소켓이 필요 없음. 켜고 끄기는 오버레이(SpWatch) · 트래커 엔진이 켜지면 그 엔진이 감지하므로 이 프로세스는 꺼짐(두 번 알리지 않게)"""
    import types
    import diag
    path = os.path.join(eng_dir, SP_CFG)

    class St:
        cfg, game, quit = {}, 'on', False
    try:
        with open(path, encoding='utf-8') as f:
            St.cfg = dict(json.load(f))
    except (OSError, ValueError):
        pass
    St.cfg['special'] = True   # 켜 두었을 때만 이 프로세스가 돎

    def save():
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(St.cfg, f, ensure_ascii=False, indent=1)
        except OSError as e:
            elog('설정 저장 실패', e)
    T = types.SimpleNamespace(St=St, save_cfg=save)
    diag.init(St.cfg, eng_dir, VER, 'ocr')
    elog('시작 sp', VER)
    threading.Thread(target=engine_ctl, args=(T, eng_dir, elog), daemon=True).start()
    mem_special(T, elog, solo=True)
    while True:   # 끝내기는 run_engine 의 watch 가 함
        time.sleep(60)


def mem_special(T, elog, solo=False):
    """메모리 엔진 프로세스 안에서 이미지 엔진의 SPECIAL 키보 감지(special.py · capture.py · toast.py)를 돌림 — 위치는 메모리로 · 이 알림만 게임 화면 그림으로
    solo = 트래커 없이 감지만(run_special): 내 위치를 몰라 「같은 근처 다시 알림 막기」는 시간 기준(special.QUIET)만 · 상자 자동 체크 없음
    켜고 끄기 = 엔진 설정 special(기본 켜짐 · engine_ctl 의 op special 이 바꿈)"""
    try:
        import special, toast, capture, diag
        from ctypes import wintypes as WT
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # 화면 좌표를 실제 px 로(이미지 엔진과 같게)
        except Exception:
            pass
        u = ctypes.WinDLL('user32')
        u.FindWindowW.restype = WT.HWND; u.FindWindowW.argtypes = [WT.LPCWSTR, WT.LPCWSTR]
        u.IsIconic.argtypes = [WT.HWND]
        u.GetClientRect.argtypes = [WT.HWND, ctypes.POINTER(WT.RECT)]; u.ClientToScreen.argtypes = [WT.HWND, ctypes.POINTER(WT.POINT)]

        def rect():
            h = u.FindWindowW(None, 'AzurPromilia')
            try:
                capture.set_game(h)
            except Exception:
                pass
            if not h or u.IsIconic(h):
                return None
            rc = WT.RECT(); pt = WT.POINT(0, 0)
            if not u.GetClientRect(h, ctypes.byref(rc)) or not u.ClientToScreen(h, ctypes.byref(pt)) or rc.bottom < 300:
                return None
            return pt.x, pt.y, rc.right, rc.bottom

        class S:   # special.start 가 보는 것만
            game, quit = 'on', False

        def notify(r, d=None, mark=None, crop=None, img=None, kind='sp'):   # kind 'rare' = 진귀한 키보(12-29 · 순간 화면은 남기지 않음)
            try:
                if img is not None:
                    diag.shot(img, d[1].replace(' ', '') if d else '')
            except Exception:
                pass
            ln, ar = special.dir_lines(d, kind); toast.show(ln, kind, r, 8.0, at=0.4, arrow=None if mark else ar, mark=mark, thumb=crop); special.beep()
            try:
                st = special.status(); diag.log('special', what=kind, rare=st['rare'], alerts=st['alerts'], ms=st['ms'], dir=(d[1] if d else ''), at=st['at'], score=st['score'], num=st['num'], win=r[2:])
            except Exception:
                pass
        special.start(S, None, rect, capture.grab_once, notify, lambda: bool((getattr(getattr(T, 'St', None), 'cfg', None) or {}).get('special', False)),
                      lambda: (lambda t: (t.pos[0], t.pos[2], getattr(t, 'city', None)) if t and getattr(t, 'pos', None) else None)(getattr(T, 'St', None)))   # 12-21: 내 위치(같은 근처 다시 알림 막기)
        elog('SPECIAL 키보 감지 시작' + ('(트래커 없이)' if solo else '(메모리 방식)'))
        if solo:
            return
        import chest                                             # 12-27 상자 자동 체크: 화면 감지는 이미지 엔진 것을 그대로 (위치만 메모리)
        chest.start(S, rect, capture.grab_hot); T.CHEST = chest
    except Exception:
        elog('SPECIAL 키보 감지 켜기 실패', traceback.format_exc())


def engine_ctl(T, eng_dir, elog):
    """12-13 사용자 지시(외부 기기 연결 · 로그 생성): 오버레이 ↔ 엔진(별도 프로세스 · 메모리는 관리자 권한) 제어 — 엔진 폴더의 파일로 주고받음
    오버레이가 ctl-in.json { id, op } 를 쓰면 실행: remote { on } · remote_new · diag { yes } · dump(진단용 지금 상태 + 미니맵 조각을 dump\\ 에)
    엔진은 ctl-state.json 에 { remote, code, rstate, viewers, rerr, diag, done } 를 바뀔 때마다 씀 (외부 기기 연결 = 트래커의 relay.py 그대로 · 설정은 엔진 cfg)"""
    import diag
    import relay
    cin, cst = os.path.join(eng_dir, 'ctl-in.json'), os.path.join(eng_dir, 'ctl-state.json')
    for p in (cin, cst):   # 지난번 실행에서 남은 것
        try:
            os.remove(p)
        except OSError:
            pass
    last_id, done, last = None, None, None
    while True:
        St = T.St
        try:
            if os.path.exists(cin):
                with open(cin, encoding='utf-8') as f:
                    d = json.load(f)
                if d.get('id') != last_id:
                    last_id, op = d.get('id'), d.get('op')
                    if op == 'remote':
                        St.cfg['remote'] = bool(d.get('on'))
                        if St.cfg['remote'] and not St.cfg.get('remote_code'):
                            St.cfg['remote_code'] = relay.new_code()
                        T.save_cfg()
                    elif op == 'remote_new':
                        St.cfg['remote_code'] = relay.new_code()
                        St.remote_restart = True
                        T.save_cfg()
                    elif op == 'diag':
                        St.cfg['diag'], St.cfg['diag_ver'] = ('yes' if d.get('yes') else 'no'), diag.CONSENT_VER
                        T.save_cfg()
                        diag.set_on(bool(d.get('yes')))
                    elif op == 'special':       # 12-20 SPECIAL 키보 알림 켜기 · 끄기 (이미지 엔진 special.py 가 설정 special 을 봄)
                        St.cfg['special'] = bool(d.get('on'))
                        T.save_cfg()
                    elif op == 'sp_test':       # 12-20 시험용: SPECIAL 알림을 한 번 냄(화면 캡처 · 원 · 띠가 실제와 같은 길로 나오는지 확인)
                        import special
                        special.test_fire()
                    elif op == 'gacha_clear':   # 12-20 「서버 기록 삭제」: 엔진이 들고 있는 관측 기록 + 그 파일을 지움 (이미지 gacha_ocr.clear · 메모리 gacha_history.clear)
                        for mn in ('gacha_ocr', 'gacha_history'):
                            f_ = getattr(sys.modules.get(mn), 'clear', None)
                            if f_:
                                f_()
                    elif op == 'dump':
                        dd = os.path.join(eng_dir, 'dump')
                        os.makedirs(dd, exist_ok=True)
                        for n in os.listdir(dd):
                            os.remove(os.path.join(dd, n))
                        snap = {k: getattr(St, k, None) for k in ('state', 'msg', 'game', 'server', 'clients', 'error', 'debug', 'city', 'method')}
                        snap['score'] = round(float(getattr(St, 'score', 0) or 0), 3)
                        try:   # 12-20 SPECIAL 키보 감지 · 게임 창 캡처 상태(안 울릴 때 원인 확인용)
                            import special, capture, toast
                            snap['special'] = dict(special.status(), cfg=bool(St.cfg.get('special', False)), shots=len(diag.S.get('shots') or []), shot_err=diag.S.get('shot_err', ''), thread=bool(special._S.get('thread')), toast_dead=bool(toast._S.get('dead')))
                            snap['capture'] = capture.status()
                            import chest
                            snap['chest'] = chest.status()       # 12-27 상자 자동 체크
                        except Exception as e:
                            snap['special'] = f'{type(e).__name__}: {e}'
                        with open(os.path.join(dd, '엔진상태.json'), 'w', encoding='utf-8') as f:
                            json.dump(snap, f, ensure_ascii=False, indent=1, default=str)
                        for i, (t, im) in enumerate(list(diag.S.get('crops') or [])):
                            im.save(os.path.join(dd, f'미니맵_{i + 1}_{time.strftime("%H%M%S", time.localtime(t))}.png'), 'PNG')
                        for n, b in (diag.shot_files() if hasattr(diag, 'shot_files') else []):   # 12-20 SPECIAL 키보 알림 순간의 화면(최근 3장)
                            with open(os.path.join(dd, n), 'wb') as f:
                                f.write(b)
                    done = last_id
            s = json.dumps(dict(remote=bool(St.cfg.get('remote')), code=St.cfg.get('remote_code') or '', rstate=getattr(St, 'remote', 'off'),
                                viewers=int(getattr(St, 'viewers', 0) or 0), rerr=bool(getattr(St, 'remote_msg', '')), diag=diag.consent(St.cfg) or '', done=done),
                           ensure_ascii=False)
            if s != last:
                tmp = cst + '.tmp'
                with open(tmp, 'w', encoding='utf-8') as f:
                    f.write(s)
                os.replace(tmp, cst)
                last = s
        except Exception as e:
            elog('제어 오류', type(e).__name__, e)
        time.sleep(0.35)


class SEI(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('fMask', wintypes.ULONG), ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR), ('lpDirectory', wintypes.LPCWSTR), ('nShow', ctypes.c_int),
                ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p), ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY),
                ('dwHotKey', wintypes.DWORD), ('hIconOrMonitor', wintypes.HANDLE), ('hProcess', wintypes.HANDLE)]


shell32.ShellExecuteExW.argtypes = (ctypes.POINTER(SEI),)


class Engine:
    """엔진 켜기 · 끄기 · 상태(off · starting · ready · external · denied · failed · exited) — 상태가 바뀌면 on_change()"""

    def __init__(self, on_change):
        self.kind, self.state, self.gen = 'off', 'off', 0
        self.proc = None       # 일반 권한: Popen
        self.hproc = None      # 관리자 권한: ShellExecuteEx 핸들
        self.ev = None
        self.on_change = on_change
        self.lock = threading.Lock()

    def _set(self, gen, state):
        if gen != self.gen or self.state == state:
            return
        self.state = state
        log('엔진', self.kind, state)
        self.on_change()

    def _cmd(self, extra):
        if FROZEN:
            return sys.executable, extra
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), 'pythonw.exe')
        return (pyw if os.path.exists(pyw) else py), [os.path.abspath(__file__)] + extra

    def start(self, kind):
        with self.lock:
            self._stop()
            self.gen += 1
            gen, self.kind = self.gen, kind
            self.state = 'off'
        if kind not in ('mem', 'img'):   # 12-19 1.1.2: 메모리 다시
            self.kind = 'off'
            self.on_change()
            return
        threading.Thread(target=self._run, args=(gen, kind), daemon=True).start()

    def _run(self, gen, kind):
        if port_open():
            return self._set(gen, 'external')   # 따로 켠 트래커가 이미 있음 → 그 트래커에 붙음
        self._set(gen, 'starting')
        name = f'Local\\PromiliaOverlay.stop.{os.getpid()}.{gen}'
        ev = kernel32.CreateEventW(None, True, False, name)
        exe, args = self._cmd(['--engine', kind, '--parent', str(os.getpid()), '--stop', name] + (['--profile', PROFILE] if PROFILE else []))   # 시험 프로필이면 엔진 자료도 그 폴더
        try:
            if kind == 'mem' and not is_admin():   # 게임이 관리자 권한 → 메모리 읽기도 관리자 권한
                sei = SEI(cbSize=ctypes.sizeof(SEI), fMask=0x40 | 0x400, lpVerb='runas', lpFile=exe,   # NOCLOSEPROCESS · FLAG_NO_UI
                          lpParameters=subprocess.list2cmdline(args), lpDirectory=DATA, nShow=0)
                if not shell32.ShellExecuteExW(ctypes.byref(sei)):
                    err = ctypes.get_last_error()
                    kernel32.CloseHandle(ev)
                    return self._set(gen, 'denied' if err == 1223 else 'failed')
                with self.lock:
                    if gen != self.gen:
                        kernel32.SetEvent(ev)
                        return
                    self.hproc, self.ev = sei.hProcess, ev
            else:
                p = subprocess.Popen([exe] + args, cwd=DATA, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=0x08000000)   # CREATE_NO_WINDOW
                with self.lock:
                    if gen != self.gen:
                        kernel32.SetEvent(ev)
                        return
                    self.proc, self.ev = p, ev
        except Exception as e:
            log('엔진 시작 실패', e)
            return self._set(gen, 'failed')
        t0 = time.time()
        while gen == self.gen:   # 포트가 열리면 ready · 프로세스가 끝나면 exited
            if self._dead():
                # 12-13: 엔진이 예상 밖으로 끝나면 이미지 엔진은 5분에 3번까지 저절로 다시 켬(메모리는 관리자 권한 창이 또 떠서 다시 켜지 않음)
                now = time.time()
                self.crashes = [t for t in getattr(self, 'crashes', []) if now - t < 300] + [now]
                log('엔진 끝남', kind, '(다시 켬)' if kind == 'img' and len(self.crashes) <= 3 else '')
                if kind == 'img' and len(self.crashes) <= 3:
                    threading.Thread(target=lambda: (time.sleep(1.5), gen == self.gen and self.start(kind)), daemon=True).start()
                    return self._set(gen, 'starting')
                return self._set(gen, 'exited')
            if self.state != 'ready' and port_open():
                self._set(gen, 'ready')
            if self.state == 'starting' and time.time() - t0 > 60:
                self._set(gen, 'failed')
            time.sleep(0.4)

    def _dead(self):
        if self.proc is not None:
            return self.proc.poll() is not None
        if self.hproc:
            code = wintypes.DWORD()
            return bool(kernel32.GetExitCodeProcess(self.hproc, ctypes.byref(code))) and code.value != 259   # STILL_ACTIVE
        return False

    def _stop(self):
        if self.ev:
            kernel32.SetEvent(self.ev)
        p, hp = self.proc, self.hproc
        if p is not None:
            try:
                p.wait(3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        if hp:
            kernel32.WaitForSingleObject(hp, 3000)
            kernel32.CloseHandle(hp)
        if self.ev:
            kernel32.CloseHandle(self.ev)
        self.proc = self.hproc = self.ev = None
        if p is not None or hp:   # 포트가 닫힐 때까지 잠깐 (바로 다시 켤 때 '따로 켠 트래커'로 잘못 보지 않게)
            for _ in range(15):
                if not port_open():
                    break
                time.sleep(0.2)

    def stop(self):
        with self.lock:
            self.gen += 1
            self._stop()
            self.kind, self.state = 'off', 'off'


SP_CFG = 'special.json'   # engine-sp 폴더의 설정(로그 수집 동의만)


class SpWatch:
    """12-31: SPECIAL 키보 감지만 돌리는 프로세스(--engine sp) 하나를 켜고 끔 — sync(켤지) 를 계속 불러 줌"""

    def __init__(self, cmd):
        self.cmd, self.proc, self.ev, self.fails, self.n = cmd, None, None, [], 0

    def live(self):
        return self.proc is not None and self.proc.poll() is None

    def sync(self, want):
        if self.proc is not None and not self.live():   # 예상 밖으로 꺼짐 → 5분에 3번까지만 다시 켬
            now = time.time()
            self.fails = [t for t in self.fails if now - t < 300] + [now]
            log('SPECIAL 감지 프로세스 끝남', self.proc.returncode)
            self._clear()
        if not want:
            return self.stop()
        if self.proc is not None or len([t for t in self.fails if time.time() - t < 300]) >= 3:
            return
        self.n += 1
        name = f'Local\\PromiliaOverlay.sp.{os.getpid()}.{self.n}'
        self.ev = kernel32.CreateEventW(None, True, False, name)
        exe, args = self.cmd(['--engine', 'sp', '--parent', str(os.getpid()), '--stop', name] + (['--profile', PROFILE] if PROFILE else []))
        try:
            self.proc = subprocess.Popen([exe] + args, cwd=DATA, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)   # CREATE_NO_WINDOW
            log('SPECIAL 감지 시작(트래커 없이)')
        except OSError as e:
            self.fails.append(time.time())
            log('SPECIAL 감지 시작 실패', e)
            self._clear()

    def stop(self):
        p = self.proc
        if p is None:
            return
        if self.ev:
            kernel32.SetEvent(self.ev)
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            p.kill()
        log('SPECIAL 감지 끔')
        self._clear()

    def _clear(self):
        if self.ev:
            kernel32.CloseHandle(self.ev)
        self.proc = self.ev = None


# ── 게임 중 단축키 (12-27 사용자 지시) ───────────────────────
# 확인한 원인: 게임이 관리자 권한이라 게임 창이 앞이면 일반 권한 프로그램에는 키보드 입력이 전혀 안 옴(RegisterHotKey 도) · 관리자 권한이면 옴
# → 이 exe 를 `--keys` 로 한 번 더, 관리자 권한으로 켜서 단축키만 받음(화면 · 웹 · 게임 메모리에 손대지 않음). 오버레이 자체는 일반 권한 그대로
#   오버레이 → 도우미: 공유 메모리 .in { hk, near, pause } · 도우미 → 오버레이: 공유 메모리 .out { ready, ok } + 이벤트 3개(toggle · click · near)
KEY_NAMES = ('toggle', 'click', 'near')
KEY_MAP = 4096


def map_put(m, obj):
    d = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    if len(d) < KEY_MAP - 1:
        m[:len(d) + 1] = d + b'\0'


def map_get(m):
    try:
        return json.loads(bytes(m[:]).split(b'\0', 1)[0].decode('utf-8'))
    except Exception:   # 아직 비었거나 쓰는 중
        return None


def run_keys():
    import mmap
    base = _arg('--keys')
    parent = kernel32.OpenProcess(SYNCHRONIZE, False, int(_arg('--parent') or 0))
    stop = kernel32.OpenEventW(SYNCHRONIZE, False, base + '.stop')
    evs = [kernel32.OpenEventW(0x0002, False, base + '.' + k) for k in KEY_NAMES]
    if not parent or not stop or not all(evs):
        return
    mi, mo = mmap.mmap(-1, KEY_MAP, base + '.in'), mmap.mmap(-1, KEY_MAP, base + '.out')
    on, ok, cur, sent = {}, {}, None, None   # on: 등록해 둔 것 { 번호: (mods, vk) } · ok: 등록 결과

    def want(c):
        w = {}
        if not c or c.get('pause') or not c.get('go'):   # go = 오버레이가 자기 등록을 푼 뒤(같은 키는 두 곳에 등록할 수 없음)
            return w
        for i, k in enumerate(KEY_NAMES):
            hk = parse_hotkey((c.get('hk') or {}).get(k))
            if hk and k == 'near':   # 게임이 앞이고 근처 항목 창이 떠 있을 때만(그 밖에는 그 키를 그대로 쓰게)
                g = int(user32.FindWindowW(None, 'AzurPromilia') or 0)
                if not c.get('near') or not g or g != int(user32.GetForegroundWindow() or 0):
                    continue
            if hk:
                w[i + 1] = hk
        return w

    msg = wintypes.MSG()
    user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
    tm = user32.SetTimer(None, 0, 100, None)
    bad = {}
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == WM_HOTKEY and 1 <= msg.wParam <= 3:
            kernel32.SetEvent(evs[msg.wParam - 1])
            continue
        if msg.message != WM_TIMER:
            continue
        if kernel32.WaitForSingleObject(parent, 0) == 0 or kernel32.WaitForSingleObject(stop, 0) == 0:
            break
        c = map_get(mi) or cur
        if c != cur:
            cur, bad = c, {}
            ok = {}
        w = want(cur)
        for i in [i for i in on if w.get(i) != on[i]]:
            user32.UnregisterHotKey(None, i)
            del on[i]
        for i, hk in w.items():
            if i in on or bad.get(i) == hk:
                continue
            good = bool(user32.RegisterHotKey(None, i, hk[0] | MOD_NOREPEAT, hk[1]))
            ok[KEY_NAMES[i - 1]] = good
            if good:
                on[i] = hk
            else:
                bad[i] = hk
        out = {'ready': 1, 'ok': ok}
        if json.dumps(out) != sent:
            sent = json.dumps(out)
            map_put(mo, out)
    user32.KillTimer(None, tm)
    for i in on:
        user32.UnregisterHotKey(None, i)


class Keys:
    """게임 중 단축키 도우미 켜기 · 끄기 · 상태(off · starting · on · denied · failed)"""

    def __init__(self, cmd, on_key, on_change):
        self.cmd, self.on_key, self.on_change = cmd, on_key, on_change
        self.state, self.gen, self.ok, self.last = 'off', 0, {}, None
        self.h = self.mi = self.mo = None
        self.evs, self.lock = [], threading.Lock()

    def _set(self, gen, state):
        if gen == self.gen and state != self.state:
            self.state = state
            log('게임 중 단축키', state)
            self.on_change()

    def conf(self, obj):   # 단축키 · 근처 항목 창 · 잠시 멈춤이 바뀔 때마다
        self.last = obj
        m = self.mi
        if m is not None:
            try:
                map_put(m, obj)
            except ValueError:
                pass

    def start(self):
        with self.lock:
            if self.state in ('starting', 'on'):
                return
            self.gen += 1
            self.state = 'starting'
            gen = self.gen
        self.on_change()
        threading.Thread(target=self._run, args=(gen,), daemon=True).start()

    def _run(self, gen):
        import mmap
        base = f'Local\\PromiliaOverlay.keys.{os.getpid()}.{gen}'
        stop = kernel32.CreateEventW(None, True, False, base + '.stop')
        evs = [kernel32.CreateEventW(None, False, False, base + '.' + k) for k in KEY_NAMES]
        mi, mo = mmap.mmap(-1, KEY_MAP, base + '.in'), mmap.mmap(-1, KEY_MAP, base + '.out')
        h, end = None, 'failed'
        try:
            exe, args = self.cmd(['--keys', base, '--parent', str(os.getpid())])
            sei = SEI(cbSize=ctypes.sizeof(SEI), fMask=0x40 | 0x400, lpVerb=_arg('--keys-verb') or 'runas', lpFile=exe,   # --keys-verb open = 시험(권한 창 없이)
                      lpParameters=subprocess.list2cmdline(args), lpDirectory=DATA, nShow=0)
            if not shell32.ShellExecuteExW(ctypes.byref(sei)):
                end = 'denied' if ctypes.get_last_error() == 1223 else 'failed'
                return
            h = sei.hProcess
            with self.lock:
                if gen != self.gen:
                    kernel32.SetEvent(stop)
                    return
                self.stop_ev, self.h, self.mi, self.mo = stop, h, mi, mo
            if self.last is not None:
                map_put(mi, self.last)
            arr = (wintypes.HANDLE * 4)(h, *evs)
            t0 = time.time()
            while gen == self.gen:
                n = kernel32.WaitForMultipleObjects(4, arr, False, 200)
                if n == 0:   # 도우미가 끝남
                    end = 'failed'
                    return
                if 1 <= n <= 3:
                    self.on_key(KEY_NAMES[n - 1])
                    continue
                o = map_get(mo)
                if o and o.get('ready'):
                    if o.get('ok') != self.ok:
                        self.ok = o.get('ok') or {}
                        if self.state == 'on':
                            self.on_change()
                    self._set(gen, 'on')
                elif time.time() - t0 > 60:
                    return
        except Exception as e:
            log('게임 중 단축키 오류', e)
        finally:
            with self.lock:
                if self.mi is mi:
                    self.h = self.mi = self.mo = None
            kernel32.SetEvent(stop)
            if h:
                kernel32.WaitForSingleObject(h, 1500)
                kernel32.CloseHandle(h)
            for e in (stop, *evs):
                kernel32.CloseHandle(e)
            mi.close()
            mo.close()
            self._set(gen, end)
            self.on_change()   # 도우미가 키를 놓은 뒤에 오버레이가 다시 등록

    def stop(self):
        with self.lock:
            self.gen += 1
            self.state, self.ok = 'off', {}


# ── 한 번만 실행 (두 번째로 켜면 켜진 쪽 항목 창을 보여 줌) ──
SHOW_EVENT = 'Local\\PromiliaOverlay.show' + PROFILE


# ── 게임에 맞춰 켜기 · 끄기 (12-29 사용자 지시 · 설정에서 켬 · 기본 꺼짐) ──
# 자동 실행: 윈도우 시작 프로그램에 이 exe 를 `--wait` 로 등록 → 화면 없이 3초마다 실행 중인 프로그램 이름만 보다가 게임이 켜지면 오버레이를 켜고 자신은 끝남.
#   오버레이가 떠 있는 동안에는 대기 프로그램이 없음(업데이트 때 exe 를 붙잡지 않게) · 오버레이를 끌 때 다시 켬(`--after` = 지금 켜져 있는 게임이 한 번 꺼진 뒤부터)
# 자동 종료: 게임이 켜진 것을 본 뒤 10초 넘게 없으면 끔. 게임 파일 · 메모리는 보지 않음
GAME_EXE = ((PROFILE and _arg('--game')) or 'AzurPromilia.exe').lower()   # --game = 시험 프로필에서만(다른 프로그램을 게임으로 봄)
RUN_KEY, RUN_NAME = r'Software\Microsoft\Windows\CurrentVersion\Run', 'PromiliaOverlay' + ('-' + PROFILE if PROFILE else '')


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
                ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD), ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG),
                ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260)]


kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
kernel32.Process32FirstW.argtypes = kernel32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
kernel32.OpenMutexW.restype = wintypes.HANDLE
kernel32.OpenMutexW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)


def game_on():
    """게임이 실행 중인지 (목록을 못 읽으면 None)"""
    h = kernel32.CreateToolhelp32Snapshot(2, 0)
    if not h or h == ctypes.c_void_p(-1).value:
        return None
    try:
        e = PROCESSENTRY32W(dwSize=ctypes.sizeof(PROCESSENTRY32W))
        ok = kernel32.Process32FirstW(h, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == GAME_EXE:
                return True
            ok = kernel32.Process32NextW(h, ctypes.byref(e))
        return False
    finally:
        kernel32.CloseHandle(h)


def self_cmd(extra):
    if PROFILE:   # 시험 프로필은 시험 인자를 그대로 넘김
        extra = extra + ['--profile', PROFILE, '--site', SITE, '--game', GAME_EXE]
    if FROZEN:
        return [sys.executable] + extra
    pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    return [pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__)] + extra


def clean_env():   # exe 가 자기 자신을 새로 켤 때: PyInstaller 변수를 지워야 새 exe 가 자기 임시 폴더를 씀
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('_PYI', '_MEIPASS', 'PYINSTALLER'))}
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def spawn_self(extra):
    try:
        subprocess.Popen(self_cmd(extra), env=clean_env(), close_fds=True, cwd=DATA)
        return True
    except OSError as e:
        log('다시 켜기 실패', extra, e)
        return False


def autorun_set(on):
    """윈도우 시작 프로그램 등록 · 지움 (이 사용자만 · 관리자 권한 필요 없음) → 됐으면 True"""
    import winreg
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(self_cmd(['--wait'])))
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError as e:
        log('시작 프로그램 등록 실패', e)
        return False


def run_wait():
    """대기 프로그램 (`--wait`) — 화면 없음"""
    kernel32.CreateMutexW(None, False, 'Local\\PromiliaOverlay.wait' + PROFILE)
    if ctypes.get_last_error() == 183 or not load_cfg()['game_run']:
        return
    pid = int(_arg('--parent') or 0)
    h = kernel32.OpenProcess(SYNCHRONIZE, False, pid) if pid else None
    if h:   # 끄는 중인 오버레이가 다 꺼질 때까지
        kernel32.WaitForSingleObject(h, 20000)
        kernel32.CloseHandle(h)
    armed = '--after' not in sys.argv
    while True:
        m = kernel32.OpenMutexW(SYNCHRONIZE, False, 'Local\\PromiliaOverlay.single' + PROFILE)
        if m:   # 사용자가 직접 켰음 → 끌 때 오버레이가 다시 대기를 켬
            kernel32.CloseHandle(m)
            return
        on = game_on()
        if on is False:
            armed = True
        elif on and armed:
            log('게임이 켜져 오버레이를 켬')
            spawn_self(['--auto'])
            return
        time.sleep(3)


def single_instance():
    kernel32.CreateMutexW(None, False, 'Local\\PromiliaOverlay.single' + PROFILE)
    if ctypes.get_last_error() == 183:
        h = kernel32.OpenEventW(0x0002, False, SHOW_EVENT)
        if h:
            kernel32.SetEvent(h)
        return False
    return True


# ── 화면 ──────────────────────────────────────────────
def run_ui():
    import clr
    clr.AddReference('System.Windows.Forms')
    clr.AddReference('System.Drawing')
    ctypes.WinDLL(os.path.join(BASE, 'wv2', 'WebView2Loader.dll'))
    clr.AddReference(os.path.join(BASE, 'wv2', 'Microsoft.Web.WebView2.Core.dll'))
    clr.AddReference(os.path.join(BASE, 'wv2', 'Microsoft.Web.WebView2.WinForms.dll'))
    import System.Windows.Forms as WF
    import System.Drawing.Drawing2D as D2
    from System import Action, IntPtr, String
    from System.Reflection import BindingFlags
    from System.Threading.Tasks import Task
    from System.Drawing import Color, Font, FontStyle, Size, Point, PointF, Icon, Rectangle, ContentAlignment, Pen, SolidBrush
    from Microsoft.Web.WebView2.WinForms import WebView2
    from Microsoft.Web.WebView2.Core import CoreWebView2Environment, CoreWebView2EnvironmentOptions, CoreWebView2PermissionState

    WF.Application.EnableVisualStyles()
    cfg = load_cfg()
    cfg.setdefault('wins', {})
    cfg.setdefault('alpha', {})
    if not isinstance(cfg['wins'], dict):
        cfg['wins'] = {}
    if not cfg.get('gacha_wh'):   # 1.0.4: 예전의 큰 크기(880×900)로 저장된 관측 기록 수집 창 자리를 한 번만 지움
        cfg['wins'].pop('/ov?v=gacha', None)
        cfg['gacha_wh'] = 1
    if not isinstance(cfg['alpha'], dict):
        cfg['alpha'] = {}
    if not isinstance(cfg['locks'], dict):
        cfg['locks'] = {}
    if cfg['special'] is None:   # 예전 버전에서 잃어버린 값 — 이미지 엔진 설정에는 남아 있음
        try:
            with open(os.path.join(DATA, 'engine-img', 'promilia-tracker2.json'), encoding='utf-8') as f:
                cfg['special'] = bool(json.load(f).get('special'))
        except (OSError, ValueError, AttributeError):
            cfg['special'] = False
    S = (user32.GetDpiForSystem() or 96) / 96.0
    px = lambda v: int(round(v * S))
    col = lambda k: Color.FromArgb(*C[k])
    ui_font, ui_bold, small_font = Font('Malgun Gothic', 9.0), Font('Malgun Gothic', 9.0, FontStyle.Bold), Font('Malgun Gothic', 7.5, FontStyle.Bold)
    nt_font = Font('Malgun Gothic', 10.5, FontStyle.Bold)   # 화면 위 알림 제목
    ico_font, sym_font = Font('Segoe MDL2 Assets', 9.0), Font('Segoe UI Symbol', 10.0)
    ico_path = os.path.join(BASE, 'assets', 'overlay.ico')
    app_icon = Icon(ico_path) if os.path.exists(ico_path) else None
    st = dict(click=bool(cfg.get('click_through')), env=None, quitting=False, started=False, hk_ok={}, hk_tid=None, hk_pause=False,
              all_hidden=False, hidden_keys=[], n_pages=0, near_want=False, near_top=None, near_on=False)
    W = {}   # 열린 창: 키 → OvWin  (bar · start · acct · set · /map · /map:view · /map:dt · 페이지 주소)
    DT = '/map:dt'   # 12-16 모험맵 댓글 · 사진 창(사이트 보기 방식 「따로 된 창」 · pgOvDt) — X 는 숨기기만(다음에 항목을 누르면 다시 씀) · 모험맵을 닫을 때 같이 닫음
    NAV = '/map:nav'   # 12-20 파밍 루트 방향 안내 창(pgOvNav) — 위 막대 없는 작은 띠 · 페이지가 크기를 알려 줌(navsize) · 안내가 끝나면 페이지가 닫음 · 모험맵을 닫을 때 같이 닫음
    NEAR = '/map:near'   # 12-26 근처 항목 창(pgOvNear) — 위 막대 없는 작은 목록 · 클릭 통과를 켜도 눌림 · 크기(nearsize)와 보이기(nearwin · 근처에 항목이 없으면 숨김)는 페이지가 알려 줌 · 모험맵을 닫을 때 같이 닫음
    BAND = (NAV, NEAR)   # 게임 위에 떠 있는 띠 창
    NO_CT = ('bar', 'start', 'acct', 'set')   # 클릭 통과를 걸지 않는 창
    tip = WF.ToolTip()
    # 문서가 막 만들어진 때는 <html> 이 아직 없음 → 생기는 즉시 pg-embed (첫 화면 전에 · 사이트 탑바 · 바닥 숨김 = theme.css · 사이트 common.js 도 UA 로 한 번 더)
    EMBED_JS = ("(function(){var a=function(){var e=document.documentElement;if(e){e.classList.add('pg-embed');return true}};"
                "if(!a()){new MutationObserver(function(m,o){if(a())o.disconnect()}).observe(document,{childList:true})}})();")

    def hwnd_of(form):
        return int(form.Handle.ToInt64())

    def no_alttab(form):
        """12-28 사용자 지시: 오버레이 창은 Alt+Tab · 작업 보기에 나오지 않음 — ShowInTaskbar=False 는 작업 표시줄에서만 빠져서 보조 창(TOOLWINDOW) 표시를 붙임
        HandleCreated 안에서 바로 붙이면 WinForms 가 창 만들기를 마치며 지워서(12-28 확인) 만들기가 끝난 뒤 · 화면에 보일 때마다 붙임"""
        def mark(_s=None, _e=None):
            hw = hwnd_of(form)
            user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, (user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
        form.HandleCreated += lambda _s, _e: form.BeginInvoke(Action(mark))
        form.VisibleChanged += lambda _s, _e: mark() if form.Visible and form.IsHandleCreated else None

    def dwm(form, attr, val):
        try:
            v = wintypes.DWORD(val)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd_of(form)), attr, ctypes.byref(v), 4)
        except Exception:
            pass

    def wa_():
        return WF.Screen.PrimaryScreen.WorkingArea

    def on_screen(r):
        return any(sc.WorkingArea.IntersectsWith(Rectangle(r.X + 40, r.Y + 8, max(60, r.Width - 80), 30)) for sc in WF.Screen.AllScreens)

    def invoke(fn):
        try:
            if not st['quitting'] and host_form.IsHandleCreated:
                host_form.BeginInvoke(Action(fn))
        except Exception:
            pass

    def host_of(u):
        try:
            return (urlparse(u).hostname or '').lower()
        except Exception:
            return ''

    def star_path(cx, cy, r):   # 네 갈래 별 — 24 칸 그림의 M12 1.5C12.9 8 16 11.1 22.5 12 … 을 그 자리 · 크기로
        k, gp = r / 10.5, D2.GraphicsPath()
        P = lambda x, y: PointF(float(cx + (x - 12) * k), float(cy + (y - 12) * k))
        for a, b, c, d in (((12, 1.5), (12.9, 8), (16, 11.1), (22.5, 12)), ((22.5, 12), (16, 12.9), (12.9, 16), (12, 22.5)),
                           ((12, 22.5), (11.1, 16), (8, 12.9), (1.5, 12)), ((1.5, 12), (8, 11.1), (11.1, 8), (12, 1.5))):
            gp.AddBezier(P(*a), P(*b), P(*c), P(*d))
        gp.CloseFigure()
        return gp

    # ── 창마다 잠금 (12-29 사용자 지시) ──
    # 잠근 창은 창 전체가 마우스를 게임으로 넘겨서(WS_EX_TRANSPARENT) 자물쇠도 못 누름 → 마우스가 위 막대에 오는 동안만 넘기지 않음. 잠근 창이 보일 때만 도는 타이머
    def lock_wins():
        return [w for w in list(W.values()) if w.bar is not None and w.key not in NO_CT]

    def all_locked():   # 「모든 창 잠금」 표시 — 열린 창이 모두 잠겨 있으면 켜짐
        ws = lock_wins()
        return all(w.locked() for w in ws) if ws else st['click']

    def lock_tick(_s=None, _e=None):
        ws = [w for w in lock_wins() if w.locked() and w.form.Visible]
        if not ws:
            return lock_t.Stop()
        if user32.GetCapture():   # 막대 · 투명도 손잡이를 끄는 중
            return
        ci = CURSORINFO(cbSize=ctypes.sizeof(CURSORINFO))
        see = bool(user32.GetCursorInfo(ctypes.byref(ci))) and ci.flags != 0   # 게임이 마우스를 감춘 동안(시점 조작)은 막대도 넘김
        pt = Point(ci.pt.x, ci.pt.y)
        for w in ws:
            over = see and w.bar.RectangleToScreen(w.bar.ClientRectangle).Contains(pt)
            if over != w.over:
                w.over = over
                w.apply_style()
    lock_t = WF.Timer()
    lock_t.Interval = 40
    lock_t.Tick += lock_tick

    def double_buffer(ctrl):
        try:
            ctrl.GetType().GetProperty('DoubleBuffered', BindingFlags.NonPublic | BindingFlags.Instance).SetValue(ctrl, True, None)
        except Exception:
            pass

    # ══════════ 오버레이 창 (모든 창 같은 규칙: 위 막대 = 제목 · 투명도 막대 · _ ㅁ X) ══════════
    class OvWin:
        def __init__(self, key, title, url, bounds, bar=True, alpha=0.95, map_view=False, page=False):
            self.key, self.url, self.map_view, self.page = key, url, map_view, page
            self.pair = None
            self.icon, self.iconized = None, False   # 모험맵 한쪽을 접었을 때의 작은 아이콘 창
            self.closing = False
            self.bar = self.slider = self.b_lock = None
            self.over = False            # 마우스가 위 막대에 있음(잠근 창도 막대는 눌림)
            self.pending = None          # 지도 창: 팝업을 받을 준비가 되면 할 일
            self.alpha = float(cfg['alpha'].get(key, 0.94 if key in BAND else alpha)) if (bar or key in ('bar',) + BAND) else 1.0   # 툴바도 투명도(툴바 아래 막대 · 12-13)
            self.alpha = min(1.0, max(0.2, self.alpha))
            f = self.form = WF.Form()
            no_alttab(f)
            f.Text = ''
            f.ShowInTaskbar = False
            f.TopMost = True
            f.StartPosition = WF.FormStartPosition.Manual
            f.BackColor = col('bg')
            if app_icon:
                f.Icon = app_icon
            if bar:
                f.ControlBox = False
                f.FormBorderStyle = WF.FormBorderStyle.Sizable   # 제목 줄 없는 크기 조절 창(가장자리를 끌어 크기 조절)
                f.MinimumSize = Size(*min_size(key))   # 12-16 사용자 지시: 필터 가로폭만 제한
            else:
                f.FormBorderStyle = getattr(WF.FormBorderStyle, 'None')
            f.Bounds = bounds
            wv = self.wv = WebView2()
            wv.DefaultBackgroundColor = Color.FromArgb(13, 16, 20) if map_view else col('bg' if bar else 'bar')
            wv.Dock = WF.DockStyle.Fill
            f.Controls.Add(wv)
            if bar:
                self._make_bar(title)
            f.FormClosing += self._closing
            f.ResizeEnd += lambda _s, _e: (self.remember(), save_cfg(cfg))
            bc = C['gold'] if key in BAND else C['line']   # 방향 안내 창은 금색 테두리(띠 자체에는 테두리 없음)
            f.Shown += lambda _s, _e: (dwm(f, 20, 1), dwm(f, 34, bc[0] | (bc[1] << 8) | (bc[2] << 16)), dwm(f, 33, 2), self.apply_style())
            wv.CoreWebView2InitializationCompleted += self._ready
            if st['env'] is not None:
                wv.EnsureCoreWebView2Async(st['env'])
            W[key] = self

        # ── 위 막대 ──
        def _make_bar(self, title):
            f = self.form
            bar = self.bar = WF.Panel()
            bar.Dock = WF.DockStyle.Top
            bar.Height = px(32)
            bar.BackColor = col('bar')
            mark = WF.Label()
            mark.Text, mark.Font, mark.ForeColor, mark.BackColor = '✦', sym_font, col('gold'), col('bar')
            mark.Dock = WF.DockStyle.Left
            mark.Width = px(30)
            mark.TextAlign = ContentAlignment.MiddleCenter
            lab = self.title = WF.Label()
            lab.Text, lab.Font, lab.ForeColor, lab.BackColor = title, ui_bold, col('tx2'), col('bar')
            lab.Dock = WF.DockStyle.Fill
            lab.TextAlign = ContentAlignment.MiddleLeft
            lab.AutoEllipsis = True
            bar.Controls.Add(lab)   # Fill 은 먼저 넣어 마지막에 자리를 잡게
            bar.Controls.Add(mark)

            def drag(_s, e):
                if e.Button == WF.MouseButtons.Left:
                    if e.Clicks == 2:
                        return self.toggle_max()
                    user32.ReleaseCapture()
                    user32.SendMessageW(hwnd_of(f), WM_NCLBUTTONDOWN, HTCAPTION, 0)
            for c in (bar, lab, mark):
                c.MouseDown += drag
            # 투명도 막대 (_ ㅁ X 왼쪽 · 사용자 지시)
            sl = self.slider = WF.Panel()
            sl.Dock = WF.DockStyle.Right
            sl.Width = px(132)
            sl.BackColor = col('bar')
            sl.Cursor = WF.Cursors.Hand
            double_buffer(sl)
            tip.SetToolTip(sl, '창 투명도 — 끌거나 휠로 조절 (오른쪽 끝 = 불투명)')
            sl.Paint += self._paint_slider
            sl.MouseDown += self._slide
            sl.MouseMove += lambda _s, e: self._slide(_s, e) if e.Button == WF.MouseButtons.Left else None
            sl.MouseUp += lambda _s, _e: self.save_alpha()
            sl.MouseWheel += lambda _s, e: (self.set_alpha(self.alpha + (0.05 if e.Delta > 0 else -0.05)), self.save_alpha())
            sl.MouseEnter += lambda _s, _e: sl.Focus()
            bar.Controls.Add(sl)
            if self.key not in NO_CT:   # 12-29 사용자 지시: 창마다 따로 잠금(클릭 통과) — 투명도 막대 바로 오른쪽
                self.b_lock = self._btn('', '', self.toggle_lock, lock=True)
            # 12-16 사용자 지시: 단추는 _ · X 둘만 — 최대화는 위 막대 두 번 누르기 · 모험맵의 _ 는 작은 아이콘으로 접기(예전엔 아이콘 없이 숨었음)
            fold = self.key in ('/map', '/map:view', DT)
            self.b_min = self._btn('', '작은 아이콘으로 접기' if fold else '숨기기 (툴바에서 다시 열기)', self.to_icon if fold else self.hide)
            self._btn('', '닫기' if self.key == DT or not fold else '모험맵 닫기 (필터 · 지도 함께)', self.close, danger=True)
            f.Controls.Add(bar)   # 막대가 먼저 자리를 잡고(위) 나머지를 페이지가 채움

        def _btn(self, glyph, tiptext, fn, danger=False, lock=False):
            b = WF.Label()
            b.Text, b.Font, b.ForeColor, b.BackColor = glyph, ico_font, col('tx2'), col('bar')
            b.TextAlign = ContentAlignment.MiddleCenter
            b.Width = px(42)
            b.Dock = WF.DockStyle.Right
            hov = col('danger') if danger else col('hov')
            on = lambda: lock and self.locked()   # 잠근 자물쇠는 금색

            def enter(_s, _e):
                b.BackColor, b.ForeColor = hov, col('gold' if on() else 'tx')

            def leave(_s, _e):
                b.BackColor, b.ForeColor = col('bar'), col('gold' if on() else 'tx2')
            b.MouseEnter += enter
            b.MouseLeave += leave
            # 누르는 순간 동작 (12-13): 비활성 창을 누르면 활성화되며 웹 화면이 포커스를 가져가 「손 뗌」이 사라져 Click 이 안 됐음(두 번 눌러야 했음)
            b.MouseDown += lambda _s, e: fn() if e.Button == WF.MouseButtons.Left else None
            tip.SetToolTip(b, tiptext)
            self.bar.Controls.Add(b)   # 나중에 넣은 것이 더 오른쪽
            return b

        def locked(self):   # 이 창의 잠금 = 창마다 고른 값 · 없으면 「모든 창 잠금」 값
            return self.bar is not None and self.key not in NO_CT and bool(cfg['locks'].get(self.key, st['click']))

        def toggle_lock(self):
            cfg['locks'][self.key] = not self.locked()
            save_cfg(cfg)
            self.over = True   # 방금 막대를 눌렀음
            self.apply_style()
            push_state()

        def paint_lock(self):
            b, v = self.b_lock, self.locked()
            if b is None or getattr(self, 'lock_v', None) == v:
                return
            self.lock_v = v
            b.Text, b.ForeColor = chr(0xE72E if v else 0xE785), col('gold' if v else 'tx2')
            tip.SetToolTip(b, '잠금 해제 (창을 다시 누를 수 있음)' if v else '이 창 잠금 (창 안을 눌러도 아래 게임이 눌림 · 위 막대는 그대로 눌림)')

        def _track(self):
            w, h = self.slider.Width, self.slider.Height
            return px(44), w - px(14), h / 2.0

        def _paint_slider(self, _s, e):
            g = e.Graphics
            g.SmoothingMode = D2.SmoothingMode.AntiAlias
            x0, x1, y = self._track()
            xv = x0 + (x1 - x0) * (self.alpha - 0.2) / 0.8
            g.DrawString(f'{int(round(self.alpha * 100))}%', small_font, SolidBrush(col('tx2')), PointF(float(px(4)), float(y - px(8))))
            pen = Pen(col('line'), float(px(4)))
            pen.StartCap = pen.EndCap = D2.LineCap.Round
            g.DrawLine(pen, float(x0), float(y), float(x1), float(y))
            br = D2.LinearGradientBrush(PointF(float(x0), float(y)), PointF(float(max(xv, x0 + 1)), float(y)), Color.FromArgb(185, 138, 58), Color.FromArgb(243, 220, 160))
            pg = Pen(br, float(px(4)))
            pg.StartCap = pg.EndCap = D2.LineCap.Round
            g.DrawLine(pg, float(x0), float(y), float(xv), float(y))
            # 12-29 사용자 지시: 손잡이 = 사이트와 같은 Sparkle(네 갈래 별 · codex-dialog.css 의 그림과 같은 모양 · 색)
            r = float(px(9))
            halo, star = star_path(xv, y, r * 1.22), star_path(xv, y, r)
            g.FillPath(SolidBrush(Color.FromArgb(70, *C['gold'])), halo)
            sb = D2.LinearGradientBrush(PointF(float(xv - r), float(y - r)), PointF(float(xv + r), float(y + r)), Color.FromArgb(255, 243, 196), Color.FromArgb(184, 134, 47))
            g.FillPath(sb, star)
            g.DrawPath(Pen(Color.FromArgb(122, 90, 28), float(S)), star)

        def _slide(self, _s, e):
            x0, x1, _y = self._track()
            self.set_alpha(0.2 + 0.8 * min(1.0, max(0.0, (e.X - x0) / float(max(1, x1 - x0)))))

        def set_alpha(self, a):
            self.alpha = round(min(1.0, max(0.2, float(a))), 2)
            self.apply_style()
            if getattr(self, 'slider', None) is not None:
                self.slider.Invalidate()

        def save_alpha(self):
            cfg['alpha'][self.key] = self.alpha   # 창마다 기억 (페이지 주소 · /map · /map:view · start …)
            save_cfg(cfg)

        def apply_style(self):
            f = self.form
            if f.IsHandleCreated and self.key == 'bar':   # 툴바: 눌러도 활성화되지 않음 → 첫 클릭이 바로 단추에 · 게임에서 포커스를 뺏지 않음
                hw = hwnd_of(f)
                user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_NOACTIVATE | WS_EX_LAYERED)
                user32.SetLayeredWindowAttributes(hw, 0, int(round(self.alpha * 255)), LWA_ALPHA)   # 툴바 아래 투명도 막대(12-13)
                return
            if f.IsHandleCreated and self.key in BAND:   # 근처 항목 창은 클릭 통과를 켜도 그대로 눌림(12-26 사용자 지시) · 방향 안내 띠: 눌러도 활성화되지 않음(게임 초점 유지) · 살짝 비침 · 클릭 통과를 켜면 같이 통과
                hw = hwnd_of(f)
                ex = user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_NOACTIVATE | WS_EX_LAYERED
                ex = (ex | WS_EX_TRANSPARENT) if st['click'] and self.key == NAV else (ex & ~WS_EX_TRANSPARENT)
                user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, ex)
                user32.SetLayeredWindowAttributes(hw, 0, int(round(self.alpha * 255)), LWA_ALPHA)   # 안내 창 아래 투명도 막대(12-20)
                return
            if self.bar is None:
                return
            self.paint_lock()
            if not f.IsHandleCreated:
                return
            hw = hwnd_of(f)
            if self.locked():
                lock_t.Start()
            ct = self.locked() and not self.over
            ex = user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_LAYERED
            ex = (ex | WS_EX_TRANSPARENT) if ct else (ex & ~WS_EX_TRANSPARENT)
            user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, ex)
            user32.SetLayeredWindowAttributes(hw, 0, int(round(self.alpha * 255)), LWA_ALPHA)

        # ── 보이기 · 숨기기 · 닫기 ──
        def show(self, activate=True):
            if self.iconized:
                self.drop_icon()
            f = self.form
            if not f.Visible:
                f.Show()
            if f.WindowState == WF.FormWindowState.Minimized:
                f.WindowState = WF.FormWindowState.Normal
            user32.SetWindowPos(hwnd_of(f), HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW | (0 if activate else SWP_NOACTIVATE))
            if activate:
                f.Activate()
            self.apply_style()
            push_state()

        def hide(self):   # _ = 숨기기(툴바에서 다시 열면 보임) · 모험맵 항목 창 · 지도 창은 따로 숨김
            self.form.Hide()
            push_state()

        def toggle_max(self):
            f = self.form
            f.WindowState = WF.FormWindowState.Normal if f.WindowState == WF.FormWindowState.Maximized else WF.FormWindowState.Maximized

        def remember(self):
            f = self.form
            if f.IsHandleCreated and f.WindowState == WF.FormWindowState.Normal and f.Width > 0:
                b = f.Bounds
                cfg['wins'][self.key] = [b.X, b.Y, b.Width, b.Height]

        # ── 모험맵 두 창을 따로 접기 (12-13 · 12-16 사용자 지시) ──
        # 항목 창(필터) · 지도 창은 한 페이지라 한쪽만 정말 닫으면 다른 쪽이 멈춤 → _ 를 누른 창은 작은 아이콘(툴바 Sparkle 같은 네모)으로 접고,
        # 아이콘을 누르면 그 창을 다시 엶 · X 는 둘 다 닫음 · 툴바의 「모험맵」을 누르면 둘 다 다시 엶
        def to_icon(self):
            if self.iconized:
                return
            self.remember()
            save_cfg(cfg)
            f = self.form
            r = f.Bounds
            self.form.Hide()
            if self.icon is None:
                m = self.icon = WF.Form()
                no_alttab(m)
                m.FormBorderStyle = getattr(WF.FormBorderStyle, 'None')
                m.ShowInTaskbar = False
                m.TopMost = True
                m.StartPosition = WF.FormStartPosition.Manual
                m.BackColor = col('bar')
                lab = WF.Label()
                lab.Dock = WF.DockStyle.Fill
                lab.Text = chr(0xE8BD) if self.key == DT else '' if not self.map_view else ''   # 댓글 · 필터 · 지도 핀
                lab.Font = Font('Segoe MDL2 Assets', 15.0)
                lab.ForeColor = col('gold')
                lab.BackColor = col('bar')
                lab.TextAlign = ContentAlignment.MiddleCenter
                lab.Cursor = WF.Cursors.Hand
                tip.SetToolTip(lab, ('댓글 · 사진 창 열기' if self.key == DT else '모험맵 필터 · 파밍 루트 창 열기' if not self.map_view else '모험맵 지도 창 열기') + ' (끌어서 옮기기)')
                m.Controls.Add(lab)
                drag0 = {'p': None, 'moved': False}

                def down(_s, e):
                    if e.Button == WF.MouseButtons.Left:
                        drag0['p'], drag0['moved'] = (e.X, e.Y), False

                def move(_s, e):
                    p = drag0['p']
                    if p and e.Button == WF.MouseButtons.Left and abs(e.X - p[0]) + abs(e.Y - p[1]) > 4:
                        drag0['p'], drag0['moved'] = None, True
                        user32.ReleaseCapture()
                        user32.SendMessageW(hwnd_of(m), WM_NCLBUTTONDOWN, HTCAPTION, 0)   # 끄는 동안 여기서 기다렸다가 놓으면 돌아옴
                        cfg.setdefault('icons', {})[self.key] = [m.Left, m.Top]   # 12-18 사용자 지시: 옮긴 자리를 창과 따로 기억 (창 자리는 그대로)
                        save_cfg(cfg)

                def up(_s, e):
                    if e.Button == WF.MouseButtons.Left and not drag0['moved']:
                        self.show(True)
                    drag0['p'] = None
                lab.MouseDown += down
                lab.MouseMove += move
                lab.MouseUp += up
                lab.MouseEnter += lambda _s, _e: setattr(lab, 'BackColor', col('hov'))
                lab.MouseLeave += lambda _s, _e: setattr(lab, 'BackColor', col('bar'))

                def shown(_s, _e):
                    dwm(m, 20, 1)
                    dwm(m, 33, 2)
                    dwm(m, 34, C['gold'][0] | (C['gold'][1] << 8) | (C['gold'][2] << 16))
                    hw = hwnd_of(m)
                    user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_NOACTIVATE)   # 눌러도 게임 포커스를 안 뺏음
                m.Shown += shown
                m.MinimumSize = Size(px(46), px(46))
                ip = (cfg.get('icons') or {}).get(self.key)   # 12-18: 전에 옮겨 둔 자리 · 없거나 화면 밖(모니터 · 해상도가 바뀜)이면 닫은 창의 왼쪽 위
                ok = isinstance(ip, list) and len(ip) == 2 and any(sc.WorkingArea.Contains(Point(int(ip[0]) + px(23), int(ip[1]) + px(23))) for sc in WF.Screen.AllScreens)
                m.Bounds = Rectangle(int(ip[0]), int(ip[1]), px(46), px(46)) if ok else Rectangle(r.X + px(6), r.Y + px(6), px(46), px(46))
            self.iconized = True
            self.icon.Show()
            b0 = self.icon.Bounds
            self.icon.SetBounds(b0.X, b0.Y, px(46), px(46))   # 창을 만든 뒤 Windows 최소 폭(약 200px)이 걸려서 다시 정사각으로
            user32.SetWindowPos(hwnd_of(self.icon), HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
            push_state()

        def drop_icon(self):
            self.iconized = False
            if self.icon is not None:
                try:
                    self.icon.Close()
                    self.icon.Dispose()
                except Exception:
                    pass
                self.icon = None

        def close(self, real=False):
            if self.closing:
                return
            if self.key == DT and not real and not st['quitting']:   # 댓글 · 사진 창: 숨기고 페이지에 알림(열어 둔 항목을 닫음)
                self.drop_icon()
                self.remember()
                save_cfg(cfg)
                self.form.Hide()
                if '/map' in W:
                    W['/map'].post({'t': 'dt', 'a': 'closed'})
                return
            self.drop_icon()
            self.closing = True
            self.remember()
            save_cfg(cfg)
            W.pop(self.key, None)
            try:
                self.form.Close()
            except Exception:
                pass
            try:
                self.wv.Dispose()
            except Exception:
                pass
            if self.pair is not None and not self.pair.closing:   # 모험맵은 항목 창 · 지도 창을 같이 닫음
                self.pair.close()
            if self.key == '/map' and DT in W:
                W[DT].close(True)
            if self.key == '/map' and NAV in W:
                W[NAV].close()
            if self.key == '/map' and NEAR in W:
                W[NEAR].close()
            if self.key == NEAR:
                st['near_want'] = st['near_on'] = False
            if self.key == 'start' and not st['started']:
                return quit_app()
            push_state()

        def _closing(self, _s, e):
            if st['quitting']:
                return
            if not self.closing:   # Alt + F4 등
                e.Cancel = True
                if self.key == 'bar':
                    return
                invoke(self.close)

        # ── 페이지 ──
        def _ready(self, s, a):
            if not a.IsSuccess:
                return runtime_missing(a.InitializationException) if not st['env_ok'] else log('창 WebView2 실패', self.key, a.InitializationException)
            st['env_ok'] = True
            core = self.wv.CoreWebView2
            s_ = core.Settings
            s_.AreDevToolsEnabled = DEBUG
            s_.IsStatusBarEnabled = False
            s_.IsZoomControlEnabled = self.page
            s_.AreBrowserAcceleratorKeysEnabled = DEBUG or self.page   # 지도 창 · 툴바를 F5 로 새로 고치면 화면이 사라짐
            s_.AreDefaultContextMenusEnabled = DEBUG or self.page
            s_.UserAgent = s_.UserAgent + f' PromiliaOverlay/{VER}'
            core.WebMessageReceived += lambda _s, m: on_msg(self, m)
            core.NewWindowRequested += lambda _s, x: on_new_window(self, x)
            core.NavigationStarting += on_nav
            core.PermissionRequested += on_perm
            if self.page and self.key != '/map':
                def title(_s, _e):   # 페이지 제목 「캐릭터 가이드 · 프로밀리아 가이드」 → 「캐릭터 가이드」 (사이트 이름뿐이면 툴바 메뉴 이름 그대로)
                    t = str(core.DocumentTitle or '')
                    for sep in (' · ', ' — ', ' | ', ' - '):
                        t = t.split(sep)[0]
                    t = t.strip()
                    if t and t != '프로밀리아 가이드' and getattr(self, 'title', None) is not None:
                        self.title.Text = t
                core.DocumentTitleChanged += title
            if self.map_view:
                def gone(_s, _e):   # 페이지가 지도 창을 닫음 → 모험맵 둘 다 닫기
                    invoke(self.close)
                core.WindowCloseRequested += gone
                if self.pending:
                    fn, self.pending = self.pending, None
                    fn()
                return
            url = self.url

            def go(t=None):
                try:
                    if t is not None and t.IsFaulted:
                        log('문서 스크립트 등록 실패', self.key, t.Exception)
                except Exception:
                    pass
                invoke(lambda: self.wv.CoreWebView2 is not None and self.wv.CoreWebView2.Navigate(url))
            core.AddScriptToExecuteOnDocumentCreatedAsync(EMBED_JS).ContinueWith(Action[Task[String]](go))   # 탑바 없이(깜빡임 없게 문서 만들 때)

        def post(self, obj):
            try:
                if self.wv.CoreWebView2 is not None and not self.closing:
                    self.wv.CoreWebView2.PostWebMessageAsJson(json.dumps(obj, ensure_ascii=False))
            except Exception:
                pass
    st['env_ok'] = False

    # ── 기본 크기 · 자리 ──
    PAGE_WH = {'/ov?v=gacha': (460, 720)}   # 사이트 페이지 창 중 기본(880×900)과 다른 것 — 관측 기록 수집은 좁은 한 줄 화면 (12-16 사용자 지시)

    def def_size(key):   # 창마다 기본 크기(실제 화소 · 화면이 작으면 화면에 맞춤) = 「처음대로」 크기
        wa = wa_()
        if key == '/map:view':
            return min(px(600), wa.Width // 2), min(px(680), wa.Height - px(120))
        if key == '/map':
            return min(px(420), wa.Width // 3), min(px(820), wa.Height - px(80))
        if key == DT:
            return min(px(420), wa.Width // 3), min(px(700), wa.Height - px(80))
        if key in ('start', 'acct', 'set'):
            return min(px(440), wa.Width - px(40)), min(px(760 if key == 'start' else 640), wa.Height - px(40))
        w, h = PAGE_WH.get(key, (880, 900))
        return min(px(w), wa.Width - px(120)), min(px(h), wa.Height - px(80))

    def min_size(key):   # 최소 크기 (12-16 사용자 지시): 모험맵 필터의 가로폭만(= 기본 폭) · 필터 세로와 나머지 창은 제한 없음 — 창을 잃어버리지 않게 위 막대의 - · X 를 누를 만큼만 남김
        return (def_size(key)[0] if key == '/map' else px(140)), px(100)

    def cascade(w, h):
        wa = wa_()
        n = st['n_pages'] % 6
        st['n_pages'] += 1
        w, h = min(px(w), wa.Width - px(120)), min(px(h), wa.Height - px(80))
        x = wa.Left + int(wa.Width * 0.3) + px(28) * n
        y = wa.Top + px(48) + px(28) * n
        return Rectangle(min(x, wa.Right - w - px(12)), min(y, wa.Bottom - h - px(12)), w, h)

    def center(w, h):
        wa = wa_()
        w, h = min(px(w), wa.Width - px(40)), min(px(h), wa.Height - px(40))
        return Rectangle(wa.Left + (wa.Width - w) // 2, wa.Top + (wa.Height - h) // 2, w, h)

    def saved(key, default):
        v = cfg['wins'].get(key)
        if isinstance(v, list) and len(v) == 4:
            r = Rectangle(*[int(x) for x in v])
            if on_screen(r):
                return r
        return default

    def map_rects():
        wa = wa_()
        vw, vh = def_size('/map:view')
        view = Rectangle(wa.Right - vw - px(24), wa.Top + px(48), vw, vh)
        pw, ph = def_size('/map')
        panel = Rectangle(view.X - pw - px(12), wa.Top + px(48), pw, ph)   # 게임 미니맵(왼쪽 위)을 가리지 않게 오른쪽에
        return saved('/map', panel), saved('/map:view', view)

    def dt_rect():   # 댓글 · 사진 창: 필터 창 왼쪽에 자리가 있으면 거기 · 없으면 화면 가운데
        wa, pr = wa_(), map_rects()[0]
        w, h = def_size(DT)
        x = pr.X - w - px(12)
        return saved(DT, Rectangle(x, pr.Y, w, h) if x >= wa.Left + px(8) else center(420, 700))

    def nav_rect():   # 방향 안내 띠: 화면 위쪽 가운데(옮긴 자리가 있으면 거기)
        wa = wa_()
        w, h = px(330), px(80)
        return saved(NAV, Rectangle(wa.Left + (wa.Width - w) // 2, wa.Top + px(64), w, h))

    def nav_size(w, h):   # 페이지가 알려 준 띠 크기(실제 화소)에 창을 맞춤 · 가운데는 그대로
        n = W.get(NAV)
        if n is None:
            return
        f, wa = n.form, wa_()
        w, h = max(px(120), min(int(w), wa.Width - px(16))), max(px(36), min(int(h), px(240)))
        if abs(w - f.Width) < 2 and abs(h - f.Height) < 2:
            return
        x = f.Left + f.Width // 2 - w // 2
        f.SetBounds(x, f.Top, w, h)

    def near_rect():   # 근처 항목 창: 게임 미니맵(왼쪽 위) 바로 아래(옮긴 자리가 있으면 거기)
        wa = wa_()
        return saved(NEAR, Rectangle(wa.Left + px(24), wa.Top + px(236), px(290), px(120)))

    def near_size(w, h):   # 왼쪽 위 모서리는 그대로 · 줄이 늘어 화면 아래로 넘칠 때만 잠깐 올림
        n = W.get(NEAR)
        if n is None:
            return
        f = n.form
        wa = WF.Screen.FromControl(f).WorkingArea
        if st['near_top'] is None:
            st['near_top'] = f.Top
        w, h = max(px(160), min(int(w), px(480))), max(px(40), min(int(h), px(480)))
        y = max(wa.Top, min(st['near_top'], wa.Bottom - h))
        if abs(w - f.Width) < 2 and abs(h - f.Height) < 2 and y == f.Top:
            return
        f.SetBounds(f.Left, y, w, h)

    def near_sync():   # 게임 초점을 뺏지 않게 Show/Hide 대신 SetWindowPos
        n = W.get(NEAR)
        on = bool(n is not None and st['near_want'] and not (st['all_hidden'] and not any(w.form.Visible for w in content_wins())))   # 모두 숨긴 뒤 다른 창을 따로 열면 같이 보임
        if n is not None and n.form.IsHandleCreated:
            if on != bool(user32.IsWindowVisible(wintypes.HWND(hwnd_of(n.form)))):
                user32.SetWindowPos(hwnd_of(n.form), HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | (SWP_SHOWWINDOW if on else SWP_HIDEWINDOW))
        st['near_on'] = on

    def bar_rect():
        wa = wa_()
        v = cfg.get('bar_pos')
        x, y = (int(v[0]), int(v[1])) if isinstance(v, list) and len(v) == 2 else (wa.Left + px(10), wa.Top + int(wa.Height * 0.42))
        r = Rectangle(x, y, px(52), px(52))
        return r if on_screen(Rectangle(x - 40, y, 140, 60)) else Rectangle(wa.Left + px(10), wa.Top + int(wa.Height * 0.42), px(52), px(52))

    # ── 창 열기 ──
    def open_page(key, href, label):
        if key in ('/map', '/map/'):
            return open_map()
        w = W.get(key)
        if w is not None:
            return w.show(True)
        if not str(href).startswith('/'):
            return
        w = OvWin(key, label or '프로밀리아 가이드', SITE + href, saved(key, cascade(*PAGE_WH.get(key, (880, 900)))), page=True)
        w.show(True)

    def open_map():
        p, v = W.get('/map'), W.get('/map:view')
        if p is not None:
            p.show(True)
            if v is not None:
                v.show(False)
            return
        pr, vr = map_rects()
        v = OvWin('/map:view', '모험맵 · 지도', None, vr, alpha=0.9, map_view=True)
        p = OvWin('/map', '모험맵', SITE + '/map?ov=1', pr, page=True)
        p.title.Text = '모험맵'
        p.pair, v.pair = v, p
        p.show(True)   # 지도 창은 페이지가 팝업을 열면 보임

    def open_single(key, title, q, w, h):
        x = W.get(key)
        if x is not None:
            return x.show(True)
        x = OvWin(key, title, SITE + '/ov?' + q, saved(key, center(w, h)), alpha=1.0)
        x.show(True)
        return x

    # ── 툴바 ──
    def make_bar():
        b = OvWin('bar', '', SITE + '/ov?v=bar', bar_rect(), bar=False)
        return b

    def bar_size(w, h):
        b = W.get('bar')
        if b is None:
            return
        f = b.form
        wa = wa_()
        w, h = max(px(40), min(int(w), wa.Width // 2)), max(px(40), min(int(h), wa.Height - px(16)))
        x, y = f.Left, f.Top
        if y + h > wa.Bottom - px(8):   # 펼쳐서 화면 아래로 넘치면 위로
            y = max(wa.Top + px(8), wa.Bottom - px(8) - h)
        f.SetBounds(x, y, w, h)

    def start_app():
        if st['started']:
            return
        st['sp_at'] = time.time() + (5 if cfg['trk_auto'] and cfg['trk_kind'] else 0)   # 트래커가 자동으로 켜질 때는 감지 프로세스가 잠깐 켜졌다 꺼지지 않게 기다림
        st['started'] = True
        if cfg.get('hk_adm') and not is_admin():   # 게임 중 단축키를 켜 둔 사용자 — 시작할 때 권한 창 한 번
            keys.start()
        s = W.get('start')
        if s is not None:
            s.close()
        b = W.get('bar')
        if b is not None:
            b.show(False)
            b.post({'t': 'expand'})
        if cfg['trk_auto'] and cfg['trk_kind'] in ('mem', 'img') and eng.kind == 'off':   # 12-31 트래커 자동 실행 (메모리는 이때 관리자 권한을 물음)
            log('트래커 자동 실행', cfg['trk_kind'])
            threading.Thread(target=eng.start, args=(cfg['trk_kind'],), daemon=True).start()
        push_state()

    # ── 모든 창 숨기기 · 보이기 · 클릭 통과 ──
    def content_wins():
        return [w for k, w in W.items() if k not in ('bar', NEAR)]

    def toggle_all():   # 모험맵 한쪽 아이콘도 같이 숨기고 · 다시 보일 때는 아이콘 그대로
        vis = [w for w in content_wins() if w.form.Visible or (w.iconized and w.icon is not None and w.icon.Visible)]
        if vis or st['near_on']:
            st['hidden_keys'] = [w.key for w in vis] + ([NEAR] if st['near_on'] else [])
            for w in vis:
                (w.icon if w.iconized else w.form).Hide()
            st['all_hidden'] = True
        else:
            for k in (st['hidden_keys'] or [w.key for w in content_wins()]):
                w = W.get(k)
                if w is None or k == NEAR:
                    continue
                if w.iconized and w.icon is not None:
                    w.icon.Show()
                    user32.SetWindowPos(hwnd_of(w.icon), HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
                elif k != DT or k in st['hidden_keys']:
                    w.show(False)
            st['all_hidden'] = False
            st['hidden_keys'] = []
        near_sync()
        push_state()

    def set_click(on):   # 모든 창 한꺼번에(메뉴 자물쇠 · 단축키 · 설정) — 창마다 고른 값은 지움
        st['click'] = cfg['click_through'] = bool(on)
        cfg['locks'] = {}
        save_cfg(cfg)
        for w in list(W.values()):
            w.apply_style()
        push_state()

    def reset_all():
        cfg['wins'], cfg['bar_pos'], cfg['icons'] = {}, None, {}   # 12-18: 접은 작은 버튼 자리도 처음대로
        save_cfg(cfg)
        st['n_pages'] = 0
        b = W.get('bar')
        if b is not None:
            r = bar_rect()
            b.form.Location = Point(r.X, r.Y)
        pr, vr = map_rects()
        for k, w in list(W.items()):
            if k == 'bar':
                continue
            if k == NEAR:
                r = near_rect()
                w.form.Location, st['near_top'] = Point(r.X, r.Y), r.Y
                continue
            w.form.WindowState = WF.FormWindowState.Normal
            w.form.Bounds = pr if k == '/map' else vr if k == '/map:view' else dt_rect() if k == DT else Rectangle(nav_rect().X, nav_rect().Y, w.form.Width, w.form.Height) if k == NAV else center(440, 760 if k == 'start' else 640) if k in ('start', 'acct', 'set') else cascade(*PAGE_WH.get(k, (880, 900)))

    # ── 상태 → 모든 창 ──
    def state():
        wins = {}
        for k, w in W.items():
            if k in ('bar', 'start', 'acct', 'set', '/map:view', DT, NAV, NEAR):
                continue
            vis = w.form.Visible or (k == '/map' and w.pair is not None and w.pair.form.Visible)   # 모험맵은 두 창 중 하나라도 보이면 '보임'
            wins[k] = 'vis' if vis else 'hid'
        return dict(t='state', ver=VER, upd=1, mem=1, rep=1, gclr=1, spf=1, rk=1, sp=bool(cfg.get('special', False)), spt=bool(cfg['sp_trk']), ta=bool(cfg['trk_auto']), navA=float(cfg['alpha'].get(NAV, 0.94)), near=2, chest=1, nearA=float(cfg['alpha'].get(NEAR, 0.94)), hka=keys.state, hkAdm=bool(cfg.get('hk_adm')), wins=wins, click=all_locked(), wl=1, gr=bool(cfg['game_run']), gq=bool(cfg['game_quit']), allHidden=st['all_hidden'],
                    hk={'toggle': cfg.get('hk_toggle') or '', 'click': cfg.get('hk_click') or '', 'near': cfg.get('hk_near') or ''}, hkOk=dict(keys.ok if keys.state == 'on' else st['hk_ok']),
                    eng=eng.state, engKind=eng.kind, admin=is_admin(), diag=diag_state(), barAlpha=(W['bar'].alpha if 'bar' in W else 1.0),
                    rm=(st['ctl'] if eng_live() and st['ctl'] else None))   # rm = 외부 기기 연결 상태(이 오버레이가 켠 엔진이 돌 때만)

    def push_state():
        if st['quitting']:
            return
        near_sync()
        s = state()
        for w in list(W.values()):
            if not w.map_view:
                w.post(s)
        refresh_menu()

    eng = Engine(lambda: invoke(push_state))

    # ── 엔진 제어(외부 기기 연결 · 로그 동의) · 로그 생성 (12-13 사용자 지시) ──
    ENG_CFG = {'mem': 'promilia-tracker.json', 'img': 'promilia-tracker2.json', 'sp': SP_CFG}   # 엔진(트래커)의 설정 파일 이름 (사용자 PC 에 이미 있는 이름이라 바꾸지 않음)
    spw = SpWatch(eng._cmd)
    st['ctl'] = {}   # 엔진이 알려 준 상태(ctl-state.json)

    def eng_dir(kind):
        return os.path.join(DATA, 'engine-' + kind)

    def eng_live():   # 이 오버레이가 켠 엔진이 돌고 있으면 그 종류
        return eng.kind if eng.kind in ('mem', 'img') and eng.state in ('starting', 'ready') else ''

    def sp_loop():   # 12-31: 알림이 켜져 있고 · 「트래커 연결 시에만」이 아니고 · 이 오버레이의 트래커가 안 돌 때만 감지 프로세스를 켬(따로 켠 옛 트래커에는 이 감지가 없어 그때도 켬)
        while not st['quitting']:
            try:
                spw.sync(bool(st['started'] and cfg.get('special') and not cfg['sp_trk'] and not eng_live() and time.time() > st.get('sp_at', 0)))
            except Exception:
                log('SPECIAL 감지 관리 오류', traceback.format_exc())
            time.sleep(0.5)

    def ctl(op, to='', **kw):
        k = to or eng_live()
        if not k:
            return None
        cid = time.time_ns()
        try:
            os.makedirs(eng_dir(k), exist_ok=True)
            p = os.path.join(eng_dir(k), 'ctl-in.json')
            with open(p + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(dict(kw, id=cid, op=op), f, ensure_ascii=False)
            os.replace(p + '.tmp', p)
        except OSError as e:
            log('엔진 제어 실패', op, e)
            return None
        return cid

    def ctl_poll():
        last = None
        while not st['quitting']:
            k, s = eng_live(), {}
            if k:
                try:
                    with open(os.path.join(eng_dir(k), 'ctl-state.json'), encoding='utf-8') as f:
                        s = json.load(f)
                except (OSError, ValueError):
                    s = {}
            if s != last:
                last = st['ctl'] = s
                invoke(push_state)
            time.sleep(0.5)

    def diag_mod():
        if not FROZEN and ENGINE_SRC not in sys.path:
            sys.path.insert(0, ENGINE_SRC)
        import diag
        return diag

    def diag_state():
        """로그 수집 동의 'yes' · 'no' · ''(아직 안 물음 · 안내가 바뀌어 다시 물어야 함 — 12-14 게임 보안 드라이버 항목 추가)"""
        try:
            cur = diag_mod().CONSENT_VER_KIND.get('mem', 1)   # 12-19 1.1.2: 메모리 로그 수집 범위 복구 — 메모리 기준 동의
        except Exception:
            cur = None
        ok = cfg.get('diag') in ('yes', 'no') and (cur is None or cfg.get('diag_ver') == cur)
        return cfg['diag'] if ok else ''

    def set_special(on):   # 12-20 SPECIAL 키보 알림(Beta · 모험맵 「내 위치」 칸의 스위치) — 도는 이미지 엔진은 제어로 · 아니면 그 설정 파일에
        cfg['special'] = bool(on)
        save_cfg(cfg)
        live = eng_live()
        if not on:   # 12-20 사용자 지시: 끄면 임시로 둔 알림 순간 화면을 지움 — 엔진 메모리의 것은 엔진이(special.set_on) · 로그 생성 때 풀어 둔 파일은 여기서
            for k in ENG_CFG:
                dd = os.path.join(eng_dir(k), 'dump')
                try:
                    for n in (os.listdir(dd) if os.path.isdir(dd) else []):
                        if n.startswith('SPECIAL알림_'):
                            os.remove(os.path.join(dd, n))
                except OSError:
                    pass
        for k, name in ENG_CFG.items():   # 도는 엔진은 제어로 · 안 도는 엔진은 그 설정 파일에(두 방식 같은 값)
            if k == live:
                ctl('special', on=bool(on))
                continue
            p = os.path.join(eng_dir(k), name)
            try:
                os.makedirs(eng_dir(k), exist_ok=True)
                c = {}
                if os.path.exists(p):
                    with open(p, encoding='utf-8') as f:
                        c = json.load(f)
                c['special'] = bool(on)
                with open(p, 'w', encoding='utf-8') as f:
                    json.dump(c, f, ensure_ascii=False, indent=1)
            except (OSError, ValueError) as e:
                log('SPECIAL 알림 설정 저장 실패', e)

    def set_consent(yes):
        """기존 트래커와 같은 로그 수집 동의 — 두 엔진 설정에 같이 적음(도는 엔진은 제어로 · 안 도는 엔진은 설정 파일에)"""
        dg = diag_mod()
        cfg['diag'] = 'yes' if yes else 'no'
        cfg['diag_ver'] = dg.CONSENT_VER_KIND.get('mem', 1)   # 12-14: 안내가 바뀌면(diag.py CONSENT_VER_KIND) 다시 물음 (diag_state) · 12-19 1.1.2: 메모리 기준 다시
        save_cfg(cfg)
        live = eng_live()
        for k, name in ENG_CFG.items():
            if k == live:
                ctl('diag', yes=bool(yes))
                continue
            if k == 'sp' and spw.live():   # 도는 감지 프로세스에도 알리고 파일에도 적음(막 켜지는 중이면 파일을 읽음)
                ctl('diag', 'sp', yes=bool(yes))
            p = os.path.join(eng_dir(k), name)
            try:
                os.makedirs(eng_dir(k), exist_ok=True)
                c = {}
                if os.path.exists(p):
                    with open(p, encoding='utf-8') as f:
                        c = json.load(f)
                c['diag'], c['diag_ver'] = cfg['diag'], dg.CONSENT_VER_KIND.get('mem' if k == 'mem' else 'ocr', 1)
                with open(p, 'w', encoding='utf-8') as f:
                    json.dump(c, f, ensure_ascii=False, indent=1)
            except (OSError, ValueError) as e:
                log('로그 동의 저장 실패', k, e)
        push_state()

    def make_diag_zip(report=False):
        """기존 「진단 파일 만들기」와 같은 방식: 동의했을 때만 · 바탕화면에 ZIP(요약 + 로그 · 사용자 이름 · PC 이름은 가림) → 탐색기에서 보여 줌
        담는 것: 요약.json(프로그램 · 엔진 상태 · Windows · 모니터) · 두 엔진의 진단 로그와 엔진 기록 · 이미지 엔진의 미니맵 조각(최근 3장) · SPECIAL 키보 알림 순간의 화면(최근 3장 · 12-20) · overlay.log"""
        if diag_state() != 'yes' and not report:   # 12-18: 오류 제보(report)는 사용자가 직접 보내는 것이라 동의 여부와 상관없이 만듦(동의 전이면 엔진 진단 로그는 비어 있음)
            return None
        dg = diag_mod()
        if eng_live():   # 도는 엔진의 지금 상태 · 미니맵 조각을 받아 둠
            cid = ctl('dump')
            for _ in range(20):
                if st['ctl'].get('done') == cid:
                    break
                time.sleep(0.15)
        if spw.live():   # 12-31 트래커 없이 도는 SPECIAL 감지의 상태 · 알림 순간 화면
            cid = ctl('dump', 'sp')
            for _ in range(20):
                try:
                    with open(os.path.join(eng_dir('sp'), 'ctl-state.json'), encoding='utf-8') as f:
                        if json.load(f).get('done') == cid:
                            break
                except (OSError, ValueError):
                    pass
                time.sleep(0.15)
        desk = os.path.join(os.path.expanduser('~'), 'Desktop')
        path = os.path.join(DATA if report else desk if os.path.isdir(desk) else DATA, time.strftime('PromiliaOverlay-진단-%y%m%d-%H%M%S.zip'))   # 오류 제보용은 바탕화면이 아니라 자료 폴더(보낸 뒤 지움)
        summary = dict(overlay=VER, made=time.strftime('%Y-%m-%d %H:%M:%S'), site=SITE, engine=eng.kind, engine_state=eng.state, admin=is_admin(),
                       remote={k: st['ctl'].get(k) for k in ('remote', 'rstate', 'viewers')},
                       game_drivers=dg.game_drivers(), **dg.env())   # 12-19 1.1.2(사용자 지시): 메모리 로그 수집 범위 복구 — 관리자 권한 · 게임 보안 드라이버(BlackCat) 로드 여부
        import zipfile
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('요약.json', dg._mask(json.dumps(summary, ensure_ascii=False, indent=1, default=str)))
            for k in ('mem', 'img', 'sp'):   # 12-19 1.1.2: 두 엔진 로그 · 12-31 SPECIAL 감지 프로세스
                d = eng_dir(k)
                name = dg.LOG_NAME['mem' if k == 'mem' else 'ocr']
                for n in (name + '.1', name, 'engine.log'):
                    p = os.path.join(d, n)
                    if os.path.exists(p):
                        with open(p, encoding='utf-8', errors='replace') as f:
                            z.writestr(f'engine-{k}/{n}', dg._mask(f.read()))
                dd = os.path.join(d, 'dump')
                if (k == eng_live() or k == 'sp' and spw.live()) and os.path.isdir(dd):
                    for n in os.listdir(dd):
                        z.write(os.path.join(dd, n), f'engine-{k}/{n}')
            for n in ('overlay.log.old', 'overlay.log'):
                p = os.path.join(DATA, n)
                if os.path.exists(p):
                    with open(p, encoding='utf-8', errors='replace') as f:
                        z.writestr(n, dg._mask(f.read()))
        log('진단 파일', os.path.basename(path))
        return path

    def diag_report_job(win):
        """12-18 사용자 지시 「오류 제보에 로그 자동 첨부」: 진단 ZIP 을 만들어 내용을 페이지에 넘김 { t:'diagdata', ok, name, data(base64), size } — 페이지가 제보와 함께 서버로 보냄 · 파일은 바로 지움
        (웹 페이지는 PC 파일을 직접 못 읽으므로 프로그램이 넘겨줌 · 사이트는 state.rep 로 이 기능이 있는지 봄)"""
        import base64
        try:
            p = make_diag_zip(report=True)
            with open(p, 'rb') as f:
                raw = f.read()
            try:
                os.remove(p)
            except OSError:
                pass
            res = {'t': 'diagdata', 'ok': len(raw) <= 9 * 1024 * 1024, 'name': os.path.basename(p), 'size': len(raw)}
            res['data'] = base64.b64encode(raw).decode('ascii') if res['ok'] else ''
            if not res['ok']:
                res['err'] = 'big'
        except Exception as e:
            log('오류 제보 로그 실패', traceback.format_exc())
            res = {'t': 'diagdata', 'ok': False, 'err': type(e).__name__}
        invoke(lambda: win.post(res))

    def diag_zip_job(win):
        try:
            p = make_diag_zip()
            res = {'t': 'diagzip', 'ok': bool(p), 'file': os.path.basename(p) if p else '', 'err': '' if p else 'consent'}
            if p:
                subprocess.Popen(['explorer', '/select,', p])
        except Exception as e:
            log('진단 파일 실패', traceback.format_exc())
            res = {'t': 'diagzip', 'ok': False, 'err': type(e).__name__}
        invoke(lambda: win.post(res))

    # ── 페이지 → 프로그램 ──
    def on_msg(win, m):
        try:
            d = json.loads(str(m.WebMessageAsJson))
        except Exception:
            return
        t = d.get('t')
        if t == 'hello':
            push_state()
        elif t == 'size' and win.key == 'bar':
            bar_size(d.get('w') or 0, d.get('h') or 0)
        elif t == 'drag':
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd_of(win.form), WM_NCLBUTTONDOWN, HTCAPTION, 0)
            if win.key == 'bar':
                cfg['bar_pos'] = [win.form.Left, win.form.Top]
                save_cfg(cfg)
            elif win.key in BAND:
                if win.key == NEAR:
                    st['near_top'] = win.form.Top
                win.remember()
                save_cfg(cfg)
        elif t == 'navsize' and win.key in (NAV, '/map'):   # 안내 창이 직접 못 보내면 필터 창을 거쳐 옴
            nav_size(d.get('w') or 0, d.get('h') or 0)
        elif t == 'navalpha' and win.key in (NAV, '/map') and NAV in W:   # 12-20 안내 창 투명도(창 아래 막대) · save = 손을 뗌
            W[NAV].set_alpha(d.get('v') or 1.0)
            if d.get('save'):
                W[NAV].save_alpha()
        elif t == 'navdrag' and win.key == '/map' and NAV in W:
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd_of(W[NAV].form), WM_NCLBUTTONDOWN, HTCAPTION, 0)
            W[NAV].remember()
            save_cfg(cfg)
        elif t == 'nearwin' and win.key in (NEAR, '/map'):   # 근처 항목이 있음 · 없음
            st['near_want'] = bool(d.get('v'))
            near_sync()
        elif t == 'nearsize' and win.key in (NEAR, '/map'):
            near_size(d.get('w') or 0, d.get('h') or 0)
        elif t == 'nearalpha' and win.key in (NEAR, '/map') and NEAR in W:
            W[NEAR].set_alpha(d.get('v') or 1.0)
            if d.get('save'):
                W[NEAR].save_alpha()
        elif t == 'neardrag' and win.key == '/map' and NEAR in W:
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd_of(W[NEAR].form), WM_NCLBUTTONDOWN, HTCAPTION, 0)
            st['near_top'] = W[NEAR].form.Top
            W[NEAR].remember()
            save_cfg(cfg)
        elif t == 'open':
            open_page(str(d.get('key') or d.get('href') or ''), str(d.get('href') or ''), str(d.get('label') or ''))
        elif t == 'ext':
            u = str(d.get('url') or '')
            if u.startswith(('http://', 'https://')):
                webbrowser.open(u)
        elif t == 'acct':
            open_single('acct', '계정', 'v=start&acct=1', 440, 640)
        elif t == 'set':
            open_single('set', '오버레이 설정', 'v=set', 460, 680)
        elif t == 'update':   # 12-18 프로그램 안에서 바로 업데이트
            upd_start(win)
        elif t == 'quit':
            quit_app()
        elif t == 'hideall':
            toggle_all()
        elif t == 'click':
            set_click(d.get('v'))
        elif t == 'start':
            start_app()
        elif t == 'close':
            win.close()
        elif t == 'remote':   # 외부 기기 연결 (트래커 화면) — 엔진에 전달
            ctl('remote_new') if d.get('new') else ctl('remote', on=bool(d.get('on')))
        elif t == 'special':   # SPECIAL 키보 알림 켜기 · 끄기 (설정 창)
            set_special(bool(d.get('v')))
            push_state()
        elif t == 'sptrk':     # 12-31 「트래커 연결 시에만 작동」
            cfg['sp_trk'] = bool(d.get('v'))
            save_cfg(cfg)
            push_state()
        elif t == 'trkauto':   # 12-31 「다음부터 트래커 자동 실행하기」 — 방식은 「트래커 시작」을 누를 때(또는 지금 도는 것) 기억
            cfg['trk_auto'] = bool(d.get('v'))
            cfg['trk_kind'] = eng.kind if cfg['trk_auto'] and eng.kind in ('mem', 'img') and eng.state in ('starting', 'ready', 'external') else ''
            save_cfg(cfg)
            push_state()
        elif t == 'diag':     # 로그 수집 동의 · 로그 생성
            if d.get('a') == 'consent':
                set_consent(bool(d.get('v')))
            elif d.get('a') == 'zip':
                threading.Thread(target=diag_zip_job, args=(win,), daemon=True).start()
            elif d.get('a') == 'report':   # 12-18 오류 제보용 로그(내용을 페이지에 넘김)
                threading.Thread(target=diag_report_job, args=(win,), daemon=True).start()
        elif t == 'alpha' and win.key == 'bar':   # 툴바 투명도
            win.set_alpha(d.get('v') or 1.0)
            cfg['alpha']['bar'] = win.alpha
            save_cfg(cfg)
        elif t == 'title' and getattr(win, 'title', None) is not None:   # 시작 창이 트래커 창이 되면 제목도 「모험맵 트래커」
            win.title.Text = str(d.get('v') or '')[:40]
        elif t == 'gclear':   # 12-20 사용자 지시 「서버 기록 삭제 = 서버 + PC 전부」: 두 엔진이 이 PC 에 모아 둔 관측 기록 파일을 지움 · 돌고 있는 엔진은 들고 있는 기록도 비움
            ctl('gacha_clear')
            for k_, n_ in (('img', 'promilia-tracker2-gacha.json'), ('mem', 'promilia-gacha-history.json')):
                for p_ in (os.path.join(eng_dir(k_), n_), os.path.join(eng_dir(k_), n_ + '.tmp')):
                    try:
                        os.remove(p_)
                    except OSError:
                        pass
            log('관측 기록 PC 파일 삭제')
        elif t == 'reset':
            reset_all()
        elif t == 'engine':
            k = d.get('kind')
            if k in ('mem', 'img') and cfg['trk_auto'] and cfg['trk_kind'] != k:   # 다음에 자동 실행할 방식
                cfg['trk_kind'] = k
                save_cfg(cfg)
            if k in ('mem', 'img') and eng.kind == k and eng.state in ('starting', 'ready', 'external'):
                return push_state()   # 이미 켜져 있음 (모험맵을 다시 열 때 등)
            threading.Thread(target=(lambda: eng.start(k)) if k in ('mem', 'img') else eng.stop, daemon=True).start()   # 12-19 1.1.2: 메모리 다시
        elif t == 'ov' and d.get('a') == 'panel':   # 항목 상세를 열면 그 항목 창을 앞으로(게임에서 포커스를 뺏지 않음)
            win.show(False)
        elif t == 'ov' and d.get('a') == 'dt':   # 댓글 · 사진 창 보이기 · 숨기기 (12-16)
            w = W.get(DT)
            if w is not None and w.pending is None:
                if d.get('v'):
                    w.show(False)
                else:
                    w.drop_icon()
                    w.form.Hide()
        elif t == 'notice':   # 화면 가운데 위 알림 (12-16 · 트래커 연결 실패)
            show_notice(str(d.get('title') or '')[:80], str(d.get('body') or '')[:400])
        elif t == 'hk' and d.get('k') in ('toggle', 'click', 'near'):
            v = str(d.get('v') or '')
            cfg['hk_' + d['k']] = v if (not v or parse_hotkey(v)) else cfg.get('hk_' + d['k'])
            save_cfg(cfg)
            rehotkey()
        elif t in ('gamerun', 'gamequit'):   # 12-29 게임 실행 시 자동 실행 · 게임 종료 시 자동 종료
            set_game('game_run' if t == 'gamerun' else 'game_quit', bool(d.get('v')))
        elif t == 'hkadm':   # 12-27 게임 중 단축키 켜기 · 끄기(켤 때 Windows 권한 창)
            keys_want(bool(d.get('v')))
        elif t == 'hkcap':
            st['hk_pause'] = bool(d.get('on'))
            rehotkey()

    def on_nav(_s, a):
        u = str(a.Uri)
        if u.startswith(('about:', 'data:')) or host_of(u) in IN_HOSTS or host_of(u) in LOGIN_HOSTS:
            return
        a.Cancel = True   # 그 밖의 주소는 평소 브라우저로
        webbrowser.open(u)

    # ── 화면 가운데 위 알림 (12-16 사용자 지시 「연결 실패되면 팝업으로 · 위치는 중앙 상단」) ──
    # 게임 포커스를 뺏지 않고(NOACTIVATE) 9초 뒤 사라짐 · 누르면 모험맵 필터 창을 앞으로
    nt = {'f': None, 't': None}

    def notice_close():
        f, t = nt['f'], nt['t']
        nt['f'] = nt['t'] = None
        if t is not None:
            t.Stop()
            t.Dispose()
        if f is not None:
            try:
                f.Close()
                f.Dispose()
            except Exception:
                pass

    def show_notice(title, body):
        if st['quitting'] or not title:
            return
        notice_close()
        try:   # 지금 쓰는 창(보통 게임)이 있는 모니터
            wa = WF.Screen.FromHandle(IntPtr(int(user32.GetForegroundWindow() or 0))).WorkingArea
        except Exception:
            wa = wa_()
        w, pad = min(px(440), wa.Width - px(40)), px(16)
        tw = w - pad * 2 - px(20)
        flags = WF.TextFormatFlags.WordBreak
        hb = WF.TextRenderer.MeasureText(body, ui_font, Size(tw, 4000), flags).Height if body else 0
        ht = WF.TextRenderer.MeasureText(title, nt_font, Size(tw, 4000), flags).Height
        h = px(13) + ht + (px(5) + hb if body else 0) + px(14)
        f = WF.Form()
        no_alttab(f)
        f.FormBorderStyle = getattr(WF.FormBorderStyle, 'None')
        f.ShowInTaskbar = False
        f.TopMost = True
        f.StartPosition = WF.FormStartPosition.Manual
        f.BackColor = col('bar')
        f.Bounds = Rectangle(wa.Left + (wa.Width - w) // 2, wa.Top + px(28), w, h)
        strip = WF.Panel()
        strip.BackColor = Color.FromArgb(229, 72, 77)
        strip.SetBounds(0, 0, px(4), h)

        def label(text, font, color, y, hh):
            lb = WF.Label()
            lb.Text, lb.Font, lb.ForeColor, lb.BackColor = text, font, color, col('bar')
            lb.UseMnemonic = False
            lb.SetBounds(pad + px(4), y, tw + px(6), hh)
            return lb
        lt = label(title, nt_font, col('tx'), px(13), ht)
        lbs = [lt] + ([label(body, ui_font, col('tx2'), px(13) + ht + px(5), hb + px(2))] if body else [])
        x = WF.Label()
        x.Text, x.Font, x.ForeColor, x.BackColor = chr(0xE8BB), ico_font, col('tx2'), col('bar')
        x.TextAlign = ContentAlignment.MiddleCenter
        x.SetBounds(w - px(34), px(6), px(28), px(26))
        x.MouseDown += lambda _s, _e: invoke(notice_close)

        def go(_s, _e):
            def act():
                notice_close()
                if '/map' in W:
                    W['/map'].show(True)
            invoke(act)
        f.Controls.Add(x)
        for c in lbs + [strip]:
            f.Controls.Add(c)
            c.MouseDown += go
            c.Cursor = WF.Cursors.Hand
        f.MouseDown += go
        hw, fg = hwnd_of(f), int(user32.GetForegroundWindow() or 0)
        dwm(f, 33, 2)
        dwm(f, 34, C['line'][0] | (C['line'][1] << 8) | (C['line'][2] << 16))
        user32.SetWindowLongPtrW(hw, GWL_EXSTYLE, user32.GetWindowLongPtrW(hw, GWL_EXSTYLE) | WS_EX_NOACTIVATE)
        user32.ShowWindow(hw, SW_SHOWNOACTIVATE)
        user32.SetWindowPos(hw, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
        t = WF.Timer()
        t.Interval = 9000
        t.Tick += lambda _s, _e: notice_close()
        t.Start()
        nt['f'], nt['t'] = f, t

        def back():   # 쓰던 창(게임)에 초점을 돌려줌 — 오버레이 창을 쓰던 중이면 NOACTIVATE 로도 알림이 활성화될 때가 있음
            if fg and fg != hw and int(user32.GetForegroundWindow() or 0) == hw:
                user32.SetForegroundWindow(wintypes.HWND(fg))
        back()
        invoke(back)

    def on_new_window(win, a):
        name = ''
        try:
            name = str(a.Name or '')
        except Exception:
            pass
        v = None
        if name == 'pgOvMap' and win.key == '/map' and win.pair is not None:   # 모험맵 지도 칸 → 지도 창
            v = win.pair
        elif name == 'pgOvDt' and win.key in ('/map', '/map:view', DT) and '/map' in W:   # 댓글 · 사진 → 별도 창 (처음 쓸 때 만듦)
            v = W.get(DT) or OvWin(DT, '모험맵 · 댓글 · 사진', None, dt_rect(), map_view=True)
        elif name == 'pgOvNav' and win.key == '/map':   # 파밍 루트 방향 안내 → 게임 화면 위 작은 띠 창
            v = W.get(NAV) or OvWin(NAV, '', None, nav_rect(), bar=False, map_view=True)
        elif name == 'pgOvNear' and win.key == '/map':   # 근처 항목 → 게임 화면 위 작은 목록 창
            v = W.get(NEAR)
            if v is None:
                r = near_rect()
                st['near_top'] = r.Y
                v = OvWin(NEAR, '', None, r, bar=False, map_view=True)
            st['near_want'] = True
        if v is not None:
            if v.wv.CoreWebView2 is not None:
                a.NewWindow = v.wv.CoreWebView2
                a.Handled = True
                near_sync() if v.key == NEAR and v.form.IsHandleCreated else v.show(False)
            else:
                dfr = a.GetDeferral()

                def attach():
                    try:
                        a.NewWindow = v.wv.CoreWebView2
                        a.Handled = True
                    finally:
                        dfr.Complete()
                    fg = int(user32.GetForegroundWindow() or 0)
                    v.show(False)
                    if v.key == NEAR:
                        near_sync()
                        if fg and int(user32.GetForegroundWindow() or 0) == hwnd_of(v.form):
                            user32.SetForegroundWindow(wintypes.HWND(fg))
                v.pending = attach
            return
        a.Handled = True   # 다른 새 창(target=_blank · 트래커 받기 등)은 평소 브라우저로
        u = str(a.Uri)
        if u.startswith(('http://', 'https://')):
            webbrowser.open(u)

    def on_perm(_s, a):
        log('권한 요청', str(a.PermissionKind), host_of(str(a.Uri)))
        if host_of(str(a.Uri)) not in IN_HOSTS:
            a.State = CoreWebView2PermissionState.Deny

    def runtime_missing(err):
        log('WebView2 시작 실패', err)
        r = WF.MessageBox.Show('이 PC에 Microsoft Edge WebView2 런타임이 없거나 시작하지 못했습니다.\n\n「확인」을 누르면 다운로드 페이지를 엽니다. 설치한 뒤 다시 실행해 주십시오.',
                               NAME, WF.MessageBoxButtons.OKCancel, WF.MessageBoxIcon.Warning)
        if r == WF.DialogResult.OK:
            webbrowser.open('https://developer.microsoft.com/microsoft-edge/webview2/')
        quit_app()

    # ── 알림 영역 아이콘 ──
    ni = WF.NotifyIcon()
    if app_icon:
        ni.Icon = app_icon
    ni.Text = NAME
    menu = WF.ContextMenuStrip()
    menu.Font = ui_font

    def mi(text, fn=None):
        it = WF.ToolStripMenuItem(text)
        if fn:
            it.Click += lambda _s, _e: fn()
        return it

    def show_bar():
        if not st['started']:
            s = W.get('start')
            return s.show(True) if s is not None else None
        b = W.get('bar')
        if b is not None:
            b.show(False)
    m_bar = mi('툴바 보기', show_bar)
    m_all = mi('', toggle_all)
    m_click = mi('', lambda: set_click(not all_locked()))
    m_reset = mi('창 위치 · 크기 처음대로', reset_all)
    m_quit = mi('끄기', lambda: quit_app())
    for it in (m_bar, m_all, m_click, m_reset, WF.ToolStripSeparator(), m_quit):
        menu.Items.Add(it)
    ni.ContextMenuStrip = menu
    ni.MouseClick += lambda _s, e: show_bar() if e.Button == WF.MouseButtons.Left else None

    def hk_txt(k):
        v = cfg.get('hk_' + k) or ''
        return f'\t{v.replace("+", " + ")}' if v and st['hk_ok'].get(k) else ''

    def refresh_menu():
        m_all.Text = ('오버레이 창 모두 보이기' if st['all_hidden'] else '오버레이 창 모두 숨기기') + hk_txt('toggle')
        m_click.Text = '모든 창 잠금 (클릭 통과)' + hk_txt('click')
        m_click.Checked = all_locked()

    # ── 단축키 (게임이 앞에 있어도 · RegisterHotKey · 바꾸면 다시 등록) ──
    HK_ACTS = [('toggle', toggle_all), ('click', lambda: set_click(not all_locked()))]
    HK_NEAR = 9   # 가장 가까운 근처 항목 발견 처리(12-26 · 기본 4 · 1.1.7 까지는 Z) — 한 글자 키라 게임이 앞에 있고 근처 항목 창이 떠 있을 때만 등록하고 아니면 바로 풂

    def near_key():
        if '/map' in W and st['near_on']:
            W['/map'].post({'t': 'near', 'key': 1})

    # 12-27 게임 중 단축키 도우미(관리자 권한 · 단축키만)
    def on_key(k):
        invoke(near_key if k == 'near' else dict(HK_ACTS)[k])

    def keys_changed():
        if st['quitting']:
            return
        if keys.state == 'denied' and cfg.get('hk_adm'):   # 권한 창에서 「아니요」 → 스위치도 꺼서 켤 때마다 다시 묻지 않게
            cfg['hk_adm'] = False
            save_cfg(cfg)
        rehotkey()   # 도우미가 켜지거나 꺼지면 이쪽 등록을 풀거나 다시 함
        invoke(push_state)

    def keys_conf():
        c = {'hk': {k: cfg.get('hk_' + k) or '' for k in KEY_NAMES}, 'near': bool(st['near_on']), 'pause': bool(st['hk_pause']), 'go': bool(st.get('hk_go'))}
        if c != keys.last:
            keys.conf(c)

    def keys_want(v):
        cfg['hk_adm'] = bool(v)
        save_cfg(cfg)
        if v and not is_admin():
            keys.start()
        elif not v:
            keys.stop()
        push_state()
    keys = Keys(eng._cmd, on_key, keys_changed)

    def hotkey_loop():
        st['hk_tid'] = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        nk = {'on': False, 'bad': False}

        def near_off():
            if nk['on']:
                user32.UnregisterHotKey(None, HK_NEAR)
                nk['on'] = False

        def near_reg():
            hk = parse_hotkey(cfg.get('hk_near'))
            want = False
            if hk and keys.state != 'on' and st['near_on'] and not st['hk_pause'] and not nk['bad']:
                g = int(user32.FindWindowW(None, 'AzurPromilia') or 0)
                want = bool(g) and g == int(user32.GetForegroundWindow() or 0)
            if not want:
                return near_off()
            if not nk['on']:
                nk['on'] = bool(user32.RegisterHotKey(None, HK_NEAR, hk[0] | MOD_NOREPEAT, hk[1]))
                if not nk['on']:
                    nk['bad'] = True
                    st['hk_ok']['near'] = False
                    log('단축키 등록 실패(다른 프로그램이 사용 중일 수 있음)', cfg.get('hk_near'))
                    invoke(push_state)

        def register():
            near_off()
            nk['bad'] = False
            for i in range(len(HK_ACTS)):
                user32.UnregisterHotKey(None, i + 1)
            st['hk_ok'] = {}
            st['hk_go'] = keys.state == 'on'
            keys_conf()
            if not st['hk_pause'] and keys.state != 'on':   # 도우미가 켜져 있으면 그쪽이 받음(같은 키를 두 곳에 등록할 수 없음)
                for i, (k, _fn) in enumerate(HK_ACTS):
                    hk = parse_hotkey(cfg.get('hk_' + k))
                    if hk:
                        ok = bool(user32.RegisterHotKey(None, i + 1, hk[0] | MOD_NOREPEAT, hk[1]))
                        st['hk_ok'][k] = ok
                        if not ok:
                            log('단축키 등록 실패(다른 프로그램이 사용 중일 수 있음)', cfg.get('hk_' + k))
            invoke(push_state)
        register()
        tm = user32.SetTimer(None, 0, 200, None)
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and 1 <= msg.wParam <= len(HK_ACTS):
                invoke(HK_ACTS[msg.wParam - 1][1])
            elif msg.message == WM_HOTKEY and msg.wParam == HK_NEAR:
                invoke(near_key)
            elif msg.message == WM_TIMER:
                near_reg()
                keys_conf()
            elif msg.message == WM_APP + 1:
                register()
        user32.KillTimer(None, tm)
        near_off()
        for i in range(len(HK_ACTS)):
            user32.UnregisterHotKey(None, i + 1)

    def rehotkey():
        if st['hk_tid']:
            user32.PostThreadMessageW(st['hk_tid'], WM_APP + 1, 0, 0)

    # ── 12-18 사용자 지시 「GitHub 에서 받지 않고 프로그램에서 바로 업데이트」 ──
    # 시작 화면의 「업데이트」 → { t: 'update' } → GitHub 최신 릴리스의 PromiliaOverlay.exe + .sha256 → 해시가 맞을 때만 바꿔 끼움(지금 exe → .old) → 새 exe 실행 → 이 오버레이 종료
    # 진행은 그 창에 { t: 'upd', st: run | ok | err, msg, pct, page } · 실패하면 화면이 다운로드 페이지 안내로 · 소스(python) 실행이면 바꿔 끼우지 않음
    UP = {'busy': False}

    def upd_start(win):
        if UP['busy']:
            return
        UP['busy'] = True
        tell = lambda **kw: invoke(lambda: win.post(dict(t='upd', **kw)))
        page = 'https://github.com/azprguide/promilia-overlay/releases/latest'

        def job():
            try:
                import types
                ns = types.SimpleNamespace(upd={}, quit=False)
                u = _updater().Updater(ns, 'azprguide/promilia-overlay', VER, 'overlay', prefix='', asset='PromiliaOverlay.exe')
                tell(st='run', msg='새 버전 확인 중…', pct=0)
                u._check(False)
                U = ns.upd; page2 = U.get('page') or page
                if U.get('state') != 'avail':
                    UP['busy'] = False
                    return tell(st='err', msg='새 버전 확인 실패' if U.get('state') == 'error' else '이미 최신 버전입니다', page=page2)
                if not u.can_install():
                    UP['busy'] = False
                    return tell(st='err', msg='이 실행 방식에서는 바로 업데이트할 수 없습니다', page=page2)
                fin = {}
                u.install(lambda ok, m: fin.update(ok=ok, m=m))
                while 'ok' not in fin:
                    mm = re.search(r'(\d+)%', U.get('msg') or '')
                    tell(st='run', msg=('다운로드 중… ' + mm.group(1) + '%') if mm else '설치 중…', pct=int(mm.group(1)) if mm else 100)
                    time.sleep(0.3)
                if fin['ok']:
                    log('업데이트', VER, '→', U.get('ver'))
                    tell(st='ok', msg=f'v{U.get("ver")} 설치 완료 · 다시 시작 중…', pct=100)
                    time.sleep(0.8)
                    invoke(quit_app)
                else:
                    UP['busy'] = False
                    m0 = fin.get('m') or ''
                    tell(st='err', msg='업데이트 실패 · ' + ('파일 확인 실패(해시 불일치)' if '해시' in m0 else '프로그램 폴더에 쓸 수 없음' if '권한' in m0 else m0 or '알 수 없는 오류'), page=page2)
            except Exception:
                UP['busy'] = False
                log('업데이트 오류', traceback.format_exc())
                tell(st='err', msg='업데이트 실패', page=page)
        threading.Thread(target=job, daemon=True).start()

    # ── 게임에 맞춰 켜기 · 끄기 ──
    def game_watch():
        seen, gone = False, None
        while not st['quitting']:
            time.sleep(3)
            on = game_on() if cfg['game_quit'] else None
            if not cfg['game_quit']:
                seen = False
            elif on:
                seen, gone = True, None
            elif on is False and seen:
                gone = gone or time.monotonic()
                if time.monotonic() - gone >= 10 and not UP['busy'] and '/ov?v=gacha' not in W:   # 업데이트 중 · 관측 기록 수집 창이 열려 있으면(저장 전일 수 있음) 기다림
                    log('게임이 꺼져 오버레이를 끔')
                    invoke(quit_app)
                    return

    def set_game(k, v):
        if k == 'game_run' and not autorun_set(v):
            v = cfg[k]
        cfg[k] = bool(v)
        save_cfg(cfg)
        push_state()

    # ── 끄기 ──
    def quit_app():
        if st['quitting']:
            return
        for w in list(W.values()):
            w.remember()
        b = W.get('bar')
        if b is not None:
            cfg['bar_pos'] = [b.form.Left, b.form.Top]
        save_cfg(cfg)
        st['quitting'] = True
        if st['hk_tid']:
            user32.PostThreadMessageW(st['hk_tid'], WM_QUIT, 0, 0)
        keys.stop()
        try:
            eng.stop()
        except Exception:
            pass
        if spw.ev:
            kernel32.SetEvent(spw.ev)   # 감지 프로세스도 끝냄(부모가 꺼져도 스스로 끝남)
        ni.Visible = False
        ni.Dispose()
        for w in list(W.values()):
            try:
                w.drop_icon()
                w.wv.Dispose()
            except Exception:
                pass
        if cfg['game_run'] and not UP['busy']:   # 다음에 게임을 켤 때를 기다림 (업데이트 중이면 새 버전이 바로 켜짐)
            spawn_self(['--wait', '--after', '--parent', str(os.getpid())])
        WF.Application.Exit()

    # ── 두 번째로 켜면 툴바(또는 시작 화면) ──
    def show_event_loop():
        ev = kernel32.CreateEventW(None, False, False, SHOW_EVENT)
        while not st['quitting']:
            if kernel32.WaitForSingleObject(ev, 500) == 0:
                invoke(show_bar)

    # 보이지 않는 주 창(메시지 처리 · BeginInvoke 용) — 화면 창은 모두 OvWin
    host_form = WF.Form()
    host_form.ShowInTaskbar = False
    host_form.FormBorderStyle = WF.FormBorderStyle.FixedToolWindow
    host_form.StartPosition = WF.FormStartPosition.Manual
    host_form.Bounds = Rectangle(-32000, -32000, 10, 10)
    host_form.Opacity = 0

    def on_env(task):
        if task.IsFaulted or task.Result is None:
            return runtime_missing(task.Exception)
        st['env'] = task.Result
        for w in list(W.values()):
            if w.wv.CoreWebView2 is None:
                w.wv.EnsureCoreWebView2Async(st['env'])

    def on_host_shown(_s, _e):
        host_form.Hide()
        threading.Thread(target=hotkey_loop, daemon=True).start()
        threading.Thread(target=show_event_loop, daemon=True).start()
        threading.Thread(target=ctl_poll, daemon=True).start()
        threading.Thread(target=sp_loop, daemon=True).start()
        threading.Thread(target=game_watch, daemon=True).start()
        if cfg['game_run']:   # exe 를 옮겼으면 등록된 자리도 새로
            autorun_set(True)
        make_bar()   # 툴바는 시작 뒤에 보임(미리 불러 둠)
        s = OvWin('start', '프로밀리아 오버레이', SITE + '/ov?v=start', saved('start', center(440, 760)), alpha=1.0)
        s.show('--auto' not in sys.argv)   # 게임이 켜져 저절로 켜진 때는 초점을 뺏지 않음
        opts = CoreWebView2EnvironmentOptions()
        # 창을 숨기거나 가려도 지도 · 위치 따라가기 · 그리기가 느려지지 않게
        opts.AdditionalBrowserArguments = '--disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows' + (f' --remote-debugging-port={int(_arg("--debug-port") or 9333)}' if DEBUG else '')
        t = CoreWebView2Environment.CreateAsync(None, os.path.join(DATA, 'WebView2'), opts)
        t.ContinueWith(Action[Task[CoreWebView2Environment]](lambda task: invoke(lambda: on_env(task))))
    host_form.Shown += on_host_shown

    ni.Visible = True
    refresh_menu()
    log(f'시작 {VER}', '· DPI', S, '· 사이트', SITE, '· 관리자' if is_admin() else '')
    WF.Application.Run(host_form)


def _updater():
    """업데이트 모듈(engine/updater.py · exe 에는 함께 들어 있음)"""
    if not FROZEN and ENGINE_SRC not in sys.path:
        sys.path.insert(0, ENGINE_SRC)
    import updater
    return updater


def clean_old_exe():
    """12-18 (사용자 지적 「업데이트 뒤 .old 가 남음」): 바로 업데이트는 실행 중인 exe 를 <이름>.old 로 바꾸고 새 exe 를 넣음(Windows 는 실행 중인 exe 를 덮어쓸 수 없음).
    after_update 는 옛 오버레이 프로세스 하나만 기다린 뒤 5초만 지워 보고 포기 → 옛 exe 의 바깥(부트로더) 프로세스 · 옛 엔진(--engine · 같은 exe)이 더 오래 남아 있으면 .old 가 그대로 남았음.
    → 실행할 때마다 뒤에서 .old · .<시각>.old · .new 를 지워 보고, 잠겨 있으면 2분 동안 2초마다 다시 시도"""
    if not FROZEN:
        return
    import glob
    exe = sys.executable
    for _ in range(60):
        left = [p for p in glob.glob(glob.escape(exe) + '.*') if p.lower().endswith(('.old', '.new')) and os.path.isfile(p)]
        for p in list(left):
            try:
                os.remove(p); left.remove(p); log('예전 파일 지움', os.path.basename(p))
            except OSError:
                pass
        if not left:
            return
        time.sleep(2)


def main():
    if '--engine' in sys.argv:
        return run_engine()
    if '--keys' in sys.argv:
        return run_keys()
    if '--wait' in sys.argv:
        return run_wait()
    if FROZEN and any(a.startswith('--updated-from=') for a in sys.argv) and not os.environ.get('PG_OV_CLEAN'):
        # 12-18 (사용자 제보 「업데이트하고 나서 오류 · 실행 안 됨」 · overlay.log: _cffi_backend 없음 → .NET(pythonnet) 시작 실패):
        #   예전 exe 가 새 exe 를 켤 때 PyInstaller 환경 변수(_PYI_* · _MEIPASS2)가 그대로 넘어와 새 exe 가 예전 exe 의 임시 폴더를 씀
        #   → 예전 exe 가 끝나며 그 폴더를 지우면 모듈이 사라짐. 넘겨받은 변수를 지우고 자기 자신을 깨끗하게 다시 켬(예전 1.0.5 · 1.1.0 에서 업데이트해도 됨)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('_PYI', '_MEIPASS', 'PYINSTALLER'))}
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'; env['PG_OV_CLEAN'] = '1'
        try:
            subprocess.Popen([sys.executable] + sys.argv[1:], env=env, close_fds=True, cwd=os.path.dirname(sys.executable))
            return
        except Exception:
            log('업데이트 뒤 다시 켜기 실패', traceback.format_exc())
    if any(a.startswith('--updated-from=') for a in sys.argv):   # 12-18: 방금 바꿔 끼운 새 버전 — 옛 오버레이가 끝나길 기다리고(최대 20초) 옛 exe(.old)를 지움 · 한 번만 실행 검사보다 먼저
        try:
            _updater().after_update()
        except Exception:
            log('업데이트 뒤 정리 실패', traceback.format_exc())
    if not single_instance():
        return
    threading.Thread(target=clean_old_exe, daemon=True).start()
    try:
        import clr  # noqa: F401  (pythonnet — .NET Framework)
        from System.Threading import Thread, ThreadStart, ApartmentState
        t = Thread(ThreadStart(_ui_guarded))   # WinForms · WebView2 는 STA 스레드에서
        t.SetApartmentState(ApartmentState.STA)
        t.Start()
        t.Join()
    except Exception:
        log('시작 실패', traceback.format_exc())
        ctypes.windll.user32.MessageBoxW(None, '오버레이를 시작하지 못했습니다.\n기록: ' + LOG_PATH, NAME, 0x10)


def _ui_guarded():
    try:
        run_ui()
    except Exception:
        log('오류', traceback.format_exc())
        ctypes.windll.user32.MessageBoxW(None, '오버레이에 오류가 발생했습니다.\n기록: ' + LOG_PATH, NAME, 0x10)


if __name__ == '__main__':
    main()
