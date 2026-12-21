"""final.md를 네이버 블로그에 옮겨 붙이기 위한 naver-paste.html로 변환한다. 글 내용은 바꾸지 않는다.

사용: python tools/make_naver_paste.py "output/[주제]"
필요: pip install markdown
"""
import html
import json
import re
import sys
from pathlib import Path

import markdown

IMG = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)[ \t]*(?:\n\*(?!\*)(.+?)\*[ \t]*(?=\n|$))?", re.M)
TAGS = re.compile(r"^태그:\s*(.+)$", re.M)
PLACEHOLDER = re.compile(r"\[[^\]\n]*필요:[^\]\n]*\]|\{\{[^}\n]+\}\}")
TABLE_FONT = "13px"  # 표 글자 크기
BODY_FONT = "15px"  # 본문 글자 크기
CITE_STYLE = "color:#999999;font-size:11px"  # 본문 출처 번호([1]): 흐린 회색, 11px
CITE = re.compile(r"((?:\[\d+\])+)(?!\()")
REFS_HEAD = re.compile(r"^## 참고 출처", re.M)
REF_LINE = re.compile(r"^[-*] \[(\d+)\] .*?(https?://\S+)[ \t]*$", re.M)
URL = re.compile(r"^https?://", re.I)
BARE_URL = re.compile(r"(?<![(<\[\]\"'=])\bhttps?://[^\s<>|)\]]+")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def is_cover(src):
    """대표 이미지는 로컬 thumbnail.* 파일뿐이다. 외부 주소에 thumbnail이 들어 있어도 본문 이미지다."""
    return not URL.match(src) and Path(src).name.lower().startswith("thumbnail.")


def citation_urls(md):
    """'참고 출처' 목록의 `- [번호] … 주소` 줄에서 번호별 주소를 뽑는다."""
    m = REFS_HEAD.search(md)
    if not m:
        return {}
    return {n: u.rstrip(".,;:") for n, u in REF_LINE.findall(md[m.start():])}


def style_citations(md, unlinked=None):
    """'참고 출처' 목록 앞의 본문(표 셀 포함)에 있는 출처 번호 [1], [2][3]에 흐린 회색·11px 서식을 주고,
    번호마다 목록에 적힌 그 출처의 주소로 링크를 건다. 목록 자체의 번호는 그대로 둔다.
    목록에 주소가 없는 번호는 서식만 주고 unlinked 목록에 번호를 담는다."""
    m = REFS_HEAD.search(md)
    cut = m.start() if m else len(md)
    urls = citation_urls(md)

    def one(n):
        mark = f'<span style="{CITE_STYLE}">[{n}]</span>'
        if n not in urls:
            if unlinked is not None and n not in unlinked:
                unlinked.append(n)
            return mark
        return f'<a href="{html.escape(urls[n], quote=True)}" target="_blank" style="color:#999999">{mark}</a>'

    return CITE.sub(lambda g: "".join(one(n) for n in re.findall(r"\d+", g.group(1))), md[:cut]) + md[cut:]


def autolink(md):
    """맨 주소를 <주소>로 감싸 링크로 만든다. 끝의 문장부호는 주소에서 뺀다."""
    def f(m):
        u = m.group(0)
        tail = u[len(u.rstrip(".,;:")):]
        return f"<{u[:len(u) - len(tail)] if tail else u}>{tail}"
    return BARE_URL.sub(f, md)
STYLE = {
    "h2": "font-size:24px;font-weight:bold;color:#222",
    "h3": "font-size:19px;font-weight:bold;color:#222",
}


