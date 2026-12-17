# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

읽은 것: `docs/request-3.md` · `docs/rules-3.md` · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「문제 기록」(재현 표)
코드는 고치지 않았다. 요청 주소 → 뷰 → 모델 순서로 따라갔다.

## 1. 코드 흐름

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 요청 주소 | `/reservations/new/` → `reservations/views.py:18` `reservation_new` | 입력 해석 → 규칙 판단 → 저장과 알림을 한 함수가 한다 |
| 규칙 판단 | `reservations/views.py:47-70` | 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6) 순서로 확인한다. 순서가 곧 안내 우선순위다(제약 1) |
| 휴무 요일 | `reservations/views.py:51` | `int(pickup_date.strftime("%w")) == setting.closed_weekday` |
| 하루 한도 | `reservations/views.py:65-68` | `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`의 수량 합계 |
| 저장 | `reservations/views.py:78-83` | 예약 1건과 매장 알림 1건(제약 2) |
| 예약 현황 표 | `reservations/status.py:15` `daily_status` | 표시만 한다. 판단하지 않는다 |

## 2. 원인 — 서로 다른 두 곳

원인 후보를 측정값(`harness/results/3/measure-repro.json`, 지금 = 2026-12-01(화) 14:00)으로 걸렀다.

### 원인 1 — 요일 번호가 하루 어긋나 있다 (`views.py:51`)

- 매장 설정의 휴무 요일은 `0 = 월요일 … 6 = 일요일`이다(`reservations/models.py:9` · `docs/rules-3.md` RP1).
- 그런데 코드가 쓰는 `strftime("%w")`는 `0 = 일요일 … 6 = 토요일`이다. 기준이 하루 어긋난다.

| 경우 | 코드대로 계산 | 계산 결과 | 측정 결과 |
|---|---|---|---|
| 12-07(월), 본점 휴무 요일 0 | `%w` = 1, 1 ≠ 0 → 휴무 아님 | 예약 완료 | 「예약 완료: 확인 번호 P00001」 |
| 12-06(일) | `%w` = 0, 0 = 0 → 휴무. 안내는 `WEEKDAYS[0]` = 「월」 | 「선택한 날(월요일)은 본점 휴무일입니다.」 | 같음 |

월요일이 받아지는 것과 일요일이 「월요일 휴무」로 거절되는 것은 **한 원인**이다.

### 원인 2 — 하루 한도를 같은 시각의 예약만 더한다 (`views.py:66`)

- 조건이 `pickup_at=pickup_at`(같은 날 같은 시각)이다. 업무 규칙 RP6은 「그날 하루」 합계다.

| 경우 | 코드대로 계산 | 계산 결과 | 측정 결과 |
|---|---|---|---|
| 12-02 11:00에 10개가 있을 때 12:00에 3개(한도 12) | 12:00 예약 합계 0 + 3 ≤ 12 | 예약 완료 | 「예약 완료: 확인 번호 P00002」 |
| 같은 조건에서 12:00에 2개 | 0 + 2 ≤ 12 | 예약 완료 | 같음(우연히 규칙과 같다) |
| 12-03 11:00에 10개, 12-02 12:00에 10개 | 0 + 10 ≤ 12 | 예약 완료 | 같음 |

요청서의 「같은 날 20개」(11:00에 10개 + 12:00에 10개)도 같은 계산으로 받아진다.

**두 증상은 서로 다른 원인이다**: 휴무 판단(51번 줄)과 한도 합계(66번 줄)는 같은 함수 안의 서로 다른 줄이고, 한쪽을 고쳐도 다른 쪽은 그대로다. 둘 다 고쳐야 한다.

## 3. 고칠 방법 두 가지

| | 방법 A — 두 줄을 규칙대로 고친다(요일은 `weekday()`, 한도는 그날 서울 시각 0시~다음 날 0시 범위) | 방법 B — 한도 합계를 「예약 현황」 표(`status.daily_status`)의 묶음에서 가져온다 |
|---|---|---|
| 내용 | `views.py:51`을 `pickup_date.weekday()`로 바꾸고(0 = 월요일), `views.py:66`의 조건을 픽업 날짜의 하루 범위로 바꾼다 | 요일은 A와 같다. 한도는 `daily_status()`가 날짜별로 더한 값을 읽는다 |
| 수정 파일 | `reservations/views.py` | `reservations/views.py` · `reservations/status.py` |
| 고친 뒤 기대값 | 재현 표 5가지 모두 규칙과 같음(계산 — 추측) | 같다(추측) |
| 나머지 규칙 | 확인 순서와 안내 문구를 건드리지 않는다(제약 1 · 3). RP2~RP5 줄은 그대로다 | 표시용 함수를 판단에 쓰게 되어 두 역할이 묶인다. 예약마다 모든 예약을 읽는다 |
| 위험 | 날짜 경계를 서울 시각으로 잡아야 한다(저장은 UTC라 08:00 서울 예약은 UTC로 전날이다) | 표시 형식을 바꾸면 판단까지 바뀔 수 있다 |

