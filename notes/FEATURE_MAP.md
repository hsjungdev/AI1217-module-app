# 기능–코드–테스트 매핑

한 행 = 기능 하나. 파일을 고쳤을 때 그 영향 범위의 테스트만 골라 돌리는 근거다(CLAUDE.md 「공통 규칙」의 선별 규칙 · 매핑 유지 규칙).

- 읽는 법: 바뀐 파일을 「코드」 칸에서 찾는다 → 그 행의 「테스트」 칸에 있는 테스트를 먼저 돌린다 → 끝에 `check.py all`.
- 「공용」 = 모든 화면이 실행하는 코드다. 공용 코드가 바뀌거나 바뀐 파일이 이 표에 없으면 전부 돌린다.
- 테스트 칸의 한 항목은 `테스트 ID → 테스트 이름`이고, 여러 개면 ` · `로 잇는다. ID 규칙은 CLAUDE.md 「이름 규칙」에 있다.
- 이 표는 ID 검사 테스트(`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`)가 읽는다. 칸의 순서와 ID 형식을 바꾸지 않는다. 테스트 칸이 빈 행은 검사가 건너뛴다.

## 선별 실행 라벨

| 코드가 있는 곳 | 먼저 돌릴 테스트 라벨 |
|---|---|
| `catalog/views.py` · `catalog/models.py` · `templates/catalog/product_list.html` | `catalog.tests.test_1_features` `catalog.tests.test_1_problem` |
| `catalog/pricing.py` · `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/catalog/`의 상세 · 장바구니 · 주문 화면 | `catalog.tests.test_2_features` `catalog.tests.test_2_problem` (+ 상세 화면을 여는 `catalog.tests.test_1_features`) |
| `reservations/views.py` | `reservations.tests.test_3_features` `reservations.tests.test_3_problem` |
| `catalog/context_processors.py` · `templates/partials/header_extra.html` · `templates/base.html` (공용) | 전부 — `check.py all` |

## 매핑

| 기능 ID | 기능 | 코드 (파일:함수) | 테스트 (ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_are_listed | 문제 1 · R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_ordered_by_category_then_name | 문제 1 · R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/models.py:ProductQuerySet.with_list_values | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_are_all_shown · T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_show_three_and_one_more · T-CATALOG-003-FUNC-003 → test_r3_ingredients_are_sorted_by_name | 문제 1 · R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/models.py:ProductQuerySet.with_list_values | T-CATALOG-004-FUNC-001 → test_r4_stock_sums_open_stores_only · T-CATALOG-004-FUNC-002 → test_r4_sold_out_when_no_open_store_stock | 문제 1 · R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다(목록 · 상품 상세) | catalog/models.py:Product.rating_summary · catalog/models.py:ProductQuerySet.with_list_values · catalog/shop_views.py:product_detail | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden_and_rounds_half_up · T-CATALOG-005-FUNC-002 → test_r5_no_visible_review_shows_none · T-CATALOG-005-FUNC-003 → test_r5_detail_page_shows_same_rating | 문제 1 · R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | catalog/views.py:product_list · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail_page | 문제 1 · R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list | T-CATALOG-007-FUNC-001 → test_r7_stock_change_shows_on_next_request · T-CATALOG-007-FUNC-002 → test_r7_new_review_shows_on_next_request | 문제 1 · R7 |
| F-CATALOG-008 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:ProductQuerySet.with_list_values | T-CATALOG-008-REG-001 → test_g1_query_count_does_not_grow_with_products | 문제 1 · G1 |
| F-COMMON-001 | 홈 · 상품 목록 · 상품 상세 화면이 열린다 | catalog/views.py:home · catalog/views.py:product_list · catalog/shop_views.py:product_detail · templates/base.html (공용) | T-COMMON-001-FUNC-001 → test_pages_open | 공통 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_price · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price | 문제 2 · P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_10won | 문제 2 · P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/pricing.py:member_price · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-003-FUNC-001 → test_p3_line_total_is_unit_times_quantity · T-PRICING-003-FUNC-002 → test_p3_order_total_sums_lines | 문제 2 · P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/pricing.py:discount_rate · templates/partials/header_extra.html (공용) · catalog/context_processors.py:member (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | 문제 2 · P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/pricing.py:member_price · catalog/shop_views.py:cart_view · catalog/shop_views.py:product_detail | T-PRICING-005-REG-001 → test_c1_cart_unit_price_equals_detail_price | 문제 2 · C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/pricing.py:member_price · catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_all_screens_follow_discount_setting | 문제 2 · G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/pricing.py:discount_rate(설정을 읽는 한 곳) · catalog/templatetags/member.py · catalog/shop_views.py · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_single_setting_read_and_no_literals | 문제 2 · G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saves_one_and_notifies | 문제 3 · OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_opening_hours | 문제 3 · RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_later | 문제 3 · RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_within_seven_days | 문제 3 · RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | 문제 3 · RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit | 문제 3 · RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_first_broken_rule_message_only | 문제 3 · PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_open_weekday_accepted | 문제 3 · C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | 문제 3 · C2 |
