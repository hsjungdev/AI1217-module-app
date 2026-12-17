"""문제 3 ID 검사 — 매핑(notes/FEATURE_MAP.md)과 문제 3 테스트 주석의 기능 ID · 테스트 ID가 맞는지 본다."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class Problem3IdTest(IdChecks, SimpleTestCase):
    problem = 3
    test_files = ["reservations/tests/test_3_features.py", "reservations/tests/test_3_problem.py"]