## 4. 추천 — 방법 A

- 원인 두 곳만 고치고 파일은 하나다. 확인 순서(제약 1), 저장 · 알림(제약 2), 안내 문구와 숫자(제약 3)를 건드리지 않는다.
- 하루 범위는 픽업 날짜의 서울 시각 00:00부터 다음 날 00:00 전까지로 잡는다. 「예약 현황」 표(`status.py:26`)가 날짜를 서울 시각으로 묶는 것과 같은 기준이다.

## 5. 범위

- 수정 파일: `reservations/views.py`
- 건드리지 않을 파일:
  - `reservations/status.py` · `templates/reservations/` — 「예약 현황」 표와 화면 구성(표시만 한다)
  - `reservations/models.py` · `bakery/settings.py` — 매장별 휴무 · 한도 값과 `RESERVATION_*` 설정(제약 3)
  - `catalog/` · `templates/partials/` — 상품 목록(요청 1)과 회원가(요청 2)
  - 고치지 않는 파일(CLAUDE.md 「폴더」 표): `reservations/seeding.py` · `reservations/tests/flow.py` · `harness/`의 `.py`
- 함께 영향받는 화면: 픽업 예약 화면의 접수 결과(`reservations/new.html` · `done.html`)와 그 아래 「예약 현황」 표 — 받는 예약이 달라지므로 표에 쌓이는 합계가 달라진다(한도를 넘는 행이 더 생기지 않는다). 다른 화면은 `reservation_new`를 쓰지 않는다.
- 쓰는 곳 검색 결과(테스트 · 검증 도구 제외): `reservation_new` → `reservations/urls.py`뿐

## 6. 영향을 받는 기능

| 바꿀 코드 | 영향을 받는 기능 | 기능 ID | 근거 |
|---|---|---|---|
| `reservations/views.py:reservation_new` | 규칙을 모두 지킨 예약을 받고 예약 1건 · 알림 1건을 저장하는 것 (OK) | F-PICKUP-001 | `views.py:78-83` |
| `reservations/views.py:reservation_new` | 픽업 시각을 영업시간 안, 마감 30분 전까지만 받는 것 (RP2) | F-PICKUP-002 | `views.py:54-59` |
| `reservations/views.py:reservation_new` | 픽업을 지금부터 2시간 뒤부터 받는 것 (RP3) | F-PICKUP-003 | `views.py:60-61` |
| `reservations/views.py:reservation_new` | 픽업 날짜를 오늘부터 7일 이내만 받는 것 (RP4) | F-PICKUP-004 | `views.py:49-50` |
| `reservations/views.py:reservation_new` | 한 번에 1~10개만 받는 것 (RP5) | F-PICKUP-005 | `views.py:47-48` |
| `reservations/views.py:reservation_new` | 같은 시각에 몰린 예약이 한도를 넘으면 남은 수량을 안내하는 것 (RP6) | F-PICKUP-006 | `views.py:63-70` |
| `reservations/views.py:reservation_new` | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보이는 것 (PRIO) | F-PICKUP-007 | `views.py:47-70`의 확인 순서 |
| `reservations/views.py:reservation_new` | 휴무 요일에는 거절하고 휴무가 아닌 요일에는 받는 것 (C1) | F-PICKUP-008 | `views.py:51-52` |
| `reservations/views.py:reservation_new` | 하루 한도를 시각이 달라도 그날 합계로 세는 것 (C2) | F-PICKUP-009 | `views.py:65-68` |

지킬 기능 체크리스트(`notes/keep-3.md`)의 일곱 기능(F-PICKUP-001~007)이 모두 영향 범위에 있다. C1 · C2는 지금 틀린 기능이라 재현 테스트가 맡는다.
