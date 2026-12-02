import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from poses import POSES, render

W, H, FPS = 1920, 1080, 30
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FBOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
font = lambda size, f=FB: ImageFont.truetype(f, size, index=0)

NAVY, ORANGE, GREEN = (52, 62, 110), (233, 114, 76), (79, 154, 90)
FLOOR_Y = 950
T_SWAP, SEG = 0.8, 7.5          # いれかわり / 1ポーズの ながさ（さいごの3びょうが カウントダウン）
POSE_LEN = SEG
INTRO_LEN = 3.0
TITLE_LEN, END_LEN = 4.0, 4.5

ease_out = lambda t: 1 - (1 - t) ** 3
ease_in = lambda t: t ** 3
def back_out(t, s=1.4):
    t -= 1
    return t * t * ((s + 1) * t + s) + 1

# ---------- 背景 ----------
def background():
    y = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([255, 246, 226]), np.array([226, 242, 236])
    g = (top * (1 - y) + bot * y)[:, None, :].repeat(W, 1)[:, :, 0, :] if False else None
    arr = np.zeros((H, W, 3), np.uint8)
    for c in range(3):
        arr[:, :, c] = (top[c] * (1 - y) + bot[c] * y).astype(np.uint8)
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    d.rectangle((0, FLOOR_Y, W, H), fill=(190, 222, 180))
    d.rectangle((0, FLOOR_Y, W, FLOOR_Y + 8), fill=(160, 204, 150))
    # 雲
    for cx, cy, s in ((260, 170, 1.0), (1560, 120, 0.8), (110, 430, 0.55)):
        for dx, dy, r in ((0, 0, 50), (55, -20, 60), (115, 0, 48)):
            d.ellipse((cx + (dx - r) * s, cy + (dy - r) * s, cx + (dx + r) * s, cy + (dy + r) * s), fill=(255, 255, 255))
    return img
BG = background()

def text_c(d, xy, t, f, fill, stroke=0, sf=(255, 255, 255)):
    w = d.textlength(t, font=f)
    d.text((xy[0] - w / 2, xy[1]), t, font=f, fill=fill, stroke_width=stroke, stroke_fill=sf)

# ---------- カウントダウンの素材（なめらかにするため大きく描いて縮小） ----------
CX, CY, CR = 1640, 560, 150
def disc_sprite(label, color, size_txt):
    S = 3; R = CR * S
    im = Image.new("RGBA", (2 * R + 20 * S, 2 * R + 20 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = im.width // 2
    d.ellipse((c - R, c - R, c + R, c + R), fill=color + (255,), outline=(255, 255, 255, 255), width=10 * S)
    f = font(size_txt * S)
    bb = d.textbbox((0, 0), label, font=f)
    d.text((c - (bb[0] + bb[2]) / 2, c - (bb[1] + bb[3]) / 2), label, font=f, fill=(255, 255, 255, 255))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)
DIGITS = {n: disc_sprite(str(n), ORANGE, 190) for n in (3, 2, 1)}
START_DISC = disc_sprite("スタート！", GREEN, 52)
POSE_DISC = disc_sprite("ポーズ！", GREEN, 62)

def ring_sprite(frac):
    S = 3; R = CR * S; pad = 20 * S
    im = Image.new("RGBA", (2 * R + pad, 2 * R + pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); c = im.width // 2
    d.ellipse((c - R, c - R, c + R, c + R), fill=(255, 255, 255, 235))
    box = (c - R + 14 * S, c - R + 14 * S, c + R - 14 * S, c + R - 14 * S)
    d.arc(box, 0, 360, fill=(230, 226, 214, 255), width=26 * S)
    if frac > 0:
        d.arc(box, -90, -90 + 360 * frac, fill=GREEN + (255,), width=26 * S)
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)
RINGS = [ring_sprite(i / 60) for i in range(61)]

def paste_c(frame, spr, cx, cy, scale=1.0):
    if scale != 1.0:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BILINEAR)
    frame.paste(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)), spr)

def star(d, cx, cy, r, fill):
    pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy - rr * math.sin(a)))
    d.polygon(pts, fill=fill)

# ---------- エンコード ----------
def encoder(path):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", "-r", str(FPS), path], stdin=subprocess.PIPE)

def write_scene(name, n_frames, draw):
    tmp = f"{OUT}/{name}.tmp.mp4"
    p = encoder(tmp)
    for i in range(n_frames):
        p.stdin.write(draw(i / FPS).tobytes())
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, f"{OUT}/{name}.mp4")