def to_html(md):
    out = markdown.markdown(autolink(md), extensions=["tables", "sane_lists", "nl2br", "fenced_code"])
    for tag, style in STYLE.items():
        out = re.sub(rf"<{tag}>(.*?)</{tag}>",
                     rf'<p><b><span style="{style}">\1</span></b></p>', out, flags=re.S)
    # 본문 문단과 목록 글자에 크기를 직접 준다(제목 문단은 건너뜀)
    out = re.sub(r"<p>(?!<b><span style=)(.*?)</p>",
                 rf'<p><span style="font-size:{BODY_FONT}">\1</span></p>', out, flags=re.S)
    out = re.sub(r"<li>([^<]*(?:<(?!/?(?:ul|ol|li|p)\b)[^<]*)*)",
                 lambda m: f'<li><span style="font-size:{BODY_FONT}">{m.group(1)}</span>'
                 if m.group(1).strip() else m.group(0), out)
    out = out.replace("<table>", '<table border="1" style="border-collapse:collapse;width:100%">')
    # 에디터가 셀 스타일을 무시해도 크기가 남도록 셀 안 글자에도 크기를 준다
    out = re.sub(r"<(th|td)\b[^>]*>(.*?)</\1>",
                 rf'<\1 style="border:1px solid #ccc;padding:8px;font-size:{TABLE_FONT}">'
                 rf'<span style="font-size:{TABLE_FONT}">\2</span></\1>', out, flags=re.S)
    out = re.sub(r"<th ([^>]*)padding:8px", r"<th \1padding:8px;background:#f3f4f6", out)
    # 네이버 에디터는 문단 간격이 없어 블록 사이에 빈 줄을 넣는다
    return re.sub(r"(</(?:p|ul|ol|table|blockquote|pre)>)\n(?=<(?:p|ul|ol|table|blockquote|pre)\b)",
                  r"\1\n<p>&nbsp;</p>\n", out)


