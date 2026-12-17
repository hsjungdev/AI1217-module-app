"""문제 1 회귀 테스트 — 상품 목록의 지킬 기능(R1~R7).

고치기 전후 모두 통과해야 한다. 화면에 보이는 글자로 확인하고, 맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한다.
데이터는 지킬 기능 체크리스트(notes/keep-1.md)의 정답 데이터셋이다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


class ProductListFeatureTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)
        self.bread = make_category("식빵", "bread", display_order=2)
        self.open1 = make_store("본점")
        self.open2 = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def rows(self, url="/products/"):
        return read_rows(self.client.get(url).content)

    def row(self, name):
        return by_name(self.rows())[name]

    def detail_rating(self, product):
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        return " ".join(DETAIL_RATING.search(html).group(1).split())

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        for i in range(5):
            make_product(f"판매 상품 {i}", self.cake)
        make_product("판매 중지 상품", self.cake, is_active=False)
        shown = names(self.rows())
        self.assertEqual(len(shown), 5, f"판매 중 5개 + 판매 중지 1개 → 목록 {len(shown)}줄 : 5줄이어야 한다")
        self.assertNotIn("판매 중지 상품", shown, "판매 중지 상품이 목록에 보인다")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_ordered_by_category_then_name(self):
        make_product("우유 식빵", self.bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "우유 식빵"],
                         "종류 순서(케이크 → 식빵), 같은 종류 안에서는 상품명 가나다순이어야 한다")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_are_all_shown(self):
        make_product("재료 3개", self.cake, ingredients=["버터", "밀가루", "달걀"])
        self.assertEqual(self.row("재료 3개")["ingredients"], "달걀, 밀가루, 버터",
                         "재료 3개 → 3개 모두, 「외 0개」 없이 보여야 한다")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_show_three_and_one_more(self):
        make_product("재료 4개", self.cake, ingredients=["설탕", "버터", "밀가루", "달걀"])
        self.assertEqual(self.row("재료 4개")["ingredients"], "달걀, 밀가루, 버터 외 1개",
                         "재료 4개 → 가나다순 3개 + 「외 1개」")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_are_sorted_by_name(self):
        make_product("재료 5개", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(self.row("재료 5개")["ingredients"], "달걀, 밀가루, 버터 외 2개",
                         "넣은 순서와 달라도 가나다순 3개 + 「외 2개」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_open_stores_only(self):
        # 리뷰를 함께 넣는다: 재고와 리뷰를 한 쿼리로 묶어 집계하면 합계가 리뷰 수만큼 부풀려진다
        make_product("영업 3·4 휴업 10", self.cake,
                     stocks=[(self.open1, 3), (self.open2, 4), (self.closed, 10)], reviews=[4, 5, 3])
        self.assertEqual(self.row("영업 3·4 휴업 10")["stock"], "7개",
                         "영업 매장 3개 + 4개 + 휴업 매장 10개 → 3 + 4 = 7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sold_out_when_no_open_store_stock(self):
        make_product("휴업 매장에만 5", self.cake, stocks=[(self.closed, 5)])
        make_product("영업 매장 0", self.cake, stocks=[(self.open1, 0)])
        make_product("영업 매장 1", self.cake, stocks=[(self.open1, 1)])
        rows = by_name(self.rows())
        self.assertEqual(rows["휴업 매장에만 5"]["stock"], "품절", "휴업 매장에만 재고 5개 → 「품절」")
        self.assertEqual(rows["영업 매장 0"]["stock"], "품절", "영업 매장 재고 0개 → 「품절」")
        self.assertEqual(rows["영업 매장 1"]["stock"], "1개", "영업 매장 재고 1개 → 「1개」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_and_rounds_half_up(self):
        # 재고 2행을 함께 넣는다: 리뷰와 재고를 한 쿼리로 묶어 집계하면 리뷰 수가 재고 행 수만큼 부풀려진다
        make_product("리뷰 4·4·5·4 숨김 1", self.cake,
                     stocks=[(self.open1, 3), (self.open2, 4)], reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.row("리뷰 4·4·5·4 숨김 1")["rating"], "4.3 (4)",
                         "보이는 리뷰 (4 + 4 + 5 + 4) ÷ 4 = 4.25 → 「4.3 (4)」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_visible_review_shows_none(self):
        make_product("리뷰 0개", self.cake)
        make_product("숨김 리뷰만", self.cake, reviews=[(5, True)])
        make_product("리뷰 1개", self.cake, reviews=[5])
        rows = by_name(self.rows())
        self.assertEqual(rows["리뷰 0개"]["rating"], "리뷰 없음", "리뷰 0개 → 「리뷰 없음」")
        self.assertEqual(rows["숨김 리뷰만"]["rating"], "리뷰 없음", "숨김 리뷰만 1개 → 「리뷰 없음」")
        self.assertEqual(rows["리뷰 1개"]["rating"], "5.0 (1)", "리뷰 1개(5점) → 「5.0 (1)」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (상품 상세의 별점도 목록과 같게 보인다)
    def test_r5_detail_page_shows_same_rating(self):
        rated = make_product("상세 별점", self.cake, reviews=[4, 4, 5, 4, (1, True)])
        unrated = make_product("상세 리뷰 없음", self.cake)
        self.assertEqual(self.detail_rating(rated), "4.3 (4)", "상품 상세의 별점 : 목록과 같은 「4.3 (4)」")
        self.assertEqual(self.detail_rating(unrated), "리뷰 없음", "리뷰가 없는 상품의 상세 → 「리뷰 없음」")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail_page(self):
        make_product("링크 상품", self.cake, slug="cake-001")
        self.assertEqual(self.row("링크 상품")["href"], "/products/cake-001/",
                         "slug cake-001 → 링크 /products/cake-001/")
        self.assertEqual(self.client.get("/products/cake-001/").status_code, 200, "상세 화면이 열려야 한다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        product = make_product("재고 변경", self.cake, stocks=[(self.open1, 3), (self.open2, 4)])
        self.assertEqual(self.row("재고 변경")["stock"], "7개", "바꾸기 전 3 + 4 = 7개")
        Stock.objects.filter(product=product, store=self.open1).update(quantity=8)
        self.assertEqual(self.row("재고 변경")["stock"], "12개", "본점 재고 3 → 8개로 바꾼 뒤 다시 열기 → 8 + 4 = 12개")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_new_review_shows_on_next_request(self):
        product = make_product("리뷰 추가", self.cake)
        self.assertEqual(self.row("리뷰 추가")["rating"], "리뷰 없음", "리뷰를 더하기 전 → 「리뷰 없음」")
        Review.objects.create(product=product, rating=5)
        self.assertEqual(self.row("리뷰 추가")["rating"], "5.0 (1)", "5점 리뷰를 더한 뒤 다시 열기 → 「5.0 (1)」")
