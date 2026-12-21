"""블로그 초안 자동 점검기 (writer·assembler 공용).

글자 수·키워드 횟수처럼 눈으로 세면 틀리기 쉬운 항목을 대신 센다.
guides/seo-guide.md 8장과 guides/style-guide.md 8장의 체크리스트 중 기계로 셀 수 있는 것만 다룬다.
결과는 참고용이며, FAIL/WARN이 나오면 해당 부분을 고치거나 완료 보고에 이유를 적는다.

사용 예
  python tools/check_draft.py output/주제/draft.md
  python tools/check_draft.py output/주제/final.md --keyword "대학 연구행정시스템 해킹"

핵심 키워드는 --keyword 로 주거나, 초안 맨 위 META 주석의 '핵심 키워드:' 줄에서 읽는다.
"""
import argparse
import re
import sys
from pathlib import Path

EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]")
ALLOWED_SYMBOLS = set("✓①②③④⑤⑥⑦⑧⑨⑩→※")
CLICHES = ["알아보겠습니다", "알아보도록 하겠습니다", "여러분", "도움이 되셨길", "다음에 또 만나", "오늘은 "]
AI_TELLS = ["결론적으로", "종합하면", "살펴보았습니다", "중요한 것은", "다양한 측면", "혁신적인", "게임 체인저", "~에 대해 자세히"]


