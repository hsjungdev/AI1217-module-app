"""문제 3 회귀 테스트 — 픽업 예약의 지킬 기능(OK · RP2~RP6 · PRIO).

고치기 전후 모두 통과해야 한다. 화면의 결과 문구와 저장된 수로 확인하고, 맞다고 볼 결과는 업무 규칙(docs/rules-3.md)으로 정한다.
데이터는 지킬 기능 체크리스트(notes/keep-3.md)의 정답 데이터셋이다. 형식은 CLAUDE.md 「테스트 표준」을 따른다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00. 픽업 날짜는 화~토요일로 잡는다
(월요일 · 일요일은 이번에 고칠 휴무 요일 판단이 걸려 있어 재현 테스트가 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
PRODUCT = "walnut-campagne"
DONE = "예약 완료"
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug=PRODUCT)

    def check_rows(self, rows):
        """정답 데이터셋의 행마다 예약을 보내고, 결과 문구와 저장된 수(받으면 1건씩 늘고 거절이면 그대로)를 확인한다."""
        for quantity, pickup_date, pickup_time, expected in rows:
            with self.subTest(quantity=quantity, pickup=f"{pickup_date} {pickup_time}"):
                before = saved_counts()
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, PRODUCT, quantity, pickup_date, pickup_time)  # When: 화면에서 예약한다
                # Then: 화면의 결과 문구와 저장된 예약 · 알림 수
                added = 1 if expected == DONE else 0
                if expected == DONE:
                    self.assertTrue(result["ok"], f"{pickup_date} {pickup_time} {quantity}개: 규칙 「예약 완료」 / 화면 「{result['message']}」")
                else:
                    self.assertEqual(result["message"], expected,
                                     f"{pickup_date} {pickup_time} {quantity}개: 규칙 「{expected}」 / 화면 「{result['message']}」")
                self.assertEqual(saved_counts(), {"reservations": before["reservations"] + added,
                                                  "notifications": before["notifications"] + added},
                                 f"{pickup_date} {pickup_time} {quantity}개: 받으면 예약 1건 · 알림 1건, 거절이면 저장 0건")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saves_one_and_notifies(self):
        # Given: 수요일 11:00, 2개 — 모든 규칙을 지킨다
        with frozen_now(NOW):
            result = reserve(self.client, self.store, PRODUCT, 2, "2026-12-02", "11:00")  # When: 화면에서 예약한다
        # Then: 「예약 완료: 확인 번호 …」가 보이고 예약 1건 · 알림 1건이 저장된다
        self.assertTrue(result["message"].startswith("예약 완료: 확인 번호 P"), f"수요일 11:00 2개: 화면 「{result['message']}」")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1}, "받으면 예약 1건 · 알림 1건을 저장한다")

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_opening_hours(self):
        # Given: 본점 08:00~20:00 — 받는 시각(08:00 · 19:30)과 한 칸 넘은 시각(07:59 · 19:31)
        self.check_rows([(2, "2026-12-02", "19:30", DONE), (2, "2026-12-02", "19:31", MSG_HOURS),
                         (2, "2026-12-02", "08:00", DONE), (2, "2026-12-02", "07:59", MSG_HOURS)])

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_later(self):
        # Given: 지금이 14:00 — 정확히 2시간 뒤(16:00)와 그 1분 전(15:59)
        self.check_rows([(2, "2026-12-01", "16:00", DONE), (2, "2026-12-01", "15:59", MSG_LEAD)])

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_within_seven_days(self):
        # Given: 오늘이 12-01 — 7일째(12-08 화)와 8일째(12-09 수)
        self.check_rows([(2, "2026-12-08", "11:00", DONE), (2, "2026-12-09", "11:00", MSG_DAYS)])

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given: 받는 수량(1개 · 10개)과 한 칸 넘은 수량(0개 · 11개)
        self.check_rows([(1, "2026-12-02", "11:00", DONE), (10, "2026-12-03", "11:00", DONE),
                         (0, "2026-12-02", "11:00", MSG_QUANTITY), (11, "2026-12-02", "11:00", MSG_QUANTITY)])

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit(self):
        # Given: 본점 · 호두 깜빠뉴 하루 한도 12개, 12-02 11:00에 10개가 이미 있다
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        Reservation.objects.create(store=self.store, product=self.product, quantity=10,
                                   pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
        # 같은 시각에 3개(10 + 3 > 12)는 남은 수량 안내로 거절, 2개(10 + 2 = 12)는 한도를 딱 채워 받는다
        self.check_rows([(3, "2026-12-02", "11:00", MSG_OVER), (2, "2026-12-02", "11:00", DONE)])

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_first_broken_rule_message_only(self):
        # Given: 수량 → 날짜 범위 → 영업시간 → 2시간 순서의 규칙을 여럿 함께 어긴 예약
        self.check_rows([(11, "2026-12-09", "07:59", MSG_QUANTITY),  # 수량 + 8일째 + 영업시간 밖 → 수량 안내
                         (2, "2026-12-09", "07:59", MSG_DAYS),  # 8일째 + 영업시간 밖 → 날짜 범위 안내
                         (2, "2026-12-01", "07:59", MSG_HOURS)])  # 영업시간 밖 + 2시간 전 → 영업시간 안내
