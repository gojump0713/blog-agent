# font — 에이투지체를 넣는 폴더

대표 이미지(WebP)와 카드뉴스의 글자는 **에이투지체**로 얹습니다. 폰트 파일은 이 저장소에 들어 있지 않으므로 직접 내려받아 이 폴더에 넣습니다.

## 넣는 방법

1. 눈누의 에이투지체 페이지에서 OTF 파일을 내려받습니다: <https://noonnu.cc/font_page/1778>
2. 사용 범위는 내려받는 곳의 라이선스 안내를 확인합니다.
3. 아래 다섯 파일을 이 폴더(`webp-agent/font/`)에 넣습니다. 파일 이름이 다르면 아래 이름으로 바꿉니다.

| 파일 이름 | 굵기 | 쓰는 곳 |
|---|---|---|
| `에이투지체-4Regular.otf` | 400 | 카드뉴스 |
| `에이투지체-5Medium.otf` | 500 | 대표 이미지 소제목, 카드뉴스 |
| `에이투지체-6SemiBold.otf` | 600 | 대표 이미지 브랜드명, 카드뉴스 |
| `에이투지체-7Bold.otf` | 700 | 카드뉴스 |
| `에이투지체-8ExtraBold.otf` | 800 | 대표 이미지 제목, 카드뉴스 |

## 확인

프로젝트 폴더에서 아래 명령을 실행해 `"ok": true`가 나오면 준비가 끝난 것입니다.

```powershell
python tools/make_cover_webp.py --measure --title "스마트폰 사진,|앨범 3개로 정리하는 법" --subtitle "가족·영수증·스크린샷으로 나누기"
```

다른 폰트를 쓰려면 `tools/make_cover_webp.py`의 `FONT_FILES`와 `tools/capture.py`의 `BRAND_WEIGHTS`에 적힌 파일 이름을 바꿉니다.
