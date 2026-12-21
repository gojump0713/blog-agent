"""HTML -> PNG 캡처 공용 스크립트 (본문 이미지, 카드뉴스 공용).

사용 예
  # 본문 이미지: .card 요소만 내용 높이에 맞춰 2배 해상도로 캡처
  python tools/capture.py --out-dir output/주제/images --selector .card --width 960 --scale 2 \
      --font Pretendard output/주제/images/html/body-1.html output/주제/images/html/body-2.html

  # 카드뉴스: 1080x1350 화면 전체를 그대로 캡처, 브랜드 폰트(에이투지체) 주입
  python tools/capture.py --out-dir "output/주제/카드뉴스" --width 1080 --height 1350 --viewport \
      --brand-fonts --font A2Z "output/주제/카드뉴스/html/card-01.html"

--brand-fonts 를 주면 webp-agent/font 에 넣어 둔 에이투지체를 font-family 'A2Z' 로 쓸 수 있다
(굵기 400 Regular / 500 Medium / 600 SemiBold / 700 Bold / 800 ExtraBold).
캡처 전에 지정한 폰트가 실제로 적용됐는지 확인하고, 글자가 영역 밖으로 넘치는 요소를 경고한다.
"""
import argparse
import base64
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

FONT_DIR = Path(__file__).resolve().parents[1] / "webp-agent" / "font"
BRAND_WEIGHTS = {
    400: "에이투지체-4Regular.otf",
    500: "에이투지체-5Medium.otf",
    600: "에이투지체-6SemiBold.otf",
    700: "에이투지체-7Bold.otf",
    800: "에이투지체-8ExtraBold.otf",
}

OVERFLOW_JS = """
(sel) => {
  const root = (sel && document.querySelector(sel)) || document.body;
  const rr = root.getBoundingClientRect();
  const out = [];
  for (const el of root.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const label = (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : el.tagName.toLowerCase())
      + ' "' + (el.textContent || '').trim().slice(0, 24) + '"';
    if (r.right > rr.right + 1 || r.left < rr.left - 1 || r.bottom > rr.bottom + 1 || r.top < rr.top - 1)
      out.push('영역 밖으로 나감: ' + label);
    else if (cs.overflow !== 'visible' && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2))
      out.push('내용이 잘림: ' + label);
  }
  return out.slice(0, 12);
}
"""


def brand_font_css():
    rules = []
    for weight, name in BRAND_WEIGHTS.items():
        path = FONT_DIR / name
        if not path.exists():
            raise FileNotFoundError(f"브랜드 폰트가 없습니다: {path} (내려받는 방법: webp-agent/font/README.md)")
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        rules.append(
            "@font-face{font-family:'A2Z';font-weight:%d;font-style:normal;"
            "src:url(data:font/otf;base64,%s) format('opentype');}" % (weight, data)
        )
    return "\n".join(rules)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="HTML -> PNG 캡처")
    ap.add_argument("html", nargs="+", help="캡처할 HTML 파일들")
    ap.add_argument("--out-dir", required=True, help="PNG 저장 폴더 (파일명은 HTML과 같은 이름)")
    ap.add_argument("--selector", default=".card", help="이 요소만 캡처 (기본 .card). --viewport 를 주면 무시")
    ap.add_argument("--viewport", action="store_true", help="요소가 아니라 화면(width x height) 전체를 캡처")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--height", type=int, default=800)
    ap.add_argument("--scale", type=float, default=1.0, help="해상도 배율 (본문 이미지는 2 권장)")
    ap.add_argument("--font", action="append", default=[], help="적용 여부를 확인할 font-family (여러 번 지정 가능)")
    ap.add_argument("--brand-fonts", action="store_true", help="에이투지체를 'A2Z' 로 주입")
    ap.add_argument("--max-kb", type=int, default=1000, help="이 용량을 넘으면 경고")
    ap.add_argument("--pdf", help="캡처한 PNG를 지정한 순서대로 묶어 PDF로도 저장 (링크드인 문서 캐러셀용)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    font_css = brand_font_css() if args.brand_fonts else None
    results, failed = [], False

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for src in args.html:
            src = Path(src).resolve()
            item = {"html": src.name, "ok": False, "warnings": []}
            results.append(item)
            if not src.exists():
                item["error"] = "HTML 파일이 없습니다"
                failed = True
                continue
            page = browser.new_page(
                viewport={"width": args.width, "height": args.height},
                device_scale_factor=args.scale,
            )
            page.goto(src.as_uri())
            if font_css:
                page.add_style_tag(content=font_css)
            page.wait_for_load_state("networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(150)

            missing = [
                fam for fam in args.font
                if not page.evaluate(
                    # 페이지에서 실제로 쓴 굵기만 로드되므로, 해당 family 중 하나라도 로드됐는지 본다
                    "(f) => [...document.fonts].some(x => x.family.replace(/[\"']/g,'') === f && x.status === 'loaded')",
                    fam,
                )
            ]
            if missing:
                item["error"] = f"폰트 미적용: {', '.join(missing)} (네트워크 또는 font-family 이름 확인)"
                failed = True
                page.close()
                continue

            selector = None if args.viewport else args.selector
            if selector and page.locator(selector).count() == 0:
                item["error"] = f"'{selector}' 요소가 없습니다"
                failed = True
                page.close()
                continue

            item["warnings"] += page.evaluate(OVERFLOW_JS, selector)
            out = out_dir / f"{src.stem}.png"
            if selector:
                page.locator(selector).first.screenshot(path=str(out))
            else:
                page.screenshot(path=str(out))
            page.close()

            kb = out.stat().st_size / 1000
            if kb > args.max_kb:
                item["warnings"].append(f"용량 {kb:.0f}KB: {args.max_kb}KB를 넘습니다")
            from PIL import Image
            with Image.open(out) as im:
                item["size_px"] = list(im.size)
            item.update(ok=True, png=str(out), kb=round(kb))
        browser.close()

    if args.pdf and not failed:
        from PIL import Image
        pages = [Image.open(r["png"]).convert("RGB") for r in results]
        Path(args.pdf).parent.mkdir(parents=True, exist_ok=True)
        pages[0].save(args.pdf, save_all=True, append_images=pages[1:], resolution=144)
        results.append({"pdf": str(args.pdf), "pages": len(pages), "kb": round(Path(args.pdf).stat().st_size / 1000)})

    print(json.dumps(results, ensure_ascii=False, indent=2))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
