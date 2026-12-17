# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

읽은 것: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` 「요청 1」 · `harness/CONTRACT-1.md` 「문제 기록」(재현 표)
코드는 고치지 않았다. 요청 주소 → 뷰 → 템플릿 → 모델 순서로 따라갔다.

## 1. 코드 흐름

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 요청 주소 | `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품을 `종류 순서, 이름` 순으로 고르는 쿼리셋을 만든다(아직 실행 전). `?category=`면 종류를 1번 조회한다(`:33`). 종류 메뉴 `category_nav()`(`:9-13`)는 쿼리 1번 |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품마다 한 줄을 그리며 아래 4가지 값을 읽는다 |
| 모델 | `catalog/models.py:51-72` | 그 값들은 부를 때마다 DB를 조회하는 속성(property)이다 |

## 2. 원인 — 상품 한 줄마다 쿼리 5번 (N+1)

| 템플릿 줄 | 읽는 값 | 실행되는 쿼리 | 상품당 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 종류를 외래키로 1번 조회(`select_related` 없음) | 1 |
| `product_list.html:23` | `product.ingredient_names` | `models.py:54` 재료를 이름순으로 조회 | 1 |
| `product_list.html:24` | `product.stock_total` | `models.py:62` 영업 매장 재고 합계 | 1 |
| `product_list.html:27` | `product.rating_summary` **2번**(class 조건 + 값) | `models.py:68` 숨김 뺀 리뷰 합계 · 개수 — 속성이라 부를 때마다 다시 조회 | 2 |

목록 밖의 고정 쿼리: 상품 목록 1 + 종류 메뉴 1 (+ 종류를 고르면 종류 조회 1).

측정값과 맞춰 보기(`harness/results/1/measure-repro.json`):

| 목록 | 계산 | 계산값 | 측정값 |
|---|---|---|---|
| 케이크 (20개) | 3 + 20 × 5 | 103 | 103 |
| 식빵·하드빵 (120개) | 3 + 120 × 5 | 603 | 603 |
| 전체 (600개) | 2 + 600 × 5 | 3,002 | 3,002 |

디버그 바 「쿼리 패턴별로 보기」(케이크)도 같다: 별점 40번, 종류 · 재료 · 재고 20번씩, 고정 3번.
→ 원인: **목록을 그릴 때 상품마다 종류 · 재료 · 재고 · 별점을 따로 조회한다.** 쿼리 수가 상품 수에 비례하므로 상품이 늘수록 느려진다.

## 3. 고칠 방법 두 가지

| | 방법 A — 목록 쿼리에서 한 번에 가져오고, 모델 속성이 그 값을 먼저 쓴다 | 방법 B — 뷰에서 값을 따로 계산해 상품에 붙이고, 템플릿이 그 값을 쓴다 |
|---|---|---|
| 내용 | 뷰: 종류는 `select_related`, 재료는 이름순 `Prefetch`, 재고 합계와 리뷰 합계 · 개수는 상품별 서브쿼리로 주석(annotate). 모델: 세 속성이 주석 값 · 미리 가져온 재료가 있으면 그것을 쓰고, 없으면 지금처럼 조회한다 | 뷰: 재료 · 재고 · 리뷰를 상품 id별로 한 번씩 모아 계산해 상품 객체에 붙인다. 템플릿: 새 이름의 값을 읽는다 |
| 수정 파일 | `catalog/views.py` · `catalog/models.py` (템플릿은 그대로) | `catalog/views.py` · `templates/catalog/product_list.html` |
| 고친 뒤 쿼리(계산 — 추측) | 전체 3 · 종류 선택 4 (상품 목록+주석 1, 재료 1, 종류 메뉴 1, 종류 조회 1). 상품 수와 무관 | 전체 5 · 종류 선택 6 정도. 상품 수와 무관 |
| 화면 값 | R3~R5 계산 규칙이 모델 한 곳에 남는다. 상세 화면 별점도 같은 함수 | R3~R5 계산(가나다순 3개, 영업 매장만, 숨김 제외 · 학교식 반올림)을 뷰에 **다시** 적는다 → 목록과 상세의 별점 계산이 두 곳으로 갈라진다 |
| 위험 | 재고와 리뷰를 한 쿼리에서 JOIN으로 함께 집계하면 행이 곱해져 합계가 부풀려진다 → 반드시 상품별 서브쿼리로 따로 집계한다. 상세 화면은 주석이 없으므로 「없으면 지금처럼 조회」 경로를 탄다 | 규칙 중복으로, 나중에 한쪽만 바뀌면 목록과 상세 값이 달라질 수 있다 |