def strip_md(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[IMAGE:[^\]]*\]", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"^\s*\|?[-:| ]+\|?\s*$", " ", text, flags=re.M)
    text = re.sub(r"[#>*_`|]", "", text)
    return re.sub(r"[ \t]+", " ", text)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--keyword")
    args = ap.parse_args()

    raw = Path(args.path).read_text(encoding="utf-8")
    rows = []

    def add(level, name, detail):
        rows.append((level, name, detail))

    meta = {}
    m = re.search(r"<!--\s*META(.*?)-->", raw, flags=re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    keyword = args.keyword or meta.get("핵심 키워드")
    body_all = re.sub(r"<!--.*?-->", "", raw, flags=re.S)

    # 제목
    tm = re.search(r"^# (.+)$", body_all, flags=re.M)
    title = tm.group(1).strip() if tm else ""
    if not title:
        add("FAIL", "제목", "'# 제목' 줄이 없습니다")
    else:
        n = len(title)
        add("PASS" if n <= 25 else ("WARN" if n <= 40 else "FAIL"), "제목 글자 수",
            f"{n}자 (공백 포함, 권장 25자 이내·최대 40자) — {title}")
        if keyword:
            pos = title.find(keyword)
            cnt = title.count(keyword)
            add("PASS" if pos == 0 and cnt == 1 else "WARN", "제목 키워드",
                f"위치 {pos if pos >= 0 else '없음'}, {cnt}회 (맨 앞 1회 권장)")

    # 구간 나누기: 참고 출처·태그는 본문 분량에서 제외
    after_title = body_all[tm.end():] if tm else body_all
    src = re.search(r"^## .*(출처|참고).*$", after_title, flags=re.M)
    main_part = after_title[: src.start()] if src else after_title
    tag_line = re.search(r"^(?:태그:\s*)?((?:#\S+\s*){2,})$", after_title, flags=re.M)
    if tag_line and not src:
        main_part = main_part.replace(tag_line.group(0), "")
    text = strip_md(main_part)
    chars = len(re.sub(r"\n+", "\n", text).strip())
    add("PASS" if chars >= 1500 else "FAIL", "본문 분량", f"{chars}자 (공백 포함, 1,500자 이상)")

    # 첫 문단
    paras = [p.strip() for p in re.split(r"\n\s*\n", main_part) if p.strip()]
    first = next((strip_md(p).strip() for p in paras if not p.startswith(("!", "[IMAGE", "#", ">", "---"))), "")
    if keyword:
        add("PASS" if keyword in first[:100] else "WARN", "첫 문단 키워드",
            f"첫 100자 안 포함 여부: {'예' if keyword in first[:100] else '아니오'} — \"{first[:60]}…\"")
        cnt = text.count(keyword)
        density = cnt * len(keyword) / max(chars, 1) * 100
        level = "PASS" if 3 <= cnt <= 5 else ("WARN" if cnt < 10 else "FAIL")
        add(level, "본문 키워드 횟수", f"'{keyword}' {cnt}회, 밀도 {density:.1f}% (3~5회·1.5~3% 권장, 10회 이상 금지)")
    else:
        add("WARN", "핵심 키워드", "META 주석에 '핵심 키워드:'가 없고 --keyword 도 없어 키워드 점검을 건너뜁니다")

    # 소제목
    h2 = [h for h in re.findall(r"^## (.+)$", main_part, flags=re.M) if "자주 묻는" not in h and "FAQ" not in h.upper()]
    q_h2 = [h for h in h2 if h.rstrip().endswith("?")]
    add("PASS" if len(h2) >= 3 else "FAIL", "소제목(##) 개수", f"{len(h2)}개 (3개 이상), 질문형 {len(q_h2)}개 (1개 이상)")
    if not q_h2:
        add("WARN", "질문형 소제목", "질문형 소제목이 없습니다")
    if keyword and not any(keyword in h for h in h2):
        add("WARN", "소제목 키워드", "핵심 키워드가 들어간 소제목이 없습니다 (연관어로 대신했다면 무시)")

    # 이미지
    markers = len(re.findall(r"\[IMAGE:", raw))
    images = len(re.findall(r"!\[[^\]]*\]\((?!.*thumbnail)[^)]*\)", raw))
    total_img = markers + images
    add("PASS" if total_img >= 5 else "WARN", "본문 이미지", f"마커 {markers}개 + 삽입된 이미지 {images}장 = {total_img} (5장 이상 권장)")

    # 표·목록
    has_table = bool(re.search(r"^\|.+\|\s*$", main_part, flags=re.M))
    has_list = bool(re.search(r"^\s*(?:[-*]|\d+\.|[①-⑩]|✓)\s", main_part, flags=re.M))
    add("PASS" if has_table or has_list else "WARN", "표·목록·체크리스트", f"표 {'있음' if has_table else '없음'}, 목록 {'있음' if has_list else '없음'}")

    # FAQ: 이 블로그는 '자주 묻는 질문' 섹션을 쓰지 않는다
    faq = len(re.findall(r"^(?:\*\*)?(?:###\s*)?Q\d*[.)]", after_title, flags=re.M))
    faq_head = bool(re.search(r"^#{2,3} .*(?:자주 묻는|FAQ|Q&A)", after_title, flags=re.M | re.I))
    add("FAIL" if faq or faq_head else "PASS", "FAQ 섹션 없음",
        f"FAQ 섹션 또는 Q. 문항 {faq}개 발견 — 이 블로그는 FAQ를 작성하지 않습니다" if faq or faq_head else "없음")

    # 출처
    add("PASS" if src else "WARN", "참고 출처 섹션", "있음" if src else "'## 참고 출처' 섹션이 없습니다")

    # 태그
    if tag_line:
        tags = re.findall(r"#(\S+)", tag_line.group(1))
        squeezed = re.sub(r"\s+", "", text).lower()
        missing = [t for t in tags if t.lower() not in squeezed]
        add("PASS" if 5 <= len(tags) <= 10 else "WARN", "태그 개수", f"{len(tags)}개 (5~10개)")
        if missing:
            add("WARN", "본문에 없는 태그", ", ".join(missing) + " (띄어쓰기를 붙여도 본문에서 찾지 못함)")
    else:
        add("WARN", "태그", "'태그: #키워드 …' 줄이 없습니다")

    # 문체
    numbers = len(set(re.findall(r"\d[\d,.]*", text)))
    add("PASS" if numbers >= 3 else "WARN", "구체 숫자", f"{numbers}종 (3개 이상)")
    jyo = len(re.findall(r"(?:이죠|것이죠|하죠|걸요|겠죠)[.?!]?", text))
    add("PASS" if jyo <= 2 else "WARN", "'-죠/-걸요' 종결", f"{jyo}회 (1~2회만)")
    add("PASS" if "결국," in text else "WARN", "'결국,' 결론 문장", "있음" if "결국," in text else "없음")
    redefine = bool(re.search(r"단순한 .{1,40}(?:아니라|넘어)", text))
    add("PASS" if redefine else "WARN", "'단순한 X가 아니라/넘어 Y'", "있음" if redefine else "없음")
    emojis = [c for c in EMOJI.findall(text) if c not in ALLOWED_SYMBOLS]
    add("PASS" if not emojis else "FAIL", "이모지", "없음" if not emojis else "발견: " + " ".join(sorted(set(emojis))))
    found = [c for c in CLICHES if c in text]
    add("PASS" if not found else "FAIL", "블로그 상투구", "없음" if not found else "발견: " + ", ".join(found))
    tells = [c for c in AI_TELLS if c in text]
    if tells:
        add("WARN", "AI 티 나는 표현", "발견: " + ", ".join(tells))
    first_person = len(re.findall(r"(?:^|\s)(?:저는|제가|저희는)\s", text))
    add("PASS" if first_person == 0 else "WARN", "1인칭 노출", f"{first_person}회 (거의 쓰지 않음)")
    left = re.findall(r"\[(?:내부 링크|추가 리서치|확인) 필요[^\]]*\]", raw)
    if left:
        add("WARN", "남은 작업 표시", f"{len(left)}개: " + " / ".join(left[:3]))

    order = {"FAIL": 0, "WARN": 1, "PASS": 2}
    print(f"# 초안 점검: {args.path}")
    print(f"핵심 키워드: {keyword or '(없음)'}")
    for level, name, detail in sorted(rows, key=lambda r: order[r[0]]):
        print(f"[{level}] {name}: {detail}")
    counts = {k: sum(1 for r in rows if r[0] == k) for k in order}
    print(f"\n요약: FAIL {counts['FAIL']} / WARN {counts['WARN']} / PASS {counts['PASS']}")


if __name__ == "__main__":
    main()
