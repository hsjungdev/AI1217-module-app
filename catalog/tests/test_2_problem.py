"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다(C1 · G1 · G2).

고치기 전에는 실패가 정상이고, 고친 뒤 통과한다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_equals_detail_price(self):
        # Given: 골드 등급, 호두 깜빠뉴(정가 4,350원) 2개 — 규칙으로 계산한 값: 단가 3,910원, 2개 7,820원
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When: 다섯 화면을 따라간다
        # Then: 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액
        self.assertEqual((seen["cart_unit"], seen["detail"], seen["cart_total"], seen["order_total"]),
                         ("3,910원", "3,910원", "7,820원", "7,820원"))

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_discount_setting(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 덮어쓴다 — 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When: 다섯 화면을 따라간다
        report = follow_report(seen)
        # Then: 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 15%를 따른다
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_single_setting_read_and_no_literals(self):
        # Given: 앱 코드(catalog의 .py, templates의 .html)
        found = source_report()  # When: 설정에 접근하는 곳과 할인 숫자 · 문구를 직접 적은 곳을 찾는다
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual((len(found["setting_reads"]), len(found["literals"])), (1, 0),
                         f"설정 참조 {len(found['setting_reads'])}곳 {found['setting_reads']} · "
                         f"하드코딩 {len(found['literals'])}곳 {found['literals']} : 설정 참조 1곳 · 하드코딩 0곳이어야 한다")
