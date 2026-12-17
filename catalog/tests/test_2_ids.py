"""문제 2 ID 검사 — 매핑(notes/FEATURE_MAP.md)과 문제 2 테스트 주석의 기능 ID · 테스트 ID가 맞는지 본다."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class Problem2IdTest(IdChecks, SimpleTestCase):
    problem = 2
    test_files = ["catalog/tests/test_2_features.py", "catalog/tests/test_2_problem.py"]
