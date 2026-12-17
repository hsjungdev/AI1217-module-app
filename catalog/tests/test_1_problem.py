"""문제 1 재현 테스트 — 상품 목록이 점점 느려진다(G1).

고치기 전에는 실패가 정상이고, 고친 뒤 통과한다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8  # 검증 기준 G1의 통과 조건


class ProductListProblemTest(TestCase):
    def count_queries(self, url="/products/"):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        few = self.count_queries()
        make_products(20, category, stores)
        many = self.count_queries()
        self.assertTrue(
            few == many and many <= MAX_QUERIES,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가) : "
            f"쿼리 수가 같고 {MAX_QUERIES}개 이하여야 한다",
        )
