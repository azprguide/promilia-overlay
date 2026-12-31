"""관측 기록 모으기 — 화면 글자 인식(OCR) 방식 (2026-11-26 · 트래커 2)

게임의 '관측 → 확률 설명 → 기록' 화면이 보이면 표(유형 · 이름 · 카드풀 이름 · 뽑기 시간)를 캡처해 Windows 내장 OCR(한국어)로 읽어 모은다.
게임 메모리 · 통신을 건드리지 않음. 읽은 이름은 사이트 관측 자료(gacha.json)의 이름 목록과 맞춰 번호로 바꿈.

- OCR: Windows.Media.Ocr 를 숨은 Windows PowerShell 한 개로 계속 띄워 두고 그림 파일 경로를 보내 결과(낱말 · 자리)를 받음
- 화면 찾기: 표 머리줄(어두운 회색 띠) 자리의 색으로 먼저 확인 → 맞을 때만 OCR (1초에 한 번쯤)
- 한 페이지 5줄. 쪽 번호 「7/34」 는 꾸민 글꼴이라 글자 인식으로는 안 읽힘 → 숫자 모양 견본과 대조해 읽고(pagenum.py · 12-20) 번호 자리에 그대로 놓음.
  쪽을 넘길 때마다 게임 화면 위에 「신규 +N건 · 총 N건」 안내(toast.py) · 못 읽은 쪽 · 빠진 쪽도 그 자리에서 알림.
  번호를 못 읽으면 예전 방식 — 페이지 순서를 '넘긴 순서 + 시각'으로 맞춤:
    다음 쪽으로 넘기면 시각이 같거나 더 옛날 · 이전 쪽이면 같거나 더 최근 — 같은 분끼리면 직전에 넘기던 방향을 따름
- 저장: 관측 종류마다 최근 → 옛날 순서의 목록. 다시 읽을 때는 '같은 분(시각)의 줄 수가 더 많은 쪽'을 믿고 바꿈(중복으로 늘지 않음)
- 시각은 분 단위(화면 표시) · 기록 번호가 화면에 없어 사이트로 보낼 때 r = 시각×100000 + 배너 번호, s = 그 분 안의 순번으로 만듦
- UID 는 화면 왼쪽 아래 'UID:…' 글자를 읽음
"""
import difflib, json, os, re, subprocess, tempfile, threading, time, urllib.request, calendar
import tls   # 12-02: 인증서 목록(Windows + certifi) — 공용 tls.py

SITE = 'https://azprguide.xyz'   # 12-18: 옛 주소(azur-promilia.pages.dev · 주소 변경 안내만) → 새 주소
ROWS = 5
# 화면 자리 (1280×720 기준 · 화면 가운데에서의 거리로 계산 — 창은 화면 가운데에 뜸): 표 = x 327~1075 · y 277~476 (머리줄 22 + 줄 35.4×5)
TBL = (327, 277, 1075, 476)
HEAD_H = 22.0
COLS = (93, 358, 546)            # 표 안에서 칸이 나뉘는 x (유형 | 이름 | 카드풀 이름 | 뽑기 시간)
UID_BOX = (80, 698, 270, 720)    # 왼쪽 아래 (왼쪽 · 아래 기준)
PAGE_BOXES = ((610, 486, 800, 558),)   # 쪽 번호 「7/34」 자리: 표 바로 아래 가운데(12-20 사용자 캡처 2000x1125 에서 x 1063~1137 · y 788~832 = 1280 기준 680~728 · 504~532) — 자릿수가 늘어도 들어가게 넉넉히 · 창 아래(584)의 어두운 게임 화면은 안 들어가게

PS_SERVER = r'''
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[Console]::OutputEncoding = [Text.Encoding]::UTF8; [Console]::InputEncoding = [Text.Encoding]::UTF8
$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('ko'))
if (-not $eng) { 'NOENGINE'; exit 1 }
'READY'
while (($path = [Console]::In.ReadLine()) -ne $null) {
  if ($path -eq 'q') { break }
  try {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $ws = @(); foreach ($l in $res.Lines) { foreach ($w in $l.Words) { $ws += ,@($w.Text, [int]$w.BoundingRect.X, [int]$w.BoundingRect.Y, [int]$w.BoundingRect.Width, [int]$w.BoundingRect.Height) } }
    $bmp.Dispose(); $stream.Dispose(); $file = $null; $dec = $null; [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($ws.Count) { ConvertTo-Json -InputObject $ws -Compress } else { '[]' }
  } catch { '[]' }
  [Console]::Out.Flush()
}
'''