# ---------- シルエット（色ちがい2種類） ----------
def sil(pose, color, maxw=1000, maxh=640):
    im = render(pose, color=color + (255,))
    ref = render(POSES[0])          # いちばん せの たかい ばんざいに そろえる
    k = min(maxh / ref.height, maxw / im.width)
    return im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)

def name_layer(pose):
    im = Image.new("RGBA", (1500, 220), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    text_c(d, (750, 0), pose["name"], font(96), NAVY, 10)
    text_c(d, (750, 130), pose["tip"], font(44, FBOLD), (110, 115, 105), 6)
    return im

def countdown(f, d, tc, label):
    n = 3 - int(tc); k = tc - int(tc)
    paste_c(f, DIGITS[n], CX, CY, back_out(min(1, k / 0.25)) if k < 0.25 else 1.0)
    text_c(d, (CX, CY + 175), label, font(40), NAVY, 6)

def pose_frame(t, cur, prev, nm, last):
    """cur/prev: シルエット画像。t=0 で ポーズ！（prev が ひだりへ、cur が みぎから）"""
    f = BG_HDR[cur_idx[0]].copy(); d = ImageDraw.Draw(f)
    xc = 900
    a = min(1, t / T_SWAP)
    e = a * a * (3 - 2 * a)            # ベルトコンベアのように いっしょに ながれる
    D = 1250
    x = xc + D * (1 - e)
    if prev is not None and a < 1:
        px = x - D
        f.paste(prev, (int(px - prev.width / 2), FLOOR_Y + 6 - prev.height), prev)
    sc = 1 + 0.02 * math.sin(t * math.pi * 2 / 1.5) if a >= 1 else 1.0
    s2 = cur if sc == 1.0 else cur.resize((int(cur.width * sc), int(cur.height * sc)), Image.BILINEAR)
    f.paste(s2, (int(x - s2.width / 2), FLOOR_Y + 6 - s2.height), s2)
    # なまえ（ポンと でる）
    ns = back_out(min(1, t / 0.35)) if t < 0.35 else 1.0
    paste_c(f, nm, 900, 120 + 110, max(0.01, ns))
    left = SEG - t
    if t < 0.9:
        paste_c(f, POSE_DISC, CX, CY, back_out(min(1, t / 0.25)) if t < 0.25 else 1.0)
    elif left > 3:
        paste_c(f, RINGS[round((left - 3) / (SEG - 3) * 60)], CX, CY)
        text_c(d, (CX, CY - 95), str(math.ceil(left - 3)), font(130), GREEN)
        text_c(d, (CX, CY + 175), "そのまま キープ！", font(40), NAVY, 6)
    else:
        countdown(f, d, 3 - left, "おしまい まで" if last else "つぎの ポーズ まで")
    return f

cur_idx = [0]

def header(idx, pose):
    f = BG.copy(); d = ImageDraw.Draw(f)
    d.rounded_rectangle((40, 36, 420, 104), 34, fill=(255, 255, 255))
    d.text((70, 44), "まねっこ ポーズ", font=font(40), fill=GREEN)
    d.rounded_rectangle((W - 260, 36, W - 40, 104), 34, fill=NAVY)
    text_c(d, (W - 150, 42), f"{idx + 1} / {len(POSES)}", font(42), (255, 255, 255))
    return f

def title_frame(t, small):
    f = BG.copy(); d = ImageDraw.Draw(f)
    a = min(1, t / 0.6)
    y = 230 + (1 - back_out(a)) * -300
    text_c(d, (W / 2, y), "まねっこ ポーズ！", font(150), ORANGE, 14)
    if t > 0.7:
        text_c(d, (W / 2, 450), "シルエットと おなじ ポーズを しよう", font(58), NAVY, 8)
    for k, s in enumerate(small):
        tt = t - 1.0 - k * 0.25
        if tt > 0:
            x = [560, 960, 1360][k]
            yy = FLOOR_Y + 6 - s.height + (1 - back_out(min(1, tt / 0.4))) * 120
            f.paste(s, (int(x - s.width / 2), int(yy)), s)
    return f

def intro_frame(t):
    f = BG.copy(); d = ImageDraw.Draw(f)
    text_c(d, (900, 360), "じゅんびは いいかな？", font(80), NAVY, 10)
    countdown(f, d, t, "スタート まで")
    return f

def end_frame(t, small):
    f = BG.copy(); d = ImageDraw.Draw(f)
    a = min(1, t / 0.5)
    text_c(d, (W / 2, 190), "よくできました！", font(int(150 * (0.6 + 0.4 * back_out(a)))), ORANGE, 14)
    for k in range(5):
        if t > 0.4 + k * 0.15:
            star(d, 560 + k * 200, 530, 60 + 8 * math.sin(t * 4 + k), (250, 200, 60))
    for k, s in enumerate(small):
        x = [560, 960, 1360][k]
        bob = abs(math.sin(t * 3 + k)) * 30
        f.paste(s, (int(x - s.width / 2), int(FLOOR_Y + 6 - s.height - bob)), s)
    return f

# ---------- 音（カウントダウンの ピッ、ポーズの ポーン） ----------
SR = 44100
def tone(freq, dur, vol=0.35):
    n = int(SR * dur); t = np.arange(n) / SR
    env = np.minimum(1, t / 0.005) * np.exp(-t * 6 / dur)
    return vol * env * (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t))

