"""まねっこポーズ：シルエットの描画"""
import math
from PIL import Image, ImageDraw, ImageFilter

# 角度はすべて「真下=0、体の外側へ開く向きがプラス」（左右対称に指定できる）
# arm: (上腕, 前腕)  leg: (もも, すね)  tilt: 上半身のかたむき（右へ +）
POSES = [
    dict(name="ばんざい！", tip="りょうてを まっすぐ うえへ",
         armL=(165, 172), armR=(165, 172), legL=(6, 6), legR=(6, 6)),
    dict(name="ちからこぶ！", tip="うでを まげて つよそうに",
         armL=(95, 185), armR=(95, 185), legL=(10, 10), legR=(10, 10)),
    dict(name="こしに て", tip="てを こしに あてて むねを はろう",
         armL=(45, -55), armR=(45, -55), legL=(8, 8), legR=(8, 8)),
    dict(name="おほしさま！", tip="てあしを おおきく ひろげよう",
         armL=(130, 130), armR=(130, 130), legL=(28, 28), legR=(28, 28)),
    dict(name="よこに のびー", tip="かたてを あげて からだを よこに たおそう",
         armL=(8, 4), armR=(168, 192), legL=(8, 8), legR=(8, 8), tilt=-20),
    dict(name="かにさん", tip="こしを おとして チョキチョキ",
         armL=(70, 150), armR=(70, 150), legL=(50, -5), legR=(50, -5), claws=True),
    dict(name="おすもうさん", tip="あしを ひらいて ひざに て",
         armL=(28, 12), armR=(28, 12), legL=(68, 2), legR=(68, 2)),
    dict(name="かかし", tip="かたあしで たって りょうてを よこに",
         armL=(90, 90), armR=(90, 90), legL=(3, 3), legR=(75, -10)),
    dict(name="かえる", tip="しゃがんで てを ゆかに",
         armL=(12, 4), armR=(12, 4), legL=(95, 22), legR=(95, 22), thigh=0.45, tscale=0.42),
    dict(name="きの ポーズ", tip="かたあしで たって てを あたまの うえで あわせる",
         armL=(150, 215), armR=(150, 215), legL=(2, 2), legR=(45, -75)),
]

U = 80          # 1単位のピクセル数（出力サイズ）
SS = 3          # なめらかにするための拡大率
ARM, LEG = (1.35, 1.3), (1.85, 1.8)


def polar(p, ang, length, side):
    """side=-1:左 +1:右。ang 0=下、外へ開くとプラス（y は上が+）"""
    a = math.radians(ang)
    return (p[0] + side * math.sin(a) * length, p[1] - math.cos(a) * length)


def rot(p, c, deg):
    a = math.radians(-deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def skeleton(pose):
    tilt = pose.get("tilt", 0)
    t = pose.get("tscale", 1.0)
    hip = (0.0, 0.0)
    hipL, hipR = (-0.45, 0.0), (0.45, 0.0)
    pelvisTop = (0.0, 0.6)
    neck = (0.0, 3.25 * t)
    shL, shR = (-0.95, 2.95 * t), (0.95, 2.95 * t)
    head = (0.0, 3.25 * t + 0.95)
    up = [neck, shL, shR, head, pelvisTop]
    neck, shL, shR, head, pelvisTop = [rot(p, hip, tilt) for p in up]
    bones, J = [], {}
    for side, sh, key in ((-1, shL, "armL"), (1, shR, "armR")):
        a1, a2 = pose[key]
        el = rot(polar(rot(sh, hip, -tilt), a1, ARM[0], side), hip, tilt)
        hd = rot(polar(rot(el, hip, -tilt), a2, ARM[1], side), hip, tilt)
        bones += [(sh, el, 0.56), (el, hd, 0.5)]
        J[key] = hd
    for side, hp, key in ((-1, hipL, "legL"), (1, hipR, "legR")):
        a1, a2 = pose[key]
        kn = polar(hp, a1, LEG[0] * pose.get("thigh", 1.0), side)
        ft = polar(kn, a2, LEG[1], side)
        bones += [(hp, kn, 0.8), (kn, ft, 0.66)]
        J[key] = ft
        J[key + "knee"] = kn
    torso = [shL, shR, rot((0.8, -0.1), hip, 0), (-0.8, -0.1)]
    return bones, torso, head, J


def render(pose, color=(52, 62, 110, 255), height_px=None):
    """シルエットを RGBA 画像で返す（足もとが画像の下端）"""
    bones, torso, head, J = skeleton(pose)
    pts = [p for b in bones for p in b[:2]] + torso + [head]
    feet_y = min(p[1] for b in bones for p in b[:2]) - 0.3
    minx = min(p[0] for p in pts) - 1.0
    maxx = max(p[0] for p in pts) + 1.0
    maxy = max(p[1] for p in pts) + 1.0
    s = U * SS
    W, H = int((maxx - minx) * s), int((maxy - feet_y) * s)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    T = lambda p: ((p[0] - minx) * s, (maxy - p[1]) * s)

    def capsule(a, b, w):
        r = w / 2 * s
        (x1, y1), (x2, y2) = T(a), T(b)
        L = math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = -(y2 - y1) / L * r, (x2 - x1) / L * r
        d.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], fill=color)
        for p in (a, b):
            x, y = T(p); d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    d.polygon([T(p) for p in torso], fill=color)
    for a, b, w in bones:
        capsule(a, b, w)
    # 首と あたま
    capsule(torso[0], torso[1], 0.5)
    hx, hy = T(head); r = 0.78 * s
    d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=color)
    neck_base = ((torso[0][0] + torso[1][0]) / 2, (torso[0][1] + torso[1][1]) / 2)
    capsule(neck_base, head, 0.55)
    # 手と足先
    for key in ("armL", "armR"):
        x, y = T(J[key]); r = 0.33 * s
        if pose.get("claws"):
            for dx in (-0.3, 0.3):
                capsule(J[key], (J[key][0] + dx, J[key][1] + 0.75), 0.28)
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)
    for key, side in (("legL", -1), ("legR", 1)):
        f = J[key]
        if f[1] - feet_y < 0.6:   # 地面についている足には くつ
            capsule((f[0], f[1]), (f[0] + side * 0.5, f[1] - 0.05), 0.5)
    img = img.resize((W // SS, H // SS), Image.LANCZOS)
    return img


if __name__ == "__main__":
    sheet = Image.new("RGBA", (2000, 1400), (250, 244, 230, 255))
    x, y = 20, 20
    for i, p in enumerate(POSES):
        im = render(p)
        im.thumbnail((360, 640))
        sheet.alpha_composite(im, (x, y + 640 - im.height))
        x += 390
        if i == 4: x, y = 20, 720
    sheet.convert("RGB").save("/home/claude/pose/sheet.png")