class Ocr:
    """숨은 PowerShell 로 Windows OCR 을 부름 (한 번 띄워 계속 씀)"""
    def __init__(self):
        self.p = None; self.dir = tempfile.mkdtemp(prefix='pgtrk2_'); self.lock = threading.Lock(); self.err = ''

    def start(self):
        if self.p and self.p.poll() is None:
            return True
        script = os.path.join(self.dir, 'ocr.ps1'); open(script, 'w', encoding='utf-8-sig').write(PS_SERVER)
        try:
            self.p = subprocess.Popen(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding='utf-8', errors='replace',
                                      creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            first = self.p.stdout.readline().strip()
            if first != 'READY':
                self.err = 'Windows 한국어 글자 인식(OCR)을 쓸 수 없어요 — 설정 → 시간 및 언어 → 언어에서 한국어 언어 팩을 확인해 주세요'; self.stop(); return False
            return True
        except Exception as e:
            self.err = f'글자 인식을 시작하지 못했어요: {type(e).__name__}'; self.p = None; return False

    def read(self, img):
        """PIL 그림 → [(글자, x, y, w, h)]"""
        with self.lock:
            if not self.start():
                return None
            self.n = getattr(self, 'n', 0) + 1
            path = os.path.join(self.dir, f'cap{self.n}.png')                      # 방금 읽은 파일은 잠시 잠겨 있을 수 있어 매번 새 이름 · 예전 것은 지움
            try:
                os.remove(os.path.join(self.dir, f'cap{self.n - 3}.png'))
            except OSError:
                pass
            try:
                img.save(path)
                self.p.stdin.write(path + '\n'); self.p.stdin.flush(); out = self.p.stdout.readline()
                d = json.loads(out) if out.strip() else []
                return [tuple(w) for w in (d if d and isinstance(d[0], list) else ([d] if d else []))]
            except Exception:
                self.stop(); return None

    def stop(self):
        try:
            if self.p:
                self.p.stdin.write('q\n'); self.p.stdin.flush(); self.p.kill()
        except Exception:
            pass
        self.p = None


class Names:
    """사이트 관측 자료: 이름 → 아이템 키(h101010 · s…) · 배너 이름 → (번호, 종류)"""
    def __init__(self, cache):
        p = os.path.join(cache, 'gacha.json'); os.makedirs(cache, exist_ok=True)
        try:
            raw = tls.get(SITE + '/img/g/codex/gacha.json', 30, 'PromiliaTracker2'); open(p, 'wb').write(raw)
        except Exception:
            if not os.path.exists(p):
                raise
        G = json.load(open(p, encoding='utf-8'))
        self.items = {}
        for k, it in G['items'].items():
            if k[:1] in ('h', 's') and k[1:].isdigit() and it.get('name'):
                self.items.setdefault(it['name'], (k, it.get('star') or 0))
        self.pools = {b['name']: (b['id'], b['type']) for b in G['banners']}
        self.pool_name = {b['id']: b['name'] for b in G['banners']}; self.type_name = {b['type']: b['typeName'] for b in G['banners']}

    @staticmethod
    def near(s, keys, cut=0.6):
        s = re.sub(r'\s+', '', s)
        table = {re.sub(r'\s+', '', k): k for k in keys}
        if s in table:
            return table[s]
        m = difflib.get_close_matches(s, list(table), n=1, cutoff=cut)
        return table[m[0]] if m else None


class GH:
    St = None; path = ''; data = {'v': 1, 'app': 'promilia-tracker2', 'uid': '', 'types': {}}   # types: {'<종류>': [줄(최근 → 옛날)…]} · 줄 = {i, t, p, at}
    names = None; ocr = Ocr(); lock = threading.Lock()
    chain = None      # 지금 넘기고 있는 묶음: {'type', 'pages': [[줄…]…], 'ptr', 'dir'}
    bad = 0


def load():
    try:
        d = json.load(open(GH.path, encoding='utf-8'))
        if d.get('app') == 'promilia-tracker2' and isinstance(d.get('types'), dict):
            GH.data = d
    except Exception:
        pass


def save():
    try:
        tmp = GH.path + '.tmp'; json.dump(GH.data, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); os.replace(tmp, GH.path)
    except Exception:
        pass


def count():
    return sum(len(v) for v in GH.data['types'].values())


def groups(rows):
    """최근 → 옛날 순서의 줄들을 같은 분끼리 묶음 → [(at, [줄…])…]"""
    out = []
    for r in rows:
        if out and out[-1][0] == r['at']:
            out[-1][1].append(r)
        else:
            out.append((r['at'], [r]))
    return out


def chrono(grp):
    """같은 분의 줄들(화면 순서 = 위에서 아래)을 관측한 순서(옛날 → 최근)로 — 화면 순서를 그대로 뒤집음.
    12-04 (사용자 제보): 게임 기록은 10회 관측 한 번 안에서도 최근에 뽑힌 것이 위 — 예) 10연 1쪽 4번째 한요요(4성) · 2쪽 3번째 모르윈(5성)이면
    모르윈 뒤로 7회(게임의 5성 카운트와 같음). 예전엔 「10연 안에서는 첫 번째가 위」로 보고 10줄 묶음 순서만 뒤집어 (2쪽, 1쪽) · (4쪽, 3쪽) … 처럼 쌓였음
    (11-26 의 확인은 트래커 1 의 순번과 대조한 것인데, 그 순번도 같은 게임 목록 순서라 근거가 되지 못했음)"""
    return list(reversed(grp))


def merge(ty, segs):
    """방금 읽은 줄들을 저장된 목록에 합침 → 새로 늘어난 줄 수
    segs = [(줄들(최근 → 옛날), 앞이 확실, 뒤가 확실)…] — 쪽 번호가 이어진 한 덩어리씩.
    · 같은 분의 줄이 그 덩어리 안에서 온전히 읽혔으면(앞뒤에 다른 분의 줄이 있거나 · 1쪽의 첫 줄 · 마지막 쪽의 끝 줄) 줄 수와 상관없이 그것으로 바꿈
      → 예전에 순서가 틀리게 저장된 것도 다시 읽으면 고쳐짐 (12-20 · 예전엔 줄 수가 더 많을 때만 바꿔서 그대로 남았음)
    · 온전한지 모르면 예전처럼 줄 수가 더 많은 쪽을 씀"""
    old = GH.data['types'].get(str(ty), []); before = len(old)
    g = {at: rows for at, rows in groups(old)}
    for rows, head, tail in segs:
        gs = groups(rows)
        for i, (at, rs) in enumerate(gs):
            whole = (i > 0 or head) and (i < len(gs) - 1 or tail)
            if whole or len(rs) > len(g.get(at, [])):
                g[at] = rs
    new = [r for at in sorted(g, reverse=True) for r in g[at]]
    GH.data['types'][str(ty)] = new
    return len(new) - before


def parse(words, scale):
    """OCR 낱말 → 표의 줄들 [(유형, 이름, 등급, 카드풀, 'YYYY-MM-DD HH:MM')] (빈 줄은 뺌) · 표가 아니면 None"""
    cells = {}
    for t, x, y, w, h in words:
        cy = (y + h / 2) / scale - HEAD_H; cx = (x + w / 2) / scale
        row = -1 if cy < 0 else int(cy // ((TBL[3] - TBL[1] - HEAD_H) / ROWS))
        col = 0 if cx < COLS[0] else 1 if cx < COLS[1] else 2 if cx < COLS[2] else 3
        cells.setdefault((row, col), []).append((x, t))
    txt = lambda r, c: ' '.join(t for _, t in sorted(cells.get((r, c), [])))
    head = txt(-1, 1) + txt(-1, 2) + txt(-1, 3)
    if '이름' not in head or '시간' not in head:
        return None
    rows = []
    for r in range(ROWS):
        kind, name, pool, tm = (txt(r, c).strip() for c in range(4))
        if not (kind or name or pool or tm):
            continue
        m = re.match(r'^(.*?)\s*[\(（]\s*(\d)\s*성\s*[\)）]?$', name); star = int(m.group(2)) if m else 0; nm = m.group(1).strip() if m else name
        t = re.sub(r'[^\d]', '', tm)
        rows.append((kind, nm, star, pool, f'{t[:4]}-{t[4:6]}-{t[6:8]} {t[8:10]}:{t[10:12]}' if len(t) == 12 else ''))
    return rows


def to_records(rows):
    """읽은 줄 → 저장 형식. 이름 · 배너를 자료와 맞추지 못한 줄이 있으면 None (그 화면은 다시 읽음)"""
    N = GH.names; out = []
    for kind, nm, star, pool, tm in rows:
        if not tm:
            return None
        name = N.near(nm, N.items); pn = N.near(pool, N.pools, 0.5)
        if not name or not pn:
            return None
        key, st = N.items[name]; pid, ty = N.pools[pn]
        try:
            at = calendar.timegm(time.strptime(tm, '%Y-%m-%d %H:%M')) - 9 * 3600      # 화면 시각 = 한국 시간
        except ValueError:
            return None
        out.append({'i': int(key[1:]), 't': 1 if key[0] == 'h' else 2, 'p': pid, 'at': at, 'g': ty})
    return out


RETRY = (0.5, 1.25, 0.67)   # 다시 읽을 크기(표 너비 2244 기준) — 12-20 사용자 제보: 「붉은 실루엣」 은 2244 · 1.25배에서 「- 0 에」 로 읽히고 절반 크기에서는 맞게 읽힘(글자가 크면 Windows OCR 이 못 읽는 낱말이 있음)


def patch_rows(rows, alt):
    """안 맞는 칸(이름 · 배너 · 시각)만 다른 크기로 읽은 같은 줄의 값으로 바꿈 — 줄 수가 같을 때만"""
    if not alt or len(alt) != len(rows):
        return rows
    N = GH.names; out = []
    for (kind, nm, star, pool, tm), (k2, n2, s2, p2, t2) in zip(rows, alt):
        if not N.near(nm, N.items) and N.near(n2, N.items):
            nm, star = n2, s2
        if not N.near(pool, N.pools, 0.5) and N.near(p2, N.pools, 0.5):
            pool = p2
        out.append((kind or k2, nm, star, pool, tm or t2))
    return out


def reread(img, rows):
    """→ (줄들, 저장 형식 | None)"""
    from PIL import Image
    for sc in RETRY:
        w2 = GH.ocr.read(img.resize((int(img.width * sc), int(img.height * sc)), Image.LANCZOS)); r2 = parse(w2, 3.0 * sc) if w2 else None
        if not r2:
            continue
        if to_records(r2) is not None and len(r2) >= len(rows):
            return r2, to_records(r2)
        rows = patch_rows(rows, r2); recs = to_records(rows)
        if recs is not None:
            return rows, recs
    # 그래도 안 맞는 칸(이름 · 배너)은 그 칸만 잘라 읽음 — 한 줄만 따로 주면 읽히는 경우가 있음 (줄이 위에서부터 빠짐없이 있을 때만: 줄 번호 = 표의 줄)
    N = GH.names; k = img.width / (TBL[2] - TBL[0]); rh = (TBL[3] - TBL[1] - HEAD_H) / ROWS; xs = (0,) + tuple(COLS)
    out = []
    for i, (kind, nm, star, pool, tm) in enumerate(rows):
        for col, bad in ((1, not N.near(nm, N.items)), (2, not N.near(pool, N.pools, 0.5))):
            if not bad:
                continue
            cell = img.crop((int(xs[col] * k), int((HEAD_H + i * rh) * k), int(xs[col + 1] * k), int((HEAD_H + (i + 1) * rh) * k)))
            for sc in (0.5, 0.67, 1.0):
                ws = GH.ocr.read(cell.resize((max(60, int(cell.width * sc)), max(40, int(cell.height * sc))), Image.LANCZOS)) or []
                t = ' '.join(w[0] for w in sorted(ws, key=lambda w: w[1]))
                if col == 2 and N.near(t, N.pools, 0.5):
                    pool = t; break
                m = re.match(r'^(.*?)\s*[\(（]\s*(\d)\s*성\s*[\)）]?$', t)
                if col == 1 and m and N.near(m.group(1), N.items):
                    nm, star = m.group(1).strip(), int(m.group(2)); break
        out.append((kind, nm, star, pool, tm))
    recs = to_records(out)
    return (out, recs) if recs is not None else (rows, None)


def feed(page, pn=None):
    """안정적으로 읽힌 한 쪽(줄 목록 · 최근 → 옛날)을 묶음에 넣고 저장 목록에 합침 → 안내에 쓸 정보(dict) · 같은 쪽을 또 읽었으면 None
    pn = (쪽 번호, 전체 쪽수) — 읽혔으면 번호 자리에 그대로 놓음(넘긴 방향과 상관없음 · 12-20) · 못 읽었으면(None) 예전처럼 넘긴 순서 + 시각으로"""
    if not page:
        return None
    ty = page[0]['g']; sig = lambda p: [(r['i'], r['t'], r['p'], r['at']) for r in p]
    c = GH.chain
    if c and c.get('stale'):                               # 기록 화면이 잠깐 안 보였다가 다시 보임 — 읽어 둔 쪽과 같으면 이어 붙이고, 아니면 새 묶음
        c['stale'] = False
        if 'num' in c:
            same = bool(pn) and pn[1] == c['total'] and pn[0] in c['num'] and sig(c['num'][pn[0]]) == sig(page)
        else:
            same = not pn and any(sig(p) == sig(page) for p in c['pages'])
        if not same:
            c = None
    if c and c['type'] != ty:
        c = None
    if pn and c and 'num' in c and pn[1] != c['total']:
        if c.get('alt') == pn[1]:
            c = None
        else:
            c['alt'] = pn[1]; pn = None
    elif c:
        c.pop('alt', None)
    if pn:                                                 # ── 쪽 번호를 읽음
        n, total = pn
        if not c or 'num' not in c or c['total'] != total:
            c = {'type': ty, 'num': {}, 'cur': n, 'dir': 1, 'total': total}
        elif c['cur'] == n and n in c['num'] and sig(c['num'][n]) == sig(page):
            GH.chain = c; return None
        c['dir'] = 1 if n >= c['cur'] else -1; c['num'][n] = page; c['cur'] = n
    elif c and 'num' in c:                                 # ── 번호를 읽던 묶음인데 이번 쪽만 번호를 못 읽음 → 앞 쪽 기준으로 짐작(시각 · 넘기던 방향)
        cur = c['num'].get(c['cur'])
        if cur is not None and sig(cur) == sig(page):
            GH.chain = c; return None
        known = next((k for k, pg in c['num'].items() if sig(pg) == sig(page)), None)
        if known is not None:
            c['dir'] = 1 if known > c['cur'] else -1; c['cur'] = known
        else:
            older = cur is not None and max(r['at'] for r in page) <= min(r['at'] for r in cur); newer = cur is not None and min(r['at'] for r in page) >= max(r['at'] for r in cur)
            d = c['dir'] if older == newer else 1 if older else -1
            n = c['cur'] + d
            if n < 1 or n > c['total'] or n in c['num']:   # 짐작한 자리가 말이 안 됨 → 넣지 않음(틀린 자리에 넣느니 다시 읽게 함)
                GH.chain = c; return {'bad': 'num'}
            c['num'][n] = page; c['cur'] = n; c['dir'] = d
    elif not c:                                            # ── 쪽 번호 없이(예전 방식)
        c = {'type': ty, 'pages': [page], 'ptr': 0, 'dir': 1}
    else:
        cur = c['pages'][c['ptr']]
        if sig(cur) == sig(page):
            GH.chain = c; return None
        nxt = c['pages'][c['ptr'] + 1] if c['ptr'] + 1 < len(c['pages']) else None; prv = c['pages'][c['ptr'] - 1] if c['ptr'] > 0 else None
        known = next((k for k, pg in enumerate(c['pages']) if sig(pg) == sig(page)), -1)
        if nxt is not None and sig(nxt) == sig(page):
            c['ptr'] += 1; c['dir'] = 1
        elif prv is not None and sig(prv) == sig(page):
            c['ptr'] -= 1; c['dir'] = -1
        elif known >= 0:                                   # 이미 읽은 쪽으로 건너옴(예: 종류를 다시 눌러 1쪽으로) — 새로 끼워 넣지 않고 그 자리로
            c['dir'] = 1 if known > c['ptr'] else -1; c['ptr'] = known
        else:
            older = max(r['at'] for r in page) <= min(r['at'] for r in cur); newer = min(r['at'] for r in page) >= max(r['at'] for r in cur)
            d = c['dir'] if older and newer else 1 if older else -1 if newer else c['dir']
            if d > 0:
                c['pages'].insert(c['ptr'] + 1, page); c['ptr'] += 1
            else:
                c['pages'].insert(c['ptr'], page)
            c['dir'] = d
    GH.chain = c
    info = {'type': ty, 'page': 0, 'total': 0, 'missing': [], 'done': False}
    if 'num' in c:                                         # 번호가 이어진 덩어리마다 따로 합침 — 빠진 쪽을 사이에 두고 이어 붙이지 않음
        ks = sorted(c['num']); segs = []; run = [ks[0]]
        for k in ks[1:] + [None]:
            if k is not None and k == run[-1] + 1:
                run.append(k); continue
            segs.append(([dict(r) for q in run for r in c['num'][q]], run[0] == 1, run[-1] == c['total']))
            run = [k]
        info.update(page=c['cur'], total=c['total'], read=len(ks), missing=[k for k in range(ks[0], ks[-1] + 1) if k not in c['num']], done=len(ks) == c['total'])
    else:
        segs = [([dict(r) for p in c['pages'] for r in p], False, False)]; info['read'] = len(c['pages'])
    with GH.lock:
        new = merge(ty, segs); save()
        info.update(new=max(0, new), count=len(GH.data['types'].get(str(ty), [])))
    GH.St.gacha_count = count()
    tn = info['name'] = GH.names.type_name.get(ty, '관측')
    if info['done']:
        GH.St.gacha_status = f'{tn} 기록 {info["total"]}페이지를 모두 읽었습니다 — 총 {info["count"]:,}건'
    else:
        GH.St.gacha_status = (f'{tn} 기록을 읽는 중 — {info["page"]} / {info["total"]}페이지 · {info["read"]}페이지 읽음' if info['total'] else f'{tn} 기록을 읽는 중 — {info["read"]}페이지 읽음') \
            + (f' · 새 기록 {new}건' if new > 0 else '') + (f' · 빠진 페이지 {_nums(info["missing"])}' if info['missing'] else '') + ' · 다음 페이지(→)로 넘겨 주십시오'
    return info


def _nums(a):
    return ', '.join(str(v) for v in a[:6]) + (f' 외 {len(a) - 6}페이지' if len(a) > 6 else '')


def notify(info, rect):
    """게임 화면 위 안내 띠 (toast.py) — 쪽을 넘길 때마다 「신규 +N건 · 총 N건」 · 다 읽으면 「N쪽 모두 읽었습니다」 · 못 읽으면 빨간 안내"""
    try:
        import toast
        if info.get('bad'):
            toast.show(['이 페이지를 읽지 못했습니다', '이전 페이지로 갔다가 다시 넘겨 주십시오'], 'err', rect, 7.0); return
        tn = info['name']
        if info['done']:
            toast.show([f'{info["total"]}페이지 모두 읽었습니다 · 총 {info["count"]:,}건', f'{tn} · 신규 +{info["new"]}건'], 'done', rect, 7.0); return
        if info['total']:
            sub = f'{tn} · {info["page"]} / {info["total"]}페이지 · {info["read"]}페이지 읽음' + (f' · 빠진 페이지 {_nums(info["missing"])}' if info['missing'] else '')
        else:
            sub = f'{tn} · {info["read"]}페이지 읽음 · 페이지 번호 미인식(넘긴 순서 기준)'
        toast.show([f'신규 +{info["new"]}건 · 총 {info["count"]:,}건', sub], 'ok', rect, 5.0)
    except Exception:
        pass


def dbg(kind, rows=None, img=None, extra=''):
    """읽기 일지 (exe 옆 ocr-debug/log.txt · 실패한 쪽은 그림도 같이, 최근 60장까지) — 인식이 안 될 때 원인을 보려고 남김. 이 PC 안에만 있음"""
    try:
        d = os.path.join(os.path.dirname(GH.path), 'ocr-debug'); os.makedirs(d, exist_ok=True)
        GH.dn = getattr(GH, 'dn', 0) + 1
        with open(os.path.join(d, 'log.txt'), 'a', encoding='utf-8') as f:
            f.write(f"{time.strftime('%H:%M:%S')} #{GH.dn} {kind} {extra} {json.dumps(rows, ensure_ascii=False) if rows is not None else ''}\n")
        if img is not None:
            img.save(os.path.join(d, f'p{GH.dn % 60:02d}.png'))
    except Exception:
        pass


def user_box(w, h):
    """사용자가 「인식 범위 맞추기」로 잡아 둔 표 자리 (그 창 크기에서만) · 없으면 None"""
    try:
        v = ((GH.St.cfg or {}).get('gacha_box_user') or {}).get(f'{w}x{h}')
        if v and len(v) == 4 and 0 <= v[0] < v[2] <= w and 0 <= v[1] < v[3] <= h:
            return tuple(int(n) for n in v)
    except Exception:
        pass
    return None


def boxes(w, h):
    """게임 화면(w×h) 안의 표 · UID 자리 (화면 가운데 기준 · 세로에 비례) — 사용자가 맞춰 둔 자리가 있으면 표는 그 자리"""
    k = h / 720; cx, cy = w / 2, h / 2
    tb = user_box(w, h) or tuple(int(round(v)) for v in (cx + (TBL[0] - 640) * k, cy + (TBL[1] - 360) * k, cx + (TBL[2] - 640) * k, cy + (TBL[3] - 360) * k))
    ub = tuple(int(round(v)) for v in (UID_BOX[0] * k, h - (720 - UID_BOX[1]) * k, UID_BOX[2] * k, h))
    return tb, ub, k


def page_boxes(w, h):
    """쪽 번호 띠 — 표 자리를 기준으로(표를 사용자가 맞췄으면 같이 따라감)"""
    tb = boxes(w, h)[0]; k = (tb[2] - tb[0]) / (TBL[2] - TBL[0]); out = []
    for b in PAGE_BOXES:
        x0, y0, x1, y1 = (int(round(v)) for v in (tb[0] + (b[0] - TBL[0]) * k, tb[1] + (b[1] - TBL[1]) * k, tb[0] + (b[2] - TBL[0]) * k, tb[1] + (b[3] - TBL[1]) * k))
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 - x0 > 40 and y1 - y0 > 20:
            out.append((x0, y0, x1, y1))
    return out


def read_page(bands):
    """쪽 번호 띠 그림들 → (쪽, 전체) · 못 읽으면 None"""
    try:
        import pagenum
        for im in bands:
            r = pagenum.read(im)
            if r:
                return r
    except Exception:
        pass
    return None


def snap_table(img, box):
    """사용자가 대충 잡은 네모(box · 그림 안 좌표)를 실제 표에 붙임 — 표 머리줄(어두운 회색 띠)의 위 · 왼쪽 · 오른쪽 끝을 찾고, 높이는 표 비율(가로 748 : 세로 199)로 → 네모 · 못 찾으면 None"""
    import numpy as np
    W_, H_ = img.size; bw, bh = box[2] - box[0], box[3] - box[1]; mx, my = int(bw * 0.08) + 4, int(bh * 0.25) + 4
    X0, Y0, X1, Y1 = max(0, box[0] - mx), max(0, box[1] - my), min(W_, box[2] + mx), min(H_, box[1] + int(bh * 0.4) + 4)
    a = np.asarray(img.crop((X0, Y0, X1, Y1)).convert('RGB')).astype(np.int16)
    dark = (a.max(2) < 130) & (a.max(2) - a.min(2) < 30)
    ix0, ix1 = box[0] - X0 + int(bw * 0.1), box[2] - X0 - int(bw * 0.1)                # 네모 안쪽 80% 폭에서 줄마다 어두운 비율
    rows = dark[:, ix0:ix1].mean(1) > 0.7
    best = None; y = 0
    while y < len(rows):
        if rows[y]:
            e = y
            while e < len(rows) and rows[e]:
                e += 1
            if e - y >= max(4, bh * 0.05) and (best is None or e - y > best[1] - best[0]):
                best = (y, e)
            y = e
        else:
            y += 1
    if not best:
        return None
    cols = dark[best[0] + 1:best[0] + max(3, (best[1] - best[0]) // 6), :].mean(0) > 0.9   # 머리줄 맨 위 몇 줄(글자가 없는 곳)에서 좌우 끝
    xs = np.nonzero(cols)[0]
    if not len(xs):
        return None
    mid = (ix0 + ix1) // 2; l = r = mid
    if not cols[mid]:
        return None
    while l > 0 and cols[l - 1]:
        l -= 1
    while r < len(cols) - 1 and cols[r + 1]:
        r += 1
    if r - l < bw * 0.6:
        return None
    x0, x1, y0 = X0 + l, X0 + r + 1, Y0 + best[0]
    return x0, y0, x1, min(H_, y0 + int(round((x1 - x0) * (TBL[3] - TBL[1]) / (TBL[2] - TBL[0]))))


def calib_msg(d, game_rect, save_cfg):
    """12-20 사용자 지시 「미니맵 위치 맞추기처럼 관측 기록도 인식할 범위를 잡는 기능」 — 이 PC 의 웹소켓(허용된 사이트)에서만 받음
    받음 { t:'gcalib', a:'shot' } → 게임 화면을 줄인 그림 + 지금 표 자리   · 그림은 이 PC 의 수집 창에만 가고 저장 · 전송하지 않음
    받음 { a:'set', w, h, box:[x0, y0, x1, y1] } → 실제 표 머리줄에 붙여(snap_table) 설정 gacha_box_user['가로x세로'] 에 저장 — 그 창 크기에서는 이 자리를 읽음
    받음 { a:'clear' } → 지금 창 크기의 맞춘 자리를 지우고 자동 자리로"""
    import io, base64, capture
    a = str(d.get('a') or ''); r = game_rect(); cfg = GH.St.cfg
    if not r:
        return {'t': 'gcalib', 'a': a, 'ok': False, 'err': '게임 창을 찾지 못했습니다. 게임 화면이 보이게 한 뒤 다시 시도하십시오.'}
    x, y, w, h = r; key = f'{w}x{h}'
    if a == 'shot':
        img = capture.grab((x, y, x + w, y + h)).convert('RGB'); sc = min(1.0, 1600 / w)
        tb = boxes(w, h)[0]
        try:
            found = looks_like_table(img.crop(tb))
        except Exception:
            found = False
        if sc < 1:
            img = img.resize((max(1, round(w * sc)), max(1, round(h * sc))))
        buf = io.BytesIO(); img.save(buf, 'JPEG', quality=80)
        return {'t': 'gcalib', 'a': 'shot', 'ok': True, 'img': 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode(), 'scale': sc, 'w': w, 'h': h,
                'box': list(tb), 'found': bool(found), 'user': bool(user_box(w, h))}
    if a == 'set':
        try:
            box = [int(round(float(v))) for v in d.get('box')]
            ok = (int(d.get('w')), int(d.get('h'))) == (w, h) and len(box) == 4
        except Exception:
            return {'t': 'gcalib', 'a': a, 'ok': False, 'err': '값이 올바르지 않습니다.'}
        if not ok:
            return {'t': 'gcalib', 'a': a, 'ok': False, 'err': '게임 창 크기가 바뀌었습니다. 창을 닫고 다시 맞춰 주십시오.'}
        if not (0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h and box[2] - box[0] >= 200 and box[3] - box[1] >= 50):
            return {'t': 'gcalib', 'a': a, 'ok': False, 'err': '네모가 게임 화면을 벗어났거나 너무 작습니다.'}
        snap = False; found = False
        try:
            img = capture.grab((x, y, x + w, y + h)).convert('RGB'); s2 = snap_table(img, box)
            if s2:
                box = list(s2); snap = True
            found = looks_like_table(img.crop(tuple(box)))
        except Exception:
            pass
        cfg.setdefault('gacha_box_user', {})[key] = box; save_cfg()
        dbg('CALIB', box, extra=f'{key} snap={snap} found={found}')
        return {'t': 'gcalib', 'a': 'done', 'ok': True, 'box': box, 'snap': snap, 'found': bool(found), 'user': True}
    if a == 'clear':
        (cfg.get('gacha_box_user') or {}).pop(key, None); save_cfg()
        return {'t': 'gcalib', 'a': 'done', 'ok': True, 'box': list(boxes(w, h)[0]), 'user': False, 'found': False}
    return {'t': 'gcalib', 'a': a, 'ok': False, 'err': '알 수 없는 요청입니다.'}


def looks_like_table(img):
    """표 머리줄(어두운 회색 띠) + 그 아래 밝은 줄인지 — 색만 보고 빠르게 판단"""
    w, h = img.size; y1 = int(h * 0.055); y2 = int(h * 0.92)
    dark = [img.getpixel((int(w * f), y1)) for f in (0.03, 0.25, 0.47, 0.62, 0.97)]
    light = [img.getpixel((int(w * f), y2)) for f in (0.03, 0.5, 0.97)]
    isdark = lambda p: max(p[:3]) < 130 and max(p[:3]) - min(p[:3]) < 30
    return sum(isdark(p) for p in dark) >= 4 and sum(min(p[:3]) > 170 for p in light) >= 2


def loop(game_rect):
    """캡처와 글자 인식을 나눠서 돌림 (0.2.6) — 빠르게 넘겨도 쪽을 놓치지 않게:
    · 캡처(이 함수 · 약 0.03초마다): 표가 '멈춘' 화면(직전 캡처와 같음)이고 마지막으로 줄 세운 화면과 다르면 그림을 줄에 넣음
    · 인식(ocr_worker · 한 장에 약 0.2초): 줄에 쌓인 그림을 넘긴 순서대로 읽어 합침 — 넘기는 속도가 인식보다 빨라도 그림은 남아 있어 뒤따라 읽음"""
    import capture, collections
    St = GH.St; q = collections.deque(); wait = 1.0; gone = 0; prev = None; queued = None; moving = 0; active = False
    small = lambda im: im.resize((748, 199)).convert('L').tobytes()                # 글자만 바뀐 쪽도 구분되는 크기
    same = lambda a, b: a is not None and b is not None and sum(abs(x - y) > 16 for x, y in zip(a, b)) < 12
    threading.Thread(target=ocr_worker, args=(q, game_rect), daemon=True).start()
    while not St.quit:
        time.sleep(wait)
        r = game_rect()
        if not r:
            wait = 1.0; continue
        x, y, w, h = r; tb, ub, k = boxes(w, h)
        try:
            img = capture.grab((x + tb[0], y + tb[1], x + tb[2], y + tb[3]))
        except Exception:
            continue
        if not looks_like_table(img):
            # 쪽을 넘기는 순간에는 표가 잠깐 안 보임 — 2초 넘게 안 보일 때만 '기록 화면을 닫았다'로 보고 이어 붙이기(묶음)를 끝냄
            gone = gone or time.time(); prev = None
            if time.time() - gone > 2.0:
                if active:
                    active = False; queued = None; q.append(None)                  # None = 묶음 끝
                wait = 1.0
            else:
                wait = 0.04
            continue
        wait = 0.02; gone = 0; active = True
        sm = small(img)
        if same(sm, queued):                                                        # 이미 줄에 넣은 화면 그대로
            prev = sm; moving = 0; continue
        if not same(sm, prev):                                                      # 아직 바뀌는 중 — 다음 캡처와 같아질 때까지 기다림 (0.4초 넘게 계속 바뀌면 그냥 넣음)
            prev = sm; moving = moving or time.time()
            if time.time() - moving < 0.4:
                continue
        moving = 0; prev = sm; queued = sm
        if len(q) < 60:
            bands = []
            for b in page_boxes(w, h):                                              # 쪽 번호 띠 — 표와 같은 순간의 화면으로
                try:
                    bands.append(capture.grab((x + b[0], y + b[1], x + b[2], y + b[3])))
                except Exception:
                    pass
            q.append((img, (x, y, w, h), bands))
        St.gacha_wait = len(q)


def ocr_worker(q, game_rect):
    import capture
    St = GH.St; fail = 0; fresh = True; rect = None; nodump = 0
    while not St.quit:
        if not q:
            if fail and time.time() - fail > 0.9:                                   # 못 읽은 쪽 뒤로 0.9초 동안 제대로 읽힌 쪽이 없음 → 정말 못 읽은 것(넘기는 중간 화면이 아님)
                fail = 0; St.gacha_status = '이 페이지를 읽지 못했습니다 — 이전 페이지로 갔다가 다시 넘겨 주십시오'; notify({'bad': 'ocr'}, rect)
            time.sleep(0.03); continue
        item = q.popleft()
        if item is None:                                                            # 기록 화면을 닫음 — 묶음은 남겨 두고(같은 쪽으로 돌아오면 이어 붙임) 표시만 해 둠
            if GH.chain:
                GH.chain['stale'] = True
            fresh = True; fail = 0
            try:
                import toast; toast.hide()
            except Exception:
                pass
            St.gacha_status = f'모은 기록 {count():,}건 — 관측 기록 화면을 열면 이어서 읽습니다' if count() else ''
            continue
        img, rect, bands = item; x, y, w, h = rect; tb, ub, k = boxes(w, h)
        scale = 2244 / img.width                                                   # OCR 은 표 너비 2244px(= 1280 기준의 3배)로 맞춰 읽음
        if abs(scale - 1) > 0.02:
            img = img.resize((2244, int(round(img.height * scale))))
        words = GH.ocr.read(img)
        if words is None:
            St.gacha_status = GH.ocr.err or '글자 인식을 쓰지 못했어요'; continue
        rows = parse(words, 3.0)
        if rows is None:
            dbg('NOT_TABLE', [w_[0] for w_ in words][:30], img); continue
        recs = to_records(rows) if rows else []
        if recs is None:                                                            # 이름 · 배너 · 시각이 안 맞는 줄이 있음 → 크기를 바꿔 다시 읽고 안 맞던 칸만 채움 (12-20)
            rows, recs = reread(img, rows)
        pn = read_page(bands)
        if recs is not None and rows and pn and pn[0] < pn[1] and len(recs) < ROWS:  # 마지막 쪽이 아닌데 5줄이 안 됨 = 줄 하나가 통째로 안 읽힘 → 못 읽은 쪽으로
            dbg('SHORT', rows, img, extra=f'{pn[0]}/{pn[1]}'); recs = None
        if recs is None:                                                            # 넘기는 중간 화면이거나 잘못 읽힌 쪽 — 버림 (다시 지나가면 읽힘) · 0.9초 안에 제대로 읽힌 쪽이 안 나오면 화면에 알림
            GH.bad += 1; dbg('UNMATCHED', rows, img if GH.bad <= 20 else None); fail = fail or time.time()
            continue
        GH.bad = 0; fail = 0
        dbg('PAGE', rows, extra=f'q{len(q)} ' + (f'{pn[0]}/{pn[1]}' if pn else 'nopage'))
        if not rows:
            St.gacha_status = '이 관측 종류에는 기록이 없습니다'; continue
        if not pn and nodump < 4:                                                   # 쪽 번호를 못 읽음 — 원인을 보려고 띠 그림을 남김(이 PC 안에만 · 실행마다 4번까지)
            nodump += 1
            for bi, bim in enumerate(bands):
                dbg(f'NOPAGE band{bi}', img=bim)
        if not GH.data.get('uid') or fresh:                                         # UID: 왼쪽 아래 글자 (처음 · 기록 화면을 새로 열 때 한 번)
            fresh = False
            try:
                u = capture.grab((x + ub[0], y + ub[1], x + ub[2], y + ub[3])); u = u.resize((u.width * 2, u.height * 2)) if u.height < 130 else u
                m = re.search(r'[:：]\s*(\d{9,20})', ''.join(t for t, *_ in (GH.ocr.read(u) or [])))   # 'UID' 글자는 가끔 틀리게 읽혀서 ':' 뒤의 숫자만 봄
                if m and m.group(1) != GH.data.get('uid'):
                    if GH.data.get('uid') and count():                             # 다른 계정이면 기록을 섞지 않음 — 새 계정으로 다시 시작
                        os.replace(GH.path, GH.path.replace('.json', f'-{GH.data["uid"]}.json')) if os.path.exists(GH.path) else None
                        GH.data['types'] = {}
                    GH.data['uid'] = m.group(1)
            except Exception:
                pass
        info = feed(recs, pn)
        if info and info.get('bad'):
            St.gacha_status = '페이지 번호를 읽지 못했습니다 — 이전 페이지로 갔다가 다시 넘겨 주십시오'
        if info:
            notify(info, rect)
        if q:
            St.gacha_status += f' (읽을 화면 {len(q)}장 남음)'


def on_message(data):
    """사이트가 관측 기록을 달라고 하면 기존 트래커와 같은 형식으로 답함"""
    try:
        if json.loads(data).get('t') != 'gacha_get':
            return None
    except Exception:
        return None
    out = []; uid = GH.data.get('uid') or ''
    with GH.lock:
        for ty, rows in GH.data['types'].items():
            for at, grp in groups(rows):
                by = {}
                for r in chrono(grp):                                               # 그 분 안에서 관측한 순서대로 순번
                    key = at * 100000 + r['p']; s = by.get(key, 0); by[key] = s + 1
                    out.append({'r': key, 's': s, 'i': r['i'], 't': r['t'], 'n': 1, 'p': r['p'], 'at': at, 'g': int(ty), 'u': uid})
    out.sort(key=lambda x: (x['at'], x['r'], x['s']))
    # v 3 (12-04): 10연 안 순서를 바로잡은 순번 — 사이트는 v 2 이하(예전 트래커)의 순번만 고쳐 씀
    return json.dumps({'t': 'gacha', 'v': 3, 'app': 'promilia-tracker', 'src': 'ocr', 'uid': uid, 'records': out}, ensure_ascii=False, separators=(',', ':'))


def clear():
    """관측 기록 삭제하기 (2.4.1 · 12-05 사용자 지시): 이 PC 의 기록 파일을 지우고 처음부터 다시 모음 (UID 는 남김)"""
    with GH.lock:
        GH.data = {'v': 1, 'app': 'promilia-tracker2', 'uid': GH.data.get('uid', ''), 'types': {}}; GH.chain = None
        for p in (GH.path, GH.path + '.tmp'):
            try:
                os.remove(p)
            except OSError:
                pass
    if GH.St is not None:
        GH.St.gacha_count = 0; GH.St.gacha_status = '관측 기록을 모두 지웠어요 — 게임에서 기록 화면을 열면 다시 모아요'


def start(St, here, game_rect):
    GH.St = St; GH.path = os.path.join(here, 'promilia-tracker2-gacha.json'); load()
    St.gacha_count = count(); St.gacha_status = ''

    def run():
        try:
            GH.names = Names(os.path.join(here, 'maps'))
        except Exception:
            St.gacha_status = '관측 자료를 받지 못했어요 (인터넷 연결 확인)'; return
        loop(game_rect)
    threading.Thread(target=run, daemon=True).start()
