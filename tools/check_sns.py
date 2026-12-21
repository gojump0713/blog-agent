"""SNS 글 분량 점검기 (sns-writer 용).

파일에서 '게시글 본문' 구간만 세어 글자 수, 접히기 전 첫 구간, 해시태그 수, 링크 위치를 알려 준다.
기준은 guides/sns-guide.md 를 따른다.

사용 예
  python tools/check_sns.py linkedin "output/주제/링크드인 글/linkedin.md"
  python tools/check_sns.py facebook "output/주제/페이스북 글/facebook.md"

본문 구간은 파일 안의 '<!-- POST -->' 와 '<!-- /POST -->' 사이로 표시한다.
"""
import re
import sys
from pathlib import Path

RULES = {
    "linkedin": {"hard": 3000, "body": (900, 1500), "hook": 140, "tags": (3, 5)},
    "facebook": {"hard": 5000, "body": (300, 700), "hook": 100, "tags": (0, 3)},
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in RULES:
        print("사용법: python tools/check_sns.py <linkedin|facebook> <파일>")
        sys.exit(2)
    platform, path = sys.argv[1], Path(sys.argv[2])
    rule = RULES[platform]
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*POST\s*-->(.*?)<!--\s*/POST\s*-->", raw, flags=re.S)
    if not m:
        print("[FAIL] '<!-- POST -->' ~ '<!-- /POST -->' 구간을 찾지 못했습니다")
        sys.exit(1)
    post = m.group(1).strip()
    lines = post.splitlines()
    first_block = post.split("\n\n")[0]
    tags = re.findall(r"(?<!\S)#\S+", post)
    links = re.findall(r"https?://\S+|\{\{[^}]+\}\}", post)
    total = len(post)
    lo, hi = rule["body"]

    def row(ok, name, detail):
        print(f"[{'PASS' if ok else 'WARN'}] {name}: {detail}")

    print(f"# {platform} 글 점검: {path}")
    print(f"[{'PASS' if total <= rule['hard'] else 'FAIL'}] 전체 글자 수: {total}자 (상한 {rule['hard']}자)")
    row(lo <= total <= hi, "권장 분량", f"{total}자 (권장 {lo}~{hi}자)")
    row(len(lines[0]) <= rule["hook"], "첫 줄(훅)", f"{len(lines[0])}자 (접히기 전 {rule['hook']}자 안에 핵심) — {lines[0][:50]}")
    row(len(first_block) <= rule["hook"] * 2, "첫 문단", f"{len(first_block)}자")
    tlo, thi = rule["tags"]
    row(tlo <= len(tags) <= thi, "해시태그", f"{len(tags)}개 (권장 {tlo}~{thi}개) {' '.join(tags)}")
    long_paras = [p for p in post.split("\n\n") if len(p) > 220 and not p.lstrip().startswith(("✔", "-", "•", "①", "1."))]
    row(not long_paras, "긴 문단", f"220자를 넘는 문단 {len(long_paras)}개 (모바일에서 3줄 이내로 끊기)")
    row(len(links) <= 1, "본문 링크", f"{len(links)}개 {' '.join(links)}")
    emojis = re.findall("[\U0001F300-\U0001FAFF]", post)
    row(len(emojis) <= 2, "이모지", f"{len(emojis)}개 (✔·👉 외에는 쓰지 않음)")


if __name__ == "__main__":
    main()
