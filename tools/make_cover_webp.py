"""블로그 표지 WebP 합성기.

글자가 없는 장면 영상(또는 스틸 이미지)에 브랜드명·핵심 소제목·제목을 에이투지체로 얹어
720x720, 5초, 10fps, 무한 반복 WebP를 만든다. 배치 기준은
webp-agent/guides/화면설계서.md 를 따른다.

브랜드명은 프로젝트 루트 brand.json 의 brand_name 을 쓴다(--brand 로 덮어쓸 수 있다).
폰트는 webp-agent/font/ 에 직접 넣는다(webp-agent/font/README.md 참고).

사용 예
  # 1) 문구가 640px 폭에 들어가는지 먼저 확인 (생성 비용을 쓰기 전)
  python tools/make_cover_webp.py --measure --title "스마트폰 사진,|앨범 3개로 정리하는 법" \
      --subtitle "가족·영수증·스크린샷으로 나누기"

  # 2) 장면 영상으로 합성
  python tools/make_cover_webp.py --video scene.mp4 \
      --title "스마트폰 사진,|앨범 3개로 정리하는 법" --subtitle "가족·영수증·스크린샷으로 나누기" \
      --out output/주제/images/thumbnail.webp --scene-out output/주제/images/webp/scene-first.png \
      --check-dir <임시 폴더>

  # 3) 영상 생성에 실패했을 때: 스틸 이미지 + 느린 줌 (대체 수단)
  python tools/make_cover_webp.py --image scene.png --title "..." --subtitle "..." --out ...

제목 줄바꿈은 '|' 로 표시한다(한두 줄).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE = 720
LEFT = 40
MAX_TEXT_W = 640
TITLE_BOTTOM = 658          # 제목 블록 아래 끝 (하단 여백 62px)
SUB_GAP = 52                # 소제목 윗변 ~ 제목 윗변
GRADIENT_LEAD = 77          # 소제목 윗변보다 이만큼 위에서 그라데이션 시작
GRADIENT_COLOR = (0x24, 0x10, 0x13)
GRADIENT_MAX_ALPHA = 0.97
BRAND_POS = (LEFT, 30)
BRAND_COLOR = (0xFF, 0xF3, 0xDC)
SUB_COLOR = (0xF3, 0xD2, 0x77)
TITLE_COLOR = (0xFF, 0xF8, 0xEE)

DEFAULT_FONT_DIR = Path(__file__).resolve().parents[1] / "webp-agent" / "font"
FONT_FILES = {
    "brand": "에이투지체-6SemiBold.otf",
    "sub": "에이투지체-5Medium.otf",
    "title": "에이투지체-8ExtraBold.otf",
}


BRAND_FILE = Path(__file__).resolve().parents[1] / "brand.json"
BRAND_PLACEHOLDER = "내 브랜드"


def default_brand():
    """brand.json 의 brand_name. 파일이 없거나 비어 있으면 자리 표시 문구."""
    try:
        name = str(json.loads(BRAND_FILE.read_text(encoding="utf-8")).get("brand_name", "")).strip()
    except (OSError, ValueError, AttributeError):
        name = ""
    return name or BRAND_PLACEHOLDER


def fail(msg, code=2):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False, indent=2))
    sys.exit(code)


def load_font(font_dir, key, size):
    path = Path(font_dir) / FONT_FILES[key]
    if not path.exists():
        fail(f"폰트 파일이 없습니다: {path} (내려받는 방법: webp-agent/font/README.md)")
    return ImageFont.truetype(str(path), size)


def fit(font_dir, key, lines, start, minimum):
    """가장 긴 줄이 MAX_TEXT_W 안에 들어갈 때까지 글자 크기를 줄인다."""
    size = start
    while True:
        font = load_font(font_dir, key, size)
        widths = [round(font.getlength(t)) for t in lines]
        if max(widths) <= MAX_TEXT_W or size <= minimum:
            return font, size, widths
        size -= 2


def plan_layout(args):
    title_lines = [t.strip() for t in args.title.split("|") if t.strip()]
    if not 1 <= len(title_lines) <= 2:
        fail("제목은 한두 줄이어야 합니다. '|' 로 줄을 나눠 주세요.")
    subtitle = args.subtitle.strip()

    t_font, t_size, t_widths = fit(args.font_dir, "title", title_lines, 56, 40)
    s_font, s_size, s_widths = fit(args.font_dir, "sub", [subtitle], 24, 20)
    b_font = load_font(args.font_dir, "brand", 22)

    problems = []
    if max(t_widths) > MAX_TEXT_W:
        problems.append(
            f"제목이 최소 크기 {t_size}px에서도 {max(t_widths)}px로 {MAX_TEXT_W}px를 넘습니다. "
            "구절 경계에서 줄을 다시 나누거나 짧은 표지용 제목을 제안하세요."
        )
    if s_widths[0] > MAX_TEXT_W:
        problems.append(
            f"소제목이 최소 크기 {s_size}px에서도 {s_widths[0]}px입니다. 핵심 동작이나 기준 하나만 남겨 줄이세요."
        )

    line_h = round(t_size * 1.1)
    title_top = TITLE_BOTTOM - line_h * len(title_lines)
    sub_top = title_top - SUB_GAP
    layout = {
        "title_lines": title_lines,
        "title_font_px": t_size,
        "title_line_widths_px": t_widths,
        "title_top_y": title_top,
        "subtitle": subtitle,
        "subtitle_font_px": s_size,
        "subtitle_width_px": s_widths[0],
        "subtitle_top_y": sub_top,
        "gradient_start_y": sub_top - GRADIENT_LEAD,
        "max_text_width_px": MAX_TEXT_W,
        "scene_safe_area_y": [70, sub_top - 25],
    }
    return layout, problems, (t_font, s_font, b_font, line_h)


def build_overlay(args, layout, fonts):
    t_font, s_font, b_font, line_h = fonts
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

    # 하단 그라데이션: 투명 -> 짙은 적갈색
    g0, g1 = layout["gradient_start_y"], layout["title_top_y"]
    column = Image.new("L", (1, SIZE), 0)
    for y in range(SIZE):
        if y <= g0:
            a = 0.0
        elif y >= g1:
            a = GRADIENT_MAX_ALPHA
        else:
            t = (y - g0) / (g1 - g0)
            a = GRADIENT_MAX_ALPHA * (t * t * (3 - 2 * t))
        column.putpixel((0, y), round(a * 255))
    grad = Image.new("RGBA", (SIZE, SIZE), GRADIENT_COLOR + (255,))
    grad.putalpha(column.resize((SIZE, SIZE)))
    overlay = Image.alpha_composite(overlay, grad)

    # 글자 그림자 (밝은 배경 위에서도 브랜드명이 읽히도록)
    shadow = Image.new("L", (SIZE, SIZE), 0)
    sd = ImageDraw.Draw(shadow)
    sd.text(BRAND_POS, args.brand, font=b_font, fill=200)
    sd.text((LEFT, layout["subtitle_top_y"]), layout["subtitle"], font=s_font, fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(5))
    shadow_layer = Image.new("RGBA", (SIZE, SIZE), (20, 8, 8, 255))
    shadow_layer.putalpha(shadow)
    overlay = Image.alpha_composite(overlay, shadow_layer)

    d = ImageDraw.Draw(overlay)
    d.text(BRAND_POS, args.brand, font=b_font, fill=BRAND_COLOR + (255,))
    d.text((LEFT, layout["subtitle_top_y"]), layout["subtitle"], font=s_font, fill=SUB_COLOR + (255,))
    for i, line in enumerate(layout["title_lines"]):
        d.text((LEFT, layout["title_top_y"] + i * line_h), line, font=t_font, fill=TITLE_COLOR + (255,))
    return overlay


def cover_resize(im, size):
    """짧은 변 기준으로 맞춘 뒤 가운데를 정사각형으로 자른다."""
    w, h = im.size
    scale = size / min(w, h)
    im = im.resize((max(size, round(w * scale)), max(size, round(h * scale))), Image.LANCZOS)
    w, h = im.size
    left, top = (w - size) // 2, (h - size) // 2
    return im.crop((left, top, left + size, top + size))


def probe_duration(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        fail(f"영상 길이를 읽지 못했습니다: {video}\n{out.stderr.strip()}")


def frames_from_video(args, n_out):
    if not shutil.which("ffmpeg"):
        fail("ffmpeg를 찾을 수 없습니다. 설치 후 다시 실행하세요.")
    k = args.crossfade_frames if args.loop == "crossfade" else 0
    need = n_out + k if args.loop != "pingpong" else n_out // 2 + 1
    usable = probe_duration(args.video) - args.start
    if usable <= 0.5:
        fail("영상이 너무 짧거나 --start 값이 영상 길이를 넘습니다.")
    # 영상이 필요한 길이보다 짧으면 전체 구간에서 고르게 뽑는다(아주 약한 슬로모션).
    extract_fps = args.fps if usable >= need / args.fps else need / usable

    tmp = Path(tempfile.mkdtemp(prefix="cover_frames_"))
    try:
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-ss", str(args.start), "-i", str(args.video),
            "-vf", f"fps={extract_fps:.4f},scale={SIZE}:{SIZE}:force_original_aspect_ratio=increase,crop={SIZE}:{SIZE}",
            "-frames:v", str(need), str(tmp / "f_%04d.png"),
        ]
        run = subprocess.run(cmd, capture_output=True, text=True)
        files = sorted(tmp.glob("f_*.png"))
        if run.returncode != 0 or not files:
            fail(f"프레임 추출 실패: {run.stderr.strip()}")
        src = [Image.open(f).convert("RGB") for f in files]
        for im in src:
            im.load()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    note = None
    if args.loop == "pingpong":
        fwd = src[: n_out // 2 + 1]
        frames = fwd + fwd[-2:0:-1]
    elif args.loop == "crossfade":
        if len(src) < n_out + k:          # 프레임이 모자라면 교차 구간을 줄인다
            k = max(0, len(src) - n_out)
            if k == 0:
                n_out = min(n_out, len(src))
            note = f"원본 프레임 부족: 교차 구간 {k}프레임, 출력 {n_out}프레임"
        frames = [src[i + k] for i in range(n_out - k)]
        for j in range(k):                # 끝을 처음 앞 구간과 섞어 이음매를 없앤다
            frames.append(Image.blend(src[n_out + j], src[j], (j + 1) / (k + 1)))
    else:
        frames = src[:n_out]
    return frames, note


def frames_from_image(args, n_out):
    base = Image.open(args.image).convert("RGB")
    big = cover_resize(base, round(SIZE * 1.5))
    frames = []
    for i in range(n_out):
        zoom = 1 + 0.05 * (0.5 - 0.5 * math.cos(2 * math.pi * i / n_out))
        side = big.size[0] / zoom                     # 소수점 단위로 잘라 프레임마다 조금씩 달라지게 한다
        off = (big.size[0] - side) / 2
        step = side / SIZE
        frames.append(big.transform((SIZE, SIZE), Image.AFFINE, (step, 0, off, 0, step, off), resample=Image.BICUBIC))
    return frames, "스틸 이미지 + 느린 줌(대체 수단): 주동작이 없습니다"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="블로그 표지 WebP 합성기")
    ap.add_argument("--video", help="글자가 없는 장면 영상(mp4 등)")
    ap.add_argument("--image", help="글자가 없는 장면 스틸. 영상 생성 실패 시 대체 수단")
    ap.add_argument("--title", required=True, help="블로그 제목. 줄바꿈은 '|'")
    ap.add_argument("--subtitle", required=True, help="핵심 소제목 한 줄")
    ap.add_argument("--brand", default=default_brand(), help="왼쪽 위 브랜드명 (기본: brand.json 의 brand_name)")
    ap.add_argument("--out", help="출력 WebP 경로")
    ap.add_argument("--still-out", help="문구가 얹힌 첫 프레임 PNG (기본: --out 과 같은 이름의 .png)")
    ap.add_argument("--scene-out", help="문구가 없는 첫 프레임 PNG (카드뉴스 표지 재사용용)")
    ap.add_argument("--check-dir", help="검수용 프레임(처음/중간/끝/360px 축소)을 저장할 폴더")
    ap.add_argument("--measure", action="store_true", help="문구 폭만 재고 끝낸다")
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--start", type=float, default=0.0, help="영상에서 쓰기 시작할 지점(초)")
    ap.add_argument("--loop", choices=["crossfade", "pingpong", "none"], default="crossfade")
    ap.add_argument("--crossfade-frames", type=int, default=6)
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--font-dir", default=str(DEFAULT_FONT_DIR))
    args = ap.parse_args()

    layout, problems, fonts = plan_layout(args)
    if args.measure or problems:
        print(json.dumps({"ok": not problems, "layout": layout, "problems": problems}, ensure_ascii=False, indent=2))
        sys.exit(2 if problems else 0)

    if bool(args.video) == bool(args.image):
        fail("--video 와 --image 중 하나만 지정하세요.")
    if not args.out:
        fail("--out 경로가 필요합니다.")

    n_out = round(args.fps * args.seconds)
    frames, note = frames_from_video(args, n_out) if args.video else frames_from_image(args, n_out)

    overlay = build_overlay(args, layout, fonts)
    composed = [Image.alpha_composite(f.convert("RGBA"), overlay).convert("RGB") for f in frames]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    composed[0].save(
        out, format="WEBP", save_all=True, append_images=composed[1:],
        duration=round(1000 / args.fps), loop=0, quality=args.quality, method=6,
    )
    still = Path(args.still_out) if args.still_out else out.with_suffix(".png")
    composed[0].save(still)
    if args.scene_out:
        Path(args.scene_out).parent.mkdir(parents=True, exist_ok=True)
        frames[0].save(args.scene_out)

    checks = {}
    if args.check_dir:
        cdir = Path(args.check_dir)
        cdir.mkdir(parents=True, exist_ok=True)
        picks = {"first": 0, "middle": len(composed) // 2, "last": len(composed) - 1}
        for name, idx in picks.items():
            p = cdir / f"check_{name}.png"
            composed[idx].save(p)
            checks[name] = str(p)
        p = cdir / "check_first_360.png"
        composed[0].resize((360, 360), Image.LANCZOS).save(p)
        checks["first_360"] = str(p)

    # 저장한 파일을 다시 열어 사양 확인
    with Image.open(out) as im:
        n = getattr(im, "n_frames", 1)
        loop = im.info.get("loop")
        size = im.size
        total_ms = 0
        for i in range(n):
            im.seek(i)
            im.load()                                  # load 해야 프레임별 duration 이 채워진다
            total_ms += im.info.get("duration") or 0
    # 이음매 점검: 마지막->첫 프레임 차이가 인접 프레임 차이보다 지나치게 크면 튄다
    def diff(a, b):
        h = ImageChops.difference(a, b).convert("L").resize((90, 90)).histogram()
        return sum(i * c for i, c in enumerate(h)) / (90 * 90)
    step = [diff(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]
    seam = diff(frames[-1], frames[0])
    avg_step = sum(step) / len(step) if step else 0.0
    warnings = []
    if args.brand == BRAND_PLACEHOLDER:
        warnings.append("브랜드명이 처음 값('내 브랜드') 그대로입니다. brand.json 의 brand_name 을 바꾸세요.")
    if note:
        warnings.append(note)
    if abs(total_ms - args.seconds * 1000) > 500:
        warnings.append(f"재생 길이가 {total_ms / 1000:.1f}초입니다(목표 {args.seconds:g}초).")
    if n < n_out * 0.8:
        warnings.append(f"프레임이 {n}개뿐입니다(목표 {n_out}). 움직임이 거의 없는 구간이 합쳐졌을 수 있습니다.")
    if seam > max(3.0, avg_step * 4):
        warnings.append(f"반복 이음매가 튈 수 있습니다(이음매 차이 {seam:.1f}, 평균 프레임 차이 {avg_step:.1f}).")
    size_mb = out.stat().st_size / 1_000_000
    if size_mb > 2.5:
        warnings.append(f"파일이 {size_mb:.1f}MB입니다. --quality 를 낮춰 보세요.")

    print(json.dumps({
        "ok": True,
        "webp": str(out), "still_png": str(still), "scene_png": args.scene_out,
        "size_px": list(size), "frames": n, "frame_ms": round(1000 / args.fps),
        "duration_s": round(total_ms / 1000, 2), "loop": "infinite" if loop == 0 else loop,
        "file_mb": round(size_mb, 2),
        "seam_diff": round(seam, 2), "avg_frame_diff": round(avg_step, 2),
        "layout": layout, "check_frames": checks, "warnings": warnings,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