def build_audio(total):
    buf = np.zeros(int(SR * (total + 1)))
    def add(at, sig):
        i = int(at * SR); buf[i:i + len(sig)] += sig[:len(buf) - i]
    for k, fr in enumerate((523, 659, 784, 1047)):
        add(0.3 + k * 0.15, tone(fr, 0.35, 0.25))
    for k in range(3):
        add(TITLE_LEN + k, tone(880, 0.18))
    for p in range(len(POSES)):
        base = TITLE_LEN + INTRO_LEN + p * SEG
        add(base, tone(1320, 0.7, 0.4))
        for k in range(3):
            add(base + SEG - 3 + k, tone(880, 0.18))
    e = TITLE_LEN + INTRO_LEN + len(POSES) * SEG
    for k, fr in enumerate((784, 988, 1175, 1568)):
        add(e + 0.2 + k * 0.18, tone(fr, 0.5, 0.25))
    buf = buf[:int(SR * total)]
    buf = np.clip(buf, -1, 1)
    with wave.open(f"{OUT}/audio.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((buf * 32000).astype(np.int16).tobytes())

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    small = [sil(POSES[k], NAVY, 300, 380) for k in (0, 3, 9)]
    A = [sil(p, NAVY) for p in POSES]
    B = [sil(p, ORANGE) for p in POSES]
    if mode == "preview":
        BG_HDR = [header(i, p) for i, p in enumerate(POSES)]
        for idx, t in ((4, 0.35), (4, 3.0), (4, 5.6), (9, 6.8)):
            cur_idx[0] = idx
            pose_frame(t, A[idx], A[idx - 1], name_layer(POSES[idx]), idx == 9).save(f"{OUT}/p_{idx}_{t}.jpg", quality=90)
        intro_frame(1.2).save(f"{OUT}/p_intro.jpg", quality=90)
        sys.exit()
    names = []
    write_scene("00_title", int(TITLE_LEN * FPS), lambda t: title_frame(t, small)); names.append("00_title")
    write_scene("01_intro", int(INTRO_LEN * FPS), intro_frame); names.append("01_intro")
    BG_HDR = [header(i, p) for i, p in enumerate(POSES)]
    for idx, p in enumerate(POSES):
        cur_idx[0] = idx
        nm = name_layer(p); prev = A[idx - 1] if idx else None
        fn = f"{idx + 2:02d}_pose"
        write_scene(fn, int(SEG * FPS), lambda t, idx=idx, nm=nm, prev=prev: pose_frame(t, A[idx], prev, nm, idx == len(POSES) - 1))
        names.append(fn); print(fn, flush=True)
    write_scene("99_end", int(END_LEN * FPS), lambda t: end_frame(t, small)); names.append("99_end")
    total = TITLE_LEN + INTRO_LEN + len(POSES) * SEG + END_LEN
    build_audio(total)
    with open(f"{OUT}/list.txt", "w") as fl:
        fl.writelines(f"file '{n}.mp4'\n" for n in names)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt",
                    "-c", "copy", f"{OUT}/video_noaudio.mp4"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{OUT}/video_noaudio.mp4", "-i", f"{OUT}/audio.wav",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", f"{OUT}/manekko_pose.mp4"], check=True)
    print("done")
