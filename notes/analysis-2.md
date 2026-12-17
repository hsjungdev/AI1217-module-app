# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

읽은 것: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」(재현 표)
코드는 고치지 않았다. 화면마다 요청 주소 → 뷰 → 템플릿 순서로 따라갔다.

## 1. 코드 흐름 — 회원가를 계산하는 곳이 화면마다 따로 있다

| 화면 | 계산하는 곳 | 계산식 | 할인율의 출처 |
|---|---|---|---|
| 목록의 골드 회원가 칸 | `catalog/templatetags/member.py:14-18` (`product_list.html:22`가 부른다) | `정가 × (100 − 할인율) // 100`, 10원 미만 버림 | 설정 `MEMBER_DISCOUNT_RATES` (`member.py:16`) |
| 상세의 회원가 | `catalog/shop_views.py:14-20` `product_detail` (`product_detail.html:9`) | 위와 같은 식을 **한 번 더** 적었다 | 설정 (`shop_views.py:17`) |
| 장바구니 단가 · 줄 금액 · 합계 | `catalog/shop_views.py:68-73` `cart_view` (`cart.html:13-20`) | `정가 × 0.9`를 10원 단위로 **반올림**(`ROUND_HALF_UP`) | 코드에 적은 `0.9` (`shop_views.py:70`) |
| 주문 단가 · 주문 금액 | `catalog/shop_views.py:91-97` `order_create` (`order_complete.html:12-19`) | `int(정가 × 0.9) // 10 * 10` (버림) | 코드에 적은 `0.9` (`shop_views.py:92`) |
| 헤더 배너 | `templates/partials/header_extra.html:11` (`base.html:57`이 모든 화면에 끼운다) | 계산 없음 | 템플릿에 적은 글자 「10%」 |

## 2. 원인 — 계산과 할인율이 다섯 곳에 흩어져 있고, 장바구니만 반올림한다

원인 후보를 측정값(`harness/results/2/measure-repro.json`)으로 걸렀다. 호두 깜빠뉴 정가 4,350원, 골드, 2개.

| 화면 | 코드대로 계산 | 계산값 | 측정값 |
|---|---|---|---|
| 목록 · 상세 | 4,350 × 90 // 100 = 3,915 → 10원 미만 버림 | 3,910원 | 3,910원 |
| 장바구니 단가 | 4,350 × 0.9 = 3,915 → 10원 단위 반올림 | 3,920원 | 3,920원 |
| 장바구니 합계 | 3,920 × 2 | 7,840원 | 7,840원 |
| 주문 금액 | int(3,915) // 10 × 10 = 3,910, × 2 | 7,820원 | 7,820원 |
| 배너 | 템플릿의 글자 그대로 | 「골드 회원 10% 할인」 | 같음 |

할인율을 15%로 덮어썼을 때(설정 반영 화면 2/5)도 같은 원인으로 설명된다: 설정을 읽는 목록 · 상세만 3,690원이 되고, `0.9`를 적은 장바구니(3,920원) · 주문(3,910원)과 「10%」를 적은 배너는 그대로다.

→ 원인은 둘이다.
1. **끝자리 처리가 다르다**: 장바구니만 반올림한다(`shop_views.py:70`). 업무 규칙 P2는 10원 미만 버림이다. → 고객이 본 3,910원과 3,920원의 차이.
2. **할인율이 설정 한 곳에 있지 않다**: 설정을 읽는 곳이 2곳(`member.py:16` · `shop_views.py:17`), 숫자 · 문구를 직접 적은 곳이 3곳(`shop_views.py:70` · `:92` · `header_extra.html:11`)이다. → 제약 1 · 2 위반, 완료 조건 2 미달.

**지금 코드로 할인율을 15%로 바꾸려면 4곳을 고쳐야 한다**: 설정 1곳 + 장바구니 `0.9` + 주문 `0.9` + 배너 「10%」.

## 3. 고칠 방법 두 가지

| | 방법 A — 회원가 계산을 한 모듈로 모으고 모든 화면이 그것을 부른다 | 방법 B — 틀린 곳만 그 자리에서 설정을 읽게 고친다 |
|---|---|---|
| 내용 | 새 모듈 `catalog/pricing.py`에 할인율 읽기(`discount_rate`)와 회원가 계산(`member_price`: P1 · P2)을 둔다. 목록 필터 · 상세 · 장바구니 · 주문이 이 함수를 부르고, 배너는 컨텍스트 프로세서가 넘긴 할인율을 쓴다 | 장바구니 · 주문 · 배너가 각자 `settings.MEMBER_DISCOUNT_RATES`를 읽고 같은 식을 적는다 |
| 수정 파일 | `catalog/pricing.py`(새 파일) · `catalog/templatetags/member.py` · `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` | `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` |
| 고친 뒤 기대값 | 다섯 화면 3,910원 · 7,820원 · 「골드 회원 10% 할인」. 15%로 덮어쓰면 5/5 (계산 — 추측) | 금액은 같다. 15%도 5/5 (추측) |
| 설정 참조 · 하드코딩 | 설정 참조 1곳, 하드코딩 0곳 → 재현 테스트 G2 통과 | 설정 참조 4~5곳 → G2(설정 참조 1곳) 실패. 끝자리 처리 규칙도 화면 코드에 여러 번 남는다(제약 2) |
| 위험 | 파일이 5개로 많다. 컨텍스트 프로세서와 헤더는 모든 화면이 실행한다(공용) | 식이 네 곳에 남아, 한 곳만 바뀌면 다시 화면마다 금액이 갈라진다 |

## 4. 추천 — 방법 A

