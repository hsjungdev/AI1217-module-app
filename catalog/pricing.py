"""회원가 계산 — 할인율을 읽고 회원가를 정하는 한 곳(업무 규칙 P1 · P2, 제약 1 · 2).

상품 목록 · 상품 상세 · 장바구니 · 주문 · 헤더 배너가 모두 이 모듈의 함수를 쓴다.
할인율은 운영 설정 MEMBER_DISCOUNT_RATES에서만 읽으므로, 설정 한 줄을 바꾸면 모든 화면이 따라간다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 설정에 없는 등급은 할인하지 않는다."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다: 정가 × (100 − 할인율) ÷ 100, 10원 미만 버림.

    할인율이 0인 등급(일반)은 정가 그대로다(P1).
    """
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
