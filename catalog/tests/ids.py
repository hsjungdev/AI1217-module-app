"""ID 검사의 공통 로직 — 매핑(notes/FEATURE_MAP.md)과 테스트 주석의 기능 ID · 테스트 ID가 서로 맞는지 본다.

문제마다 ID 검사 테스트(test_2_ids.py · test_3_ids.py)가 IdChecks를 상속해 쓴다.

    class Problem2IdTest(IdChecks, SimpleTestCase):
        problem = 2
        test_files = ["catalog/tests/test_2_features.py", "catalog/tests/test_2_problem.py"]

잡는 것: ID 형식이 틀린 곳 · 중복된 ID · 매핑과 테스트 주석이 어긋나는 곳(한쪽에만 있거나 이름이 다른 테스트).
매핑의 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent.parent
FEATURE_MAP = APP / "notes" / "FEATURE_MAP.md"

DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
TYPES = "FUNC|REG|INT|PERF"
FEATURE_ID = re.compile(rf"F-({DOMAINS})-(\d{{3}})")
TEST_ID = re.compile(rf"T-({DOMAINS})-(\d{{3}})-({TYPES})-(\d{{3}})")
ANY_FEATURE_ID = re.compile(r"\bF-[\w-]+")
ANY_TEST_ID = re.compile(r"\bT-[\w-]+")
# 테스트 바로 위 주석 한 줄과 그 테스트: "# 기능: … · F-… · T-…" 다음 줄의 "def test_…"
LABELED_TEST = re.compile(r"^[ \t]*#(?P<comment>[^\n]*)\n[ \t]*def (?P<name>test_\w+)\(", re.M)
ANY_TEST = re.compile(r"^[ \t]*def (test_\w+)\(", re.M)


def mapping_rows():
    """매핑 표의 행 목록: {"feature": 기능 ID, "tests": [(테스트 ID, 테스트 이름)], "problem": 문제 번호 또는 None}."""
    rows = []
    for line in FEATURE_MAP.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) != 5 or not cells[0].startswith("F-"):
            continue
        tests = []
        for entry in filter(None, (part.strip() for part in cells[3].split(" · "))):
            test_id, _, name = entry.partition("→")
            tests.append((test_id.strip(), name.strip()))
        problem = re.search(r"문제 (\d)", cells[4])
        rows.append({"feature": cells[0], "tests": tests, "problem": int(problem.group(1)) if problem else None})
    return rows


def labeled_tests(rel_path):
    """테스트 파일에서 {테스트 이름: (기능 ID 목록, 테스트 ID 목록)}과, 이름표 주석이 없는 테스트 이름 목록을 읽는다."""
    text = (APP / rel_path).read_text(encoding="utf-8")
    labeled = {m["name"]: (ANY_FEATURE_ID.findall(m["comment"]), ANY_TEST_ID.findall(m["comment"]))
               for m in LABELED_TEST.finditer(text)}
    missing = [name for name in ANY_TEST.findall(text) if name not in labeled]
    return labeled, missing


class IdChecks:
    """문제 하나의 ID 검사. 하위 클래스가 problem(문제 번호)과 test_files(그 문제의 테스트 파일)를 정한다."""

    problem = None
    test_files = []

    def _tests(self):
        labeled, missing = {}, []
        for rel_path in self.test_files:
            found, unlabeled = labeled_tests(rel_path)
            labeled.update(found)
            missing += unlabeled
        return labeled, missing

    def test_id_format(self):
        """기능 ID · 테스트 ID가 형식에 맞고, 테스트 ID의 앞부분이 그 행의 기능 ID와 같다."""
        problems = []
        for row in mapping_rows():
            if not FEATURE_ID.fullmatch(row["feature"]):
                problems.append(f"매핑: 기능 ID 형식이 다르다 — {row['feature']}")
            for test_id, name in row["tests"]:
                if not TEST_ID.fullmatch(test_id):
                    problems.append(f"매핑: 테스트 ID 형식이 다르다 — {test_id}")
                elif test_id[2:].rsplit("-", 2)[0] != row["feature"][2:]:
                    problems.append(f"매핑: {test_id} 가 다른 기능({row['feature']})의 행에 있다")
                if not name.startswith("test_"):
                    problems.append(f"매핑: {test_id} 의 테스트 이름이 없다")
        labeled, missing = self._tests()
        for name in missing:
            problems.append(f"테스트 {name}: 바로 위 주석에 기능 ID · 테스트 ID가 없다")
        for name, (feature_ids, test_ids) in labeled.items():
            if len(feature_ids) != 1 or len(test_ids) != 1:
                problems.append(f"테스트 {name}: 주석에 기능 ID 1개 · 테스트 ID 1개가 있어야 한다")
            elif not FEATURE_ID.fullmatch(feature_ids[0]) or not TEST_ID.fullmatch(test_ids[0]):
                problems.append(f"테스트 {name}: ID 형식이 다르다 — {feature_ids[0]} · {test_ids[0]}")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_id_unique(self):
        """기능 ID와 테스트 ID가 매핑에서도, 테스트 주석에서도 한 번씩만 쓰인다."""
        rows = mapping_rows()
        features = [row["feature"] for row in rows]
        mapped = [test_id for row in rows for test_id, _ in row["tests"]]
        labeled, _ = self._tests()
        in_comments = [test_id for _, test_ids in labeled.values() for test_id in test_ids]
        problems = [f"중복된 ID: {value}" for values in (features, mapped, in_comments)
                    for value in sorted(set(values)) if values.count(value) > 1]
        self.assertEqual(problems, [], "\n".join(problems))

    def test_mapping_matches_tests(self):
        """이 문제의 매핑 행과 테스트 주석이 같은 (기능 ID, 테스트 ID, 테스트 이름)을 가리킨다."""
        rows = [row for row in mapping_rows() if row["problem"] == self.problem]
        skipped = {row["feature"] for row in rows if not row["tests"]}  # 테스트 칸이 빈 행은 건너뛴다
        mapped = {(row["feature"], test_id, name) for row in rows for test_id, name in row["tests"]}
        labeled, _ = self._tests()
        written = {(feature_ids[0], test_ids[0], name) for name, (feature_ids, test_ids) in labeled.items()
                   if len(feature_ids) == 1 and len(test_ids) == 1 and feature_ids[0] not in skipped}
        problems = [f"매핑에만 있다(테스트 주석에 없음): {' · '.join(item)}" for item in sorted(mapped - written)]
        problems += [f"테스트 주석에만 있다(매핑에 없음): {' · '.join(item)}" for item in sorted(written - mapped)]
        self.assertEqual(problems, [], "\n".join(problems))