- 완료 조건 2(설정 한 곳만 바꾸면 다섯 화면이 따라간다)와 제약 1 · 2를 함께 채우는 방법은 A뿐이다. B는 금액은 맞추지만 「설정 한 곳에서만 읽는다」를 채우지 못한다.
- 금액 표시 형식(`won` 필터)과 템플릿 구성은 그대로 둔다(제약 4). 설정값 10%는 바꾸지 않는다(제약 3).

## 5. 범위

- 수정 파일: `catalog/pricing.py`(새 파일) · `catalog/templatetags/member.py` · `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일:
  - `bakery/settings.py` — 할인율 값은 운영팀이 바꾼다(제약 3)
  - `templates/catalog/product_list.html` · `product_detail.html` · `cart.html` · `order_complete.html` — 값 이름이 그대로라 바꿀 필요가 없다(제약 4)
  - `catalog/views.py` · `catalog/models.py` — 문제 1의 수정 파일
  - `catalog/templatetags/bakery_format.py` — 금액 표시 형식(제약 4)
  - `reservations/` — 픽업 예약(요청 3)
  - 고치지 않는 파일(CLAUDE.md 「폴더」 표): `catalog/seeding.py` · `bakery/diagnostics.py` · 제공 테스트 도구 · `harness/`의 `.py`
- 함께 영향받는 화면: **모든 화면** — `catalog/context_processors.py:member`와 `templates/partials/header_extra.html`은 `base.html:57`을 통해 홈 · 상품 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 화면에서 모두 실행된다(공용).
- 쓰는 곳 검색 결과(테스트 · 검증 도구 제외):
  - `member_price` 필터 → `product_list.html:22`뿐
  - `product_detail`의 `member_price` → `product_detail.html:9`
  - `cart_view`의 `unit_price` · `line_total` · `total` → `cart.html:13` · `:15` · `:20`
  - `order_create`가 저장한 `unit_price` · `line_total` · `total` → `order_complete.html:12` · `:14` · `:19`
  - `context_processors.member` → `bakery/settings.py:43`에 등록, 모든 템플릿(`member_tier` · `member_tier_label` · `show_member_price` · `cart_count`)
  - `header_extra.html` → `base.html:57`

## 6. 영향을 받는 기능

| 바꿀 코드 | 영향을 받는 기능 | 기능 ID | 근거 |
|---|---|---|---|
| `catalog/templatetags/member.py:member_price` | 상품 목록의 회원가 칸 — 일반은 정가, 골드는 10원 미만 버림 (P1 · P2) | F-PRICING-001 · 002 | `product_list.html:22` |
| `catalog/shop_views.py:product_detail` | 상품 상세의 회원가 (P1 · P2) | F-PRICING-001 · 002 | `product_detail.html:9` |
| `catalog/shop_views.py:cart_view` | 장바구니의 단가 · 줄 금액 · 합계 (P1 · P3 · C1) | F-PRICING-001 · 003 · 005 | `cart.html:13-20` |
| `catalog/shop_views.py:order_create` | 주문 완료 화면의 단가 · 줄 금액 · 주문 금액 (P1 · P3) | F-PRICING-001 · 003 | `order_complete.html:12-19` |
| `catalog/context_processors.py:member` | 모든 화면 헤더의 등급 선택 · 배너 할인율 (P4) | F-PRICING-004 | `bakery/settings.py:43` · `base.html:57` |
| `templates/partials/header_extra.html` | 모든 화면 헤더의 「골드 회원 N% 할인」 배너 (P4 · G1) | F-PRICING-004 · 006 | `base.html:57` |
| `catalog/pricing.py`(새 파일) | 할인율을 읽고 회원가를 계산하는 한 곳 — 다섯 화면이 함께 쓴다 (P2 · G1 · G2) | F-PRICING-002 · 006 · 007 | 위 다섯 곳이 부른다 |

지킬 기능 체크리스트(`notes/keep-2.md`)의 네 기능(F-PRICING-001~004)이 모두 영향 범위에 있다. 체크리스트에 없는 기능은 없다 — C1 · G1 · G2는 지금 틀린 기능이라 재현 테스트가 맡는다.

## 충돌 점검 — 문제 2 · 3의 수정을 함께 해도 되나 (2단계 판단)

두 추천안을 수정 파일 · 실행 경로 · 공유 자원으로 비교했다.

| 검토 항목 | 문제 2 | 문제 3 | 충돌 여부 |
|---|---|---|---|
| 수정 파일 | `catalog/` 4개(`pricing.py` 새 파일 포함) · `templates/partials/header_extra.html` | `reservations/views.py` 1개 | 없음 — 겹치는 파일이 없다 |
| 실행 경로(함께 영향받는 화면) | 금액 화면 4곳(목록 · 상세 · 장바구니 · 주문)과 모든 화면의 헤더 배너 | 픽업 예약 접수 · 예약 완료 화면 | 있음 — 헤더 배너와 컨텍스트 프로세서는 `templates/base.html:57`을 통해 예약 화면에서도 실행된다 |
| 공유 자원 | 권한 파일 · 서버 · `db.sqlite3` | 같다 | 있음 |
| 공유 문서 | 매핑(`notes/FEATURE_MAP.md`) | 같다 | 있음 — 메인 대화가 한 번에 적는다 |
| 검사 범위 | `[범위]`와 `check.py all`은 폴더 전체를 본다 | 같다 | 있음 — 동시에 고치면 서로의 변경이 범위 밖으로 나온다 |

결론: 분석 · 테스트 · 리뷰는 병렬로, **4단계 수정은 문제 2 → 문제 3 순차**로 한다. 공용 코드를 바꾸는 문제 2를 먼저 고치고, 문제 3은 그 결과(`fixed-2`) 위에서 고쳐 `--base fixed-2`로 비교한다.
