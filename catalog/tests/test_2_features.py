"""문제 2 회귀 테스트 — 회원가의 지킬 기능(P1~P4).

고치기 전후 모두 통과해야 한다. 화면에 보이는 금액 · 문구로 확인하고, 맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한다.
데이터는 지킬 기능 체크리스트(notes/keep-2.md)의 정답 데이터셋이다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.
지금 틀린 장바구니의 골드 단가(C1)는 재현 테스트(test_2_problem.py)가 맡는다 — 여기서는 보지 않는다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices, set_tier


class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")  # 버릴 끝자리가 있다: 3,915 → 3,910
        make_product("버터 식빵", bread, price=5000, slug="butter-loaf")  # 버릴 끝자리가 없다: 4,500
        make_product("우유 모닝빵", bread, price=2990, slug="milk-roll")  # 2,691 → 2,690
        make_product("통밀 식빵", bread, price=2995, slug="wheat-loaf")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (상품, 수량, 정가, 줄 금액)
        for slug, quantity, price, line_total in [("walnut-campagne", 1, "4,350원", "4,350원"),
                                                  ("wheat-loaf", 3, "2,995원", "8,985원")]:
            with self.subTest(slug=slug, quantity=quantity):
                seen = screen_prices(self.client, slug, quantity=quantity, tier="basic")  # When: 일반 등급으로 다섯 화면을 따라간다
                # Then: 목록 · 상세 · 장바구니 · 주문의 단가가 모두 정가이고, 배너는 없다
                units = (seen["list"], seen["detail"], seen["cart_unit"], seen["order_unit"])
                self.assertEqual(units, (price,) * 4, f"일반 등급, 정가 {price} : 모든 화면의 단가가 정가여야 한다")
                self.assertEqual((seen["cart_line"], seen["order_total"]), (line_total, line_total),
                                 f"일반 등급, {price} × {quantity}개 : 줄 금액과 주문 금액 {line_total}")
                self.assertEqual(seen["banner"], "", "일반 등급에는 할인 배너가 없어야 한다")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (할인율 10%: 정가 × 90 ÷ 100, 10원 미만 버림)
        for slug, expected in [("walnut-campagne", "3,910원"), ("butter-loaf", "4,500원"), ("milk-roll", "2,690원")]:
            with self.subTest(slug=slug):
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")  # When: 골드 등급으로 화면을 연다
                # Then: 목록과 상세의 회원가, 주문 단가가 규칙으로 계산한 값이다
                self.assertEqual((seen["list"], seen["detail"], seen["order_unit"]), (expected,) * 3,
                                 f"골드 회원가 : 목록 · 상세 · 주문 단가가 모두 {expected}이어야 한다")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_is_unit_times_quantity(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (등급, 상품, 수량, 줄 금액)
        for tier, slug, quantity, expected in [("basic", "wheat-loaf", 3, "8,985원"), ("gold", "walnut-campagne", 2, "7,820원")]:
            with self.subTest(tier=tier, slug=slug):
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)  # When: 담고 주문한다
                # Then: 주문 금액 = 단가 × 수량. 일반 등급은 장바구니의 줄 금액 · 합계도 같다
                self.assertEqual(seen["order_total"], expected, f"{tier} 주문, {quantity}개 : 주문 금액 {expected}")
                if tier == "basic":
                    self.assertEqual((seen["cart_line"], seen["cart_total"]), (expected, expected),
                                     f"일반 등급 장바구니, 2,995원 × 3개 : 줄 금액 · 합계 {expected}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_order_total_sums_lines(self):
        # Given: 골드 등급으로 3,910원 상품 2개와 4,500원 상품 1개를 담는다
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post("/cart/add/walnut-campagne/", {"quantity": 2})
        self.client.post("/cart/add/butter-loaf/", {"quantity": 1})
        page = self.client.post("/order/", follow=True).content.decode("utf-8")  # When: 주문한다
        # Then: 주문 금액 = 3,910 × 2 + 4,500 × 1 = 12,320원
        self.assertIn('<strong id="order-total">12,320원</strong>', page,
                      "골드 주문, 3,910원 2개 + 4,500원 1개 : 주문 금액 12,320원")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (할인율 설정 10%)
        for tier, expected in [("gold", "골드 회원 10% 할인"), ("basic", "")]:
            with self.subTest(tier=tier):
                seen = screen_prices(self.client, "walnut-campagne", quantity=1, tier=tier)  # When: 그 등급으로 화면을 연다
                # Then: 골드는 실제 할인율(10%)의 배너, 일반은 배너 없음
                self.assertEqual(seen["banner"], expected, f"{tier} 등급의 헤더 배너 : 「{expected}」")
