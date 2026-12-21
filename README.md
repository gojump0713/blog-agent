# 블로그 글 작성 자동화 시스템 (blog-agent)

주제 하나를 주면 **리서치 → 글쓰기 → 본문 이미지·대표 WebP → 최종 조립 → SNS 재가공(카드뉴스·링크드인·페이스북)**까지 Claude Code 서브 에이전트들이 나눠 처리해, 네이버 블로그에 바로 옮겨 붙일 수 있는 글과 SNS용 산출물을 만들어 주는 시스템입니다.

메인 에이전트는 오케스트레이터로서 작업을 나눠 맡기고 진행 상황만 관리합니다. 자세한 운영 규칙은 [CLAUDE.md](CLAUDE.md)에 있습니다.

---

## 처음 한 번만 하는 설정

1. **저장소 받기**: 이 저장소를 내려받아(초록색 Code 버튼 → Download ZIP, 또는 `git clone`) 압축을 풉니다.
2. **프로그램 설치**: 아래 [준비물](#준비물)의 Python 패키지, Chromium, ffmpeg을 설치합니다.
3. **폰트 넣기**: 에이투지체 OTF 다섯 개를 `webp-agent/font/`에 넣습니다. 방법은 [webp-agent/font/README.md](webp-agent/font/README.md)에 있습니다.
4. **Higgsfield 연결**: 대표 이미지(움직이는 WebP)는 Higgsfield로 장면을 만들기 때문에 Claude에 Higgsfield 커넥터(MCP)를 연결해 둡니다. **유료 크레딧을 씁니다.** 연결하지 않아도 대표 이미지 단계만 빼고 나머지는 쓸 수 있습니다.
5. **브랜드명 정하기**: [brand.json](brand.json)의 `brand_name`과 `hashtag`를 내 블로그 이름으로 바꿉니다. 바꾸지 않고 시작하면 첫 작업 때 Claude가 물어보고 채워 줍니다.
6. **(권장) 내 문체로 바꾸기**: [guides/style-guide.md](guides/style-guide.md)는 이 시스템을 만든 사람의 블로그 문체입니다. 아래 [내 것으로 바꾸기](#내-것으로-바꾸기)를 참고해 내 문체로 바꿉니다.

---

## 빠른 시작

1. 이 폴더(`blog-agent`)에서 Claude Code를 엽니다.
2. (선택) 참고자료가 있으면 `raw/[주제]/`에 넣고, 본문에 그대로 실을 사진은 `user-images/`에 넣습니다.
3. 주제를 말합니다.

   ```
   "노션과 클로드 연동의 장점"으로 블로그 글 써줘
   ```

4. 모든 단계가 끝나면 `output/[주제]/naver-paste.html`을 **Chrome으로 열어** 네이버 블로그 편집기에 복사해 붙입니다.
5. `publish-checklist.md`의 '발행 전에 직접 채울 것'을 확인하고 발행합니다.

자주 쓰는 요청 예시

| 요청 | 동작 |
|---|---|
| `"[주제]"로 블로그 글 써줘` | Step 0~5 전체 진행 |
| `… 블로그 글만 써줘` | Step 4(최종 조립)에서 멈춤 |
| `[주제] 카드뉴스만 만들어줘` | 이미 있는 `final.md`로 카드뉴스만 제작 |
| `[주제] 링크드인 글만` | 링크드인 글만 제작 |
| `raw에 자료 추가했어, 보강해줘` | researcher가 리서치를 보강하고, 이후 단계를 다시 할지 물어봄 |

---

## 작업 흐름

```
Step 0  brand.json 확인, raw/[주제]/ 폴더 준비 (메인)
   │
Step 1  researcher ─────────────► research.md
   │
Step 2  writer ─────────────────► draft.md
   │
Step 3  ┌ image-maker (본문 이미지) ─► images/body-N.png
        └ webp-maker  (대표 이미지) ─► images/thumbnail.webp      ← 동시에 진행
   │
Step 4  assembler ──────────────► final.md / final.html / naver-paste.html / publish-checklist.md
   │
Step 5  ┌ cardnews-maker ─────────► 카드뉴스/
        ├ sns-writer (링크드인) ──► 링크드인 글/linkedin.md     ← 동시에 진행
        └ sns-writer (페이스북) ──► 페이스북 글/facebook.md
```

`[주제]` 폴더명은 주제의 공백을 하이픈(-)으로 바꾸고 경로에 쓸 수 없는 문자를 뺀 이름입니다. 모든 단계에서 같은 이름을 씁니다.

---

## 서브 에이전트

정의 파일은 `.claude/agents/`에 있습니다.

| 에이전트 | 하는 일 | 주요 산출물 |
|---|---|---|
| `researcher` | `raw/[주제]/` 자료를 먼저 읽고 웹 리서치. 검색 의도·키워드 후보, 핵심 수치 표, 독자 질문, 이미지 재료 정리 | `research.md` |
| `writer` | 문체·SEO 가이드에 맞춰 본문 작성 후 `check_draft.py`로 글자 수·키워드 점검 | `draft.md` |
| `image-maker` | `[IMAGE: …]` 마커를 HTML+CSS 이미지로 만들어 PNG 캡처, 마커를 이미지 경로·캡션으로 치환 | `images/body-N.png` |
| `webp-maker` | Higgsfield로 글자 없는 미니어처 장면·5초 움직임 생성 후 브랜드명·소제목·제목 합성 | `images/thumbnail.webp` |
| `assembler` | 초안과 이미지를 묶어 최종본·미리보기·네이버 붙여넣기본·발행 체크리스트 생성 | `final.md`, `final.html`, `naver-paste.html`, `publish-checklist.md` |
| `cardnews-maker` | `final.md`를 1080×1350 카드 3장 이상으로 재가공, PNG·PDF 출력 | `카드뉴스/card-NN.png`, `카드뉴스.pdf`, `caption.md` |
| `sns-writer` | `final.md`를 링크드인 또는 페이스북 글로 재작성 (플랫폼별로 따로 호출) | `linkedin.md` / `facebook.md` |

---

## 폴더 구조

```
blog-agent/
├─ CLAUDE.md               메인 에이전트 운영 규칙 (AGENTS.md는 같은 내용의 사본)
├─ brand.json              브랜드명·브랜드 해시태그
├─ .claude/agents/         서브 에이전트 정의 7종
├─ guides/                 작성·제작 지침
│   ├─ style-guide.md        문체
│   ├─ seo-guide.md          네이버 SEO
│   ├─ image-guide.md        본문 이미지 규격
│   ├─ cover-scene-guide.md  대표 이미지 장면 밀도
│   ├─ cover-samples/        직접 모은 참고 이미지를 넣는 곳 (선택)
│   ├─ cardnews-guide.md     카드뉴스
│   ├─ sns-guide.md          링크드인·페이스북
│   └─ templates/cardnews.css
├─ tools/                  공용 스크립트 (아래 참고)
├─ webp-agent/             대표 이미지(WebP) 지침
│   ├─ guides/               작업지시서·화면설계서·장면 컨셉·Clawd 캐릭터 가이드
│   ├─ font/                 에이투지체를 직접 넣는 곳
│   └─ sample/               참고 이미지를 넣는 곳 (선택)
├─ raw/[주제]/             주제별 참고자료 (읽기 전용, 사용 방법은 raw/README.md)
├─ user-images/            본문에 실을 사용자 사진·이미지 (선택)
└─ output/[주제]/          주제별 산출물
```

`raw/`, `output/`, `user-images/`의 내용과 폰트·참고 이미지는 `.gitignore`로 제외되어 있어, 이 폴더를 다시 git에 올려도 내 자료는 올라가지 않습니다.

`output/[주제]/` 안의 산출물

| 파일 | 용도 |
|---|---|
| `research.md` | 리서치 결과 |
| `draft.md` | 본문 초안 (이미지 경로까지 치환됨) |
| `images/` | 본문 이미지 `body-N.png`, 대표 이미지 `thumbnail.webp`·`thumbnail.png`, 작업 파일 `webp/` |
| `final.md` | 검토용 최종 원고 |
| `final.html` | 네이버 본문 스타일 미리보기 |
| **`naver-paste.html`** | **네이버에 옮겨 붙이는 최종본** |
| `publish-checklist.md` | 발행 전 확인·직접 채울 항목 |
| `카드뉴스/` | `card-01.png …`, `카드뉴스.pdf`, `caption.md` |
| `링크드인 글/linkedin.md` | 링크드인 게시글 |
| `페이스북 글/facebook.md` | 페이스북 게시글 |

---

## 공용 스크립트 (`tools/`)

| 스크립트 | 용도 | 사용 예 |
|---|---|---|
| `check_draft.py` | 초안의 글자 수·키워드 횟수·상투어 점검 | `python tools/check_draft.py output/주제/draft.md --keyword "핵심 키워드"` |
| `capture.py` | HTML → PNG/PDF 캡처 (본문 이미지·카드뉴스 공용) | `python tools/capture.py --out-dir output/주제/images --selector .card --width 960 --scale 2 ...html` |
| `make_cover_webp.py` | 장면 영상/스틸에 문구를 얹어 720×720·5초 무한 반복 WebP 합성 | `python tools/make_cover_webp.py --measure --title "제목\|둘째 줄" --subtitle "소제목"` |
| `check_sns.py` | SNS 글 본문 분량·첫 구간·해시태그 수 점검 | `python tools/check_sns.py linkedin "output/주제/링크드인 글/linkedin.md"` |
| `make_naver_paste.py` | `final.md` → `naver-paste.html` 변환 (표 13px, 본문 출처 번호는 회색 11px + 출처 링크) | `python tools/make_naver_paste.py "output/주제"` |

---

## 준비물

- **Claude Code** (서브 에이전트 실행)
- **Python 3** 와 패키지
  ```powershell
  pip install playwright pillow markdown
  ```
  ```powershell
  python -m playwright install chromium
  ```
- **ffmpeg / ffprobe** (PATH에 등록, 대표 WebP 합성용)
- **에이투지체 폰트** (`webp-agent/font/`에 직접 넣음, [방법](webp-agent/font/README.md))
- **Higgsfield** 연결 (대표 이미지 장면·영상 생성, **크레딧 사용**)
- **Chrome** (`naver-paste.html`을 열어 네이버로 복사할 때)

---

## 내 것으로 바꾸기

| 바꿀 것 | 어디서 | 방법 |
|---|---|---|
| 브랜드명·해시태그 | `brand.json` | `brand_name`은 대표 이미지 왼쪽 위와 카드뉴스에, `hashtag`는 SNS 글 끝에 들어갑니다 |
| 문체 | `guides/style-guide.md` | 내가 쓴 글 2~3편을 Claude에게 주고 "이 글들의 문체를 분석해서 guides/style-guide.md를 내 문체로 다시 써줘"라고 요청합니다 |
| 표지·카드뉴스 색 | `tools/make_cover_webp.py` 위쪽의 색 값, `guides/templates/cardnews.css`의 변수 | 짙은 적갈색 `#241013`, 미색 `#FFF8EE`, 노랑 `#F3D277`이 기본입니다 |
| 표지 폰트 | `tools/make_cover_webp.py`의 `FONT_FILES`, `tools/capture.py`의 `BRAND_WEIGHTS` | 파일 이름을 바꿉니다 |
| 표지 참고 이미지 | `guides/cover-samples/`, `webp-agent/sample/` | 직접 만든 표지나 사용 허락을 받은 이미지를 넣습니다 |

---

## 지켜야 할 규칙 요약

- **메인 에이전트는 직접 리서치하거나 글을 쓰지 않습니다.** 모든 작업은 서브 에이전트에게 맡기고, 실패하면 사용자에게 알린 뒤 다시 맡깁니다.
- **`raw/`의 파일은 어떤 에이전트도 수정·이동·삭제하지 않습니다.** 본문에 실을 이미지는 `user-images/`에 둡니다.
- **본문 이미지에는 번호를 넣지 않습니다.** (01·02, ①②, STEP 1, '그림 1' 등) 각 이미지는 한 장만 봐도 이해되게 만듭니다. 사용자가 일부 이미지를 빼고 발행할 수 있기 때문입니다.
- **대표 이미지는 Higgsfield 크레딧을 씁니다.** 잔액 부족·결제 관련 질문이나 스틸 합격 기준 미달로 멈추면 메인이 정하지 않고 사용자에게 묻습니다. 캐릭터는 지정하지 않으면 '지정 없음'입니다.
- **SNS 재가공은 `final.md`만 근거로 씁니다.** 새 리서치를 하지 않으며, 실제 게시는 하지 않습니다. 블로그 주소를 알려 주지 않으면 `{{블로그_글_URL}}` 자리 표시가 남습니다.

---

## 발행 전 체크

1. `output/[주제]/naver-paste.html`을 Chrome으로 열어 전체 선택 → 복사 → 네이버 편집기에 붙여넣기 (`final.html`은 미리보기용)
2. 대표 이미지 `images/thumbnail.webp`를 대표 이미지로 지정
3. `publish-checklist.md`의 '발행 전에 직접 채울 것' 채우기
4. SNS 글·카드뉴스 캡션의 `{{블로그_글_URL}}`을 발행된 글 주소로 바꾸기
