"""SPECIAL 키보 감지 시험 — python test_special.py [그림 폴더]
  · 폴더의 게임 화면마다 점수 · 걸린 시간 (파일 이름이 sp_ 로 시작하면 아이콘이 있는 화면)
  · 아이콘이 없는 화면에 아이콘을 크기 · 자리 · 흐림 · 압축을 바꿔 붙여 넣고 찾는지(되찾는 비율)"""
import glob, io, os, random, sys, time
import numpy as np
from PIL import Image, ImageFilter
import special

def main(d):
    special._load(os.path.dirname(os.path.abspath(__file__)))
    fs = [f for f in sorted(glob.glob(os.path.join(d, '*'))) if os.path.splitext(f)[1].lower() in ('.png', '.webp', '.jpg', '.jpeg')]
    neg = []; pos_s = []; neg_s = []; ms = []; nums = []; bad = 0
    for f in fs:
        im = Image.open(f).convert('RGB')
        if im.width < 900 or im.height < 500:
            continue
        t = time.perf_counter(); ok, s, at = special.detect(im, text=special.TEXT_ALERT); ms.append((time.perf_counter() - t) * 1000); nums.append((os.path.basename(f), round(special.LAST['num'], 3), ok)); bad += ok != os.path.basename(f).startswith('sp_')
        is_pos = os.path.basename(f).startswith('sp_')
        (pos_s if is_pos else neg_s).append(s)
        if not is_pos:
            neg.append(im)
        print(f'{os.path.basename(f):14s} {im.size} {"있음" if is_pos else "없음"} → {"보임" if ok else "안 보임"} {s:.3f} {ms[-1]:.0f}ms')
    print(f'있는 화면 최저 {min(pos_s or [0]):.3f} · 없는 화면 최고 {max(neg_s or [0]):.3f} · 문턱 {special.THR} · 평균 {sum(ms) / len(ms):.1f}ms · 최대 {max(ms):.0f}ms')
    print('숫자 칸(아이콘 화면):', [n for n in nums if n[0].startswith('sp_')], '· 잘못 판정', bad, '장 (글자만 있는 tx_ 화면은 이제 「안 보임」이 맞음)')
    random.seed(7); icon = special._SRC[0]; hit = n = 0; low = 1.0
    for im in neg:
        for res in ((1920, 1080), (2560, 1440), (3840, 2160), (2560, 1080), (1600, 900), (1280, 720)):
            for _ in range(3):
                b = im.resize(res, Image.BILINEAR); w = int(round(special.ICON_FRAC * res[1] * random.uniform(0.86, 1.16))); ic = icon.resize((w, round(w * icon.height / icon.width)), Image.LANCZOS)
                x = random.randint(10, res[0] - w - 10); y = random.randint(10, res[1] - ic.height - 10); b.paste(ic, (x, y), ic)
                if random.random() < 0.5:
                    b = b.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 0.9)))
                if random.random() < 0.5:
                    bio = io.BytesIO(); b.save(bio, 'JPEG', quality=random.randint(55, 85)); b = Image.open(io.BytesIO(bio.getvalue())).convert('RGB')
                ok, s, at = special.detect(b, text=False, num=False); n += 1; hit += ok; low = min(low, s)
    print(f'붙여 넣은 아이콘 되찾기 {hit} / {n} · 최저 점수 {low:.3f}')

if __name__ == '__main__':
    main(sys.argv[1])