def checklist(path):
    if not path.exists():
        return []
    m = re.search(r"^## 발행 전에 직접 채울 것.*?\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.S | re.M)
    if not m:
        return []
    items = [re.sub(r"^\s*-\s*(?:\[[ xX]\]\s*)?", "", x).strip()
             for x in m.group(1).splitlines() if re.match(r"\s*-\s", x)]
    return [x for x in items if x and x != "없음"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    src = root / "final.md"
    if not src.exists():
        sys.exit(f"final.md가 없습니다: {src}")
    text = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    m = re.search(r"^# (.+)$", text, re.M)
    if not m:
        sys.exit("제목(# )을 찾지 못했습니다.")
    title = m.group(1).strip()
    text = text[:m.start()] + text[m.end():]
    t = TAGS.search(text)
    tags = t.group(1).strip() if t else ""
    if t:
        text = text[:t.start()] + text[t.end():]
    text = re.sub(r"\n---\s*\Z", "\n", text.rstrip())
    unlinked = []
    text = style_citations(text, unlinked)

    steps, pos, missing = [], 0, []

    def add_text(chunk):
        if chunk.strip():
            steps.append({"kind": "text", "html": to_html(chunk.strip()),
                          "todo": PLACEHOLDER.findall(chunk)})

    for im in IMG.finditer(text):
        add_text(text[pos:im.start()])
        rel = im.group(2)
        if not URL.match(rel) and not (root / rel).exists():
            missing.append(rel)
        steps.append({"kind": "image", "src": rel, "alt": im.group(1), "caption": MD_LINK.sub(r"\1, \2", im.group(3) or "")})
        pos = im.end()
    add_text(text[pos:])

    def esc(s):
        return html.escape(s, quote=True)

    def btn(label, value, cls=""):
        return f'<button class="copy {cls}" data-text="{esc(value)}">{label}</button>'

    cards, n_text, n_img = [], 0, 0
    for i, s in enumerate(steps):
        if s["kind"] == "text":
            n_text += 1
            warn = "".join(f'<p class="warn">붙여 넣은 뒤 채울 자리: {esc(x)}</p>' for x in s["todo"])
            head, body = f"본문 {n_text}", (
                f'<button class="copy main rich">본문 {n_text} 복사</button>{warn}'
                f'<div class="preview">{s["html"]}</div>')
        else:
            cover = is_cover(s["src"])
            external = bool(URL.match(s["src"]))
            n_img += 0 if cover else 1
            head = "대표 이미지 (업로드 후 [대표] 지정)" if cover else f"이미지 {n_img}"
            label = "이미지 주소 복사" if external else "파일 경로 복사"
            buttons = f'<button class="copy path" data-src="{esc(s["src"])}">{label}</button>'
            if s["caption"]:
                buttons += btn("캡션 복사", s["caption"])
            buttons += btn("대체 텍스트 복사", s["alt"])
            note = '<p class="cap">움직임이 유지되지 않으면 images/thumbnail.png를 올립니다.</p>' if cover else ""
            if external:
                note = '<p class="cap">외부 이미지입니다. 사진 추가 창의 파일 이름 칸에 주소를 붙여 넣거나, 내려받아 올립니다.</p>'
            body = (f'{buttons}<p class="file">{esc(Path(s["src"]).name)}</p>'
                    f'<img src="{esc(s["src"])}" alt="{esc(s["alt"])}">'
                    f'<p class="cap">{esc(s["caption"])}</p>{note}')
        cards.append(f'<section class="card {s["kind"]}"><label class="head"><input type="checkbox" data-k="s{i}"> '
                     f'<span>{head}</span></label>{body}</section>')

    todo = checklist(root / "publish-checklist.md")
    todo_html = "".join(f'<li><label><input type="checkbox" data-k="t{i}"> {esc(x.replace("`", ""))}</label></li>'
                        for i, x in enumerate(todo)) or "<li>없음</li>"
    page = (TEMPLATE.replace("@@CARDS@@", "\n".join(cards)).replace("@@TODO@@", todo_html)
            .replace("@@TITLE_BTN@@", btn("제목 복사", title, "main"))
            .replace("@@TAG_BTN@@", btn("태그 복사", tags, "main") if tags else "")
            .replace("@@TAGS@@", esc(tags)).replace("@@TITLE@@", esc(title)))
    out = root / "naver-paste.html"
    out.write_text(page, encoding="utf-8")
    print(json.dumps({"ok": not missing, "out": str(out), "text_blocks": n_text, "images": n_img,
                      "has_cover": any(is_cover(s.get("src", "")) for s in steps),
                      "todo": len(todo), "missing_images": missing,
                      "cites_without_url": unlinked}, ensure_ascii=False, indent=2))
    sys.exit(1 if missing else 0)


TEMPLATE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>네이버 붙여넣기 — @@TITLE@@</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f2;color:#222;font:16px/1.75 "맑은 고딕",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:820px;margin:0 auto;padding:16px}
.bar{position:sticky;top:0;z-index:2;background:#14532d;color:#fff;padding:10px 16px;display:flex;gap:12px;justify-content:space-between}
.card{background:#fff;border:1px solid #d9dfdb;border-radius:10px;padding:18px;margin:0 0 16px}
.card.image{border-left:5px solid #d97706}.card.text{border-left:5px solid #15803d}.card.done>:not(.head){display:none}
.head{display:block;font-weight:700;cursor:pointer;margin-bottom:8px}.card.done .head{color:#777;margin:0}
button{font:inherit;font-size:15px;padding:7px 14px;margin:0 6px 8px 0;border:1px solid #15803d;border-radius:7px;background:#fff;color:#14532d;cursor:pointer}
button.main{background:#15803d;color:#fff}button:focus-visible,input:focus-visible{outline:3px solid #d97706}
.preview{font-size:15px;max-height:340px;overflow:auto;border:1px solid #e5e7eb;padding:14px;border-radius:7px}.preview p{margin:0}
.card img{display:block;max-width:100%;max-height:340px;border:1px solid #e5e7eb}
.file{font-family:Consolas,monospace;margin:2px 0}.cap{color:#555;font-size:15px;margin:6px 0 0}
.warn{background:#fef3c7;padding:8px 12px;margin:0 0 8px;border-radius:6px}li{margin:6px 0}h2{font-size:18px;margin:0 0 8px}
</style></head><body>
<div class="bar"><span id="prog" aria-live="polite"></span><span id="msg" role="status"></span></div>
<main>
<section class="card"><h2>사용 순서</h2><ol><li>제목을 복사해 네이버 글쓰기 제목 칸에 붙여 넣습니다.</li><li>아래 카드를 위에서부터 차례로 옮깁니다. 본문은 복사해 붙여 넣고, 이미지는 사진 추가 창의 파일 이름 칸에 경로를 붙여 넣습니다.</li><li>옮긴 카드는 체크합니다. 체크하면 접힙니다.</li><li>마지막에 태그와 발행 전 확인 항목을 처리합니다.</li></ol></section>
<section class="card"><label class="head"><input type="checkbox" data-k="title"> <span>제목</span></label>@@TITLE_BTN@@<p class="cap">@@TITLE@@</p></section>
@@CARDS@@
<section class="card"><label class="head"><input type="checkbox" data-k="tags"> <span>태그</span></label>@@TAG_BTN@@<p class="cap">@@TAGS@@</p></section>
<section class="card"><h2>발행 전에 확인할 것</h2><ul>@@TODO@@</ul></section>
</main>
<script>
(function(){
var msg=document.getElementById('msg'),key='naver-paste:'+location.pathname,state={};
try{state=JSON.parse(localStorage.getItem(key))||{}}catch(e){}
function plain(el){
  var c=el.cloneNode(true);
  c.querySelectorAll('table,thead,tbody,tr').forEach(function(x){Array.from(x.childNodes).forEach(function(n){if(n.nodeType===3&&!n.data.trim())n.remove()})});
  c.querySelectorAll('br').forEach(function(b){b.replaceWith('\n')});
  c.querySelectorAll('th,td').forEach(function(x){if(x.nextElementSibling)x.append('\t')});
  c.querySelectorAll('p,li,tr').forEach(function(x){x.append('\n')});
  return c.textContent.replace(/ /g,'').replace(/\n{3,}/g,'\n\n').trim();
}
function copy(text,rich){
  function h(e){e.preventDefault();e.stopImmediatePropagation();e.clipboardData.setData('text/plain',text);if(rich)e.clipboardData.setData('text/html',rich);}
  document.addEventListener('copy',h,true);
  var ok=false;try{ok=document.execCommand('copy')}catch(e){}
  document.removeEventListener('copy',h,true);
  msg.textContent=ok?'복사했습니다':'복사 실패: 미리보기를 직접 선택해 복사하세요';
}
function localPath(src){
  var u=new URL(src,location.href);
  if(u.protocol!=='file:')return src;
  var p=decodeURIComponent(u.pathname);
  return /^\/[A-Za-z]:/.test(p)?p.slice(1).replace(/\//g,'\\'):p;
}
document.querySelectorAll('button.copy').forEach(function(b){b.addEventListener('click',function(){
  if(b.classList.contains('rich')){var p=b.closest('.card').querySelector('.preview');copy(plain(p),p.innerHTML)}
  else if(b.classList.contains('path'))copy(localPath(b.dataset.src));
  else copy(b.dataset.text);
})});
var boxes=document.querySelectorAll('input[data-k]');
function refresh(){var n=0;boxes.forEach(function(x){if(x.checked)n++;if(x.closest('.head'))x.closest('.card').classList.toggle('done',x.checked)});document.getElementById('prog').textContent='진행 '+n+' / '+boxes.length}
boxes.forEach(function(x){x.checked=!!state[x.dataset.k];x.addEventListener('change',function(){state[x.dataset.k]=x.checked;try{localStorage.setItem(key,JSON.stringify(state))}catch(e){}refresh()})});
refresh();
})();
</script></body></html>
"""

if __name__ == "__main__":
    main()