## 4. 추천 — 방법 A

- 바꾸는 파일 수는 같다(2개). 화면 값을 그대로 두는 데 A가 안전하다: R3~R5 규칙이 모델 한 곳에만 있고, 목록과 상세가 같은 함수로 별점을 계산한다.
- 제약을 지킨다: 페이지를 나누지 않고(제약 1), 결과를 저장해 두지 않는다 — 요청마다 DB에서 새로 집계하므로 재고 · 리뷰 변경이 다음 요청에 바로 보인다(제약 2 · R7).
- 템플릿(`product_list.html`)은 지금 이름(`ingredient_names` · `stock_total` · `rating_summary`)을 그대로 읽으므로 고치지 않는다.

## 5. 범위

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일:
  - `templates/catalog/product_list.html` — 값 이름이 그대로라 바꿀 필요가 없다. 회원가 칸(`:14` · `:22`)은 요청 2의 범위다
  - `catalog/views.py`의 `category_nav()`와 `home()` — 이미 쿼리 1번이다. 바꾸면 홈의 종류 메뉴(`templates/catalog/home.html:13`)까지 영향이 간다
  - `catalog/shop_views.py` · `catalog/templatetags/` — 상세 · 장바구니 · 회원가(요청 2)
  - `reservations/` — 픽업 예약(요청 3)
  - 고치지 않는 파일(CLAUDE.md 「폴더」 표): `catalog/seeding.py` · `bakery/diagnostics.py` · `catalog/tests/`의 제공 도구 · `harness/`의 `.py`
- 함께 영향받는 화면: **상품 상세** — `Product.rating_summary`를 `templates/catalog/product_detail.html:21`(리뷰 머리의 별점)이 함께 쓴다. 상세 뷰(`shop_views.py:15`)는 주석을 붙이지 않으므로 「주석이 없으면 조회」 경로가 이 화면을 지킨다.
- 쓰는 곳 검색 결과(테스트 · 검증 도구 제외):
  - `ingredient_names` → `product_list.html:23`뿐
  - `stock_total` → `product_list.html:24`뿐
  - `rating_summary` → `product_list.html:27` · `product_detail.html:21`
  - `views.product_list` → `catalog/urls.py:9`뿐 (다른 화면의 링크는 주소만 가리킨다)
  - `product.category.name`은 `reservations/new.html:15`에도 있지만 다른 뷰라 영향이 없다

## 6. 영향을 받는 기능

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `catalog/views.py:product_list` | 상품 목록에 판매 중인 상품만 보이는 것 (R1) | `views.py:29` · `product_list.html:17` |
| `catalog/views.py:product_list` | 상품 목록의 나열 순서 — 종류 순서, 같은 종류는 이름순 (R2) | `views.py:29` · `product_list.html:17` |
| `catalog/views.py:product_list` | 상품 목록의 종류 칸과 상품명 링크 (R6) | `product_list.html:19-20` |
| `catalog/views.py:product_list` | 재고 · 리뷰를 바꾸면 목록에 다음 요청에 바로 보이는 것 (R7) | `views.py:27-40` (요청마다 새로 조회) |
| `catalog/models.py:Product.ingredient_names` | 상품 목록의 주요 재료 칸 — 가나다순 3개, 「외 N개」 (R3) | `product_list.html:23` |
| `catalog/models.py:Product.stock_total` | 상품 목록의 재고 칸 — 영업 매장만, 0이면 「품절」 (R4) | `product_list.html:24-25` |
| `catalog/models.py:Product.rating_summary` | 상품 목록의 별점 칸 — 숨김 제외 평균 · 리뷰 수, 「리뷰 없음」 (R5) | `product_list.html:27` |
| `catalog/models.py:Product.rating_summary` | 상품 상세의 리뷰 머리에 보이는 별점 (R5) | `product_detail.html:21` |

지킬 기능 체크리스트(`notes/keep-1.md`)에는 아직 예시 한 줄(품절)만 있다 → 위 기능들이 체크리스트에 없다. 3단계에서 ★로 더해야 한다. 특히 **상품 상세의 별점**은 목록 화면에 없는 기능이라 놓치기 쉽다.
