"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약이 들어온다(C1 · C2).

고치기 전에는 실패가 정상이고, 고친 뒤 통과한다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
PRODUCT = "walnut-campagne"
DONE = "예약 완료"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug=PRODUCT)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def check_rows(self, rows):
        """행마다 예약을 보내고, 결과 문구와 저장된 수(받으면 1건씩 늘고 거절이면 그대로)를 확인한다."""
        for quantity, pickup_date, pickup_time, expected in rows:
            with self.subTest(quantity=quantity, pickup=f"{pickup_date} {pickup_time}"):
                before = saved_counts()
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, PRODUCT, quantity, pickup_date, pickup_time)  # When: 화면에서 예약한다
                # Then: 화면의 결과 문구와 저장된 예약 · 알림 수
                shown = DONE if result["ok"] else result["message"]
                self.assertEqual(shown, expected,
                                 f"{pickup_date} {pickup_time} {quantity}개: 규칙 「{expected}」 / 화면 「{result['message']}」")
                added = 1 if expected == DONE else 0
                self.assertEqual(saved_counts(), {"reservations": before["reservations"] + added,
                                                  "notifications": before["notifications"] + added},
                                 f"{pickup_date} {pickup_time} {quantity}개: 받으면 예약 1건 · 알림 1건, 거절이면 저장 0건")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_open_weekday_accepted(self):
        # Given: 본점은 월요일 휴무 — 월요일(12-07)과 휴무가 아닌 일요일(12-06)
        self.check_rows([(2, "2026-12-07", "11:00", MSG_CLOSED), (2, "2026-12-06", "11:00", DONE)])

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        # Given: 한도 12개, 12-02 11:00에 10개가 이미 있고 12-03 11:00에도 10개가 있다(다른 날은 세지 않는다)
        for pickup in ("2026-12-02 11:00", "2026-12-03 11:00"):
            Reservation.objects.create(store=self.store, product=self.product, quantity=10,
                                       pickup_at=at(pickup), created_at=at(NOW))
        # 같은 날 12:00에 3개(10 + 3 > 12)는 남은 수량 안내로 거절, 2개(10 + 2 = 12)는 받는다
        self.check_rows([(3, "2026-12-02", "12:00", MSG_OVER), (2, "2026-12-02", "12:00", DONE)])
