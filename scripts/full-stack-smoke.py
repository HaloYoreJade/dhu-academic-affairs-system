#!/usr/bin/env python3
"""Exercise the synthetic full-stack demo through Nginx and Docker Compose."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = os.environ.get(
    "COMPOSE_FILE", "infra/compose/docker-compose.full.yml"
)
COMPOSE_ENV_FILE = os.environ.get(
    "COMPOSE_ENV_FILE", ".env.full-stack.example"
)

TERM_CODE = "DEMO-2027-SPRING"
DEPARTMENT_CODE = "DEMO-CS"
MAJOR_CODE = "DEMO-SE"
CLASS_GROUP_CODE = "DEMO-SE-2026"
STUDENT_CODE = "DEMO-STUDENT-001"
TEACHER_CODE = "DEMO-TEACHER-001"
COURSE_CODE = "DEMO-SE-PRACTICE"
COURSE_NAME = "Enterprise Java Practice"
GRADE_YEAR = 2026
CURRICULUM_VERSION = "DEMO-V1"
PREREQUISITE_COURSE_CODE = "DEMO-SE-FOUNDATIONS"
ROUND_ID = 1


def load_env(path: Path) -> None:
    if not path.is_file():
        return
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    for key, value in values.items():
        os.environ.setdefault(key, value)


load_env(ROOT / COMPOSE_ENV_FILE)

BASE_URL = os.environ.get(
    "BASE_URL", f"http://127.0.0.1:{os.environ.get('EDGE_PORT', '8088')}"
).rstrip("/")
PROMETHEUS_URL = os.environ.get(
    "PROMETHEUS_URL",
    f"http://127.0.0.1:{os.environ.get('PROMETHEUS_PORT', '9090')}",
).rstrip("/")
GRAFANA_URL = os.environ.get(
    "GRAFANA_URL",
    f"http://127.0.0.1:{os.environ.get('GRAFANA_PORT', '3000')}",
).rstrip("/")

ADMIN_USERNAME = os.environ.get("DEMO_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("DEMO_ADMIN_PASSWORD", "demo_admin_local_only")
STUDENT_USERNAME = os.environ.get("DEMO_STUDENT_USERNAME", "student")
STUDENT_PASSWORD = os.environ.get(
    "DEMO_STUDENT_PASSWORD", "demo_student_local_only"
)
ENROLLMENT_DATABASE = os.environ.get(
    "ENROLLMENT_DATABASE", "course_selection_enrollment"
)
GRAFANA_ADMIN_USER = os.environ.get("GRAFANA_ADMIN_USER", "admin")
GRAFANA_ADMIN_PASSWORD = os.environ.get(
    "GRAFANA_ADMIN_PASSWORD", "demo_grafana_local_only"
)

for value, label in (
    (ADMIN_USERNAME, "demo admin username"),
    (STUDENT_USERNAME, "demo student username"),
    (ENROLLMENT_DATABASE, "enrollment database"),
):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", value):
        raise SystemExit(f"Invalid {label}")

COMPOSE = [
    "docker",
    "compose",
    "--env-file",
    COMPOSE_ENV_FILE,
    "-f",
    COMPOSE_FILE,
]


class DemoHttpError(RuntimeError):
    def __init__(self, method: str, url: str, status: int, detail: str) -> None:
        self.status = status
        try:
            envelope = json.loads(detail)
        except json.JSONDecodeError:
            envelope = {}
        self.code = envelope.get("code") if isinstance(envelope, dict) else None
        self.trace = envelope.get("traceId") if isinstance(envelope, dict) else None
        super().__init__(f"{method} {url} failed with HTTP {status}, code={self.code}, trace={self.trace}")


def request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    expect_json: bool = True,
    check_envelope: bool = True,
) -> Any:
    request_headers = {"Accept": "application/json"}
    if token:
        request_headers["Authorization"] = f"Bearer {token}"
    if headers:
        request_headers.update(headers)
    payload = None
    if body is not None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    req = Request(
        url,
        data=payload,
        headers=request_headers,
        method=method,
    )
    try:
        with urlopen(req, timeout=30) as response:
            raw = response.read()
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise DemoHttpError(method, url, error.code, detail) from error
    except (TimeoutError, URLError) as error:
        raise RuntimeError(f"{method} {url} could not complete: {error}") from error
    if not expect_json:
        return raw
    envelope = json.loads(raw)
    if check_envelope and envelope.get("code") != "OK":
        raise RuntimeError(f"{method} {url} returned: {envelope}")
    return envelope


def api(
    method: str,
    path: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    return request(method, f"{BASE_URL}{path}", token=token, body=body, headers=headers)


def wait_url(url: str) -> None:
    last_error: Exception | None = None
    for _ in range(40):
        try:
            request("GET", url, expect_json=False)
            return
        except RuntimeError as error:
            last_error = error
            time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {url}: {last_error}")


def login(username: str, password: str) -> str:
    result = api(
        "POST",
        "/api/v1/auth/login",
        body={"username": username, "password": password},
    )
    return str(result["data"]["accessToken"])


def record_body(
    code: str,
    name: str,
    *,
    parent_id: int | None = None,
    grade_year: int | None = None,
    starts_on: str | None = None,
    ends_on: str | None = None,
) -> dict[str, Any]:
    return {
        "code": code,
        "name": name,
        "parentId": parent_id,
        "gradeYear": grade_year,
        "startsOn": starts_on,
        "endsOn": ends_on,
        "active": True,
        "version": None,
    }


def lookup_id(resource: str, code: str, token: str) -> int | None:
    query = urlencode({"code": code, "page": 1, "size": 20})
    result = api(
        "GET",
        f"/api/v1/admin/academic/{resource}?{query}",
        token=token,
    )
    items = result["data"]["items"]
    return int(items[0]["id"]) if items else None


def ensure_record(
    resource: str, code: str, body: dict[str, Any], token: str
) -> int:
    existing = lookup_id(resource, code, token)
    if existing is not None:
        return existing
    result = api(
        "POST",
        f"/api/v1/admin/academic/{resource}",
        token=token,
        body=body,
    )
    return int(result["data"]["id"])


def verify_curriculum(
    admin_token: str,
    student_token: str,
    term_id: int,
    teaching_class_id: int,
    student_id: int,
) -> None:
    print("Importing and publishing a synthetic curriculum plan...")
    plan = {
        "gradeYear": GRADE_YEAR,
        "majorCode": MAJOR_CODE,
        "planVersion": CURRICULUM_VERSION,
        "courses": [
            {
                "courseCode": PREREQUISITE_COURSE_CODE,
                "courseName": "Software Engineering Foundations",
                "credits": 2,
                "suggestedTerm": "1A",
            },
            {
                "courseCode": COURSE_CODE,
                "courseName": COURSE_NAME,
                "credits": 3,
                "suggestedTerm": "1B",
            },
        ],
    }
    source_content = json.dumps(plan, sort_keys=True).encode("utf-8")
    content_hash = hashlib.sha256(source_content).hexdigest()
    plan["source"] = {
        "sourceId": "manual-csv",
        "sourceUrl": f"urn:dhu:manual-csv:{content_hash}",
        "fetchedAt": "2026-12-08T00:00:00Z",
        "contentHash": content_hash,
        "parserVersion": "demo-curriculum-1",
        "rawFileId": "demo/curriculum-plan.json",
    }
    plans_path = "/api/v1/admin/academic/curriculum/plans"
    preview = api("POST", f"{plans_path}/preview", token=admin_token, body=plan)["data"]
    if preview["reviewItems"]:
        raise RuntimeError(f"Synthetic curriculum failed preview: {preview['reviewItems']}")
    saved = api("POST", plans_path, token=admin_token, body=plan)["data"]
    plan_id = saved["draft"]["id"]
    published = api(
        "POST", f"{plans_path}/{plan_id}/publish", token=admin_token, body={"basePlanId": 0}
    )["data"]
    if published["id"] != plan_id or published["status"] != "PUBLISHED":
        raise RuntimeError("The synthetic curriculum plan was not published")

    print("Checking the student's curriculum and enrollment prerequisite facts...")
    student_plan = api("GET", "/api/v1/curriculum/me", token=student_token)["data"]
    expected_courses = {
        course["courseCode"]: course["suggestedTerm"] for course in plan["courses"]
    }
    student_courses = {
        course["courseCode"]: course["suggestedTerm"] for course in student_plan["courses"]
    }
    if student_plan["version"] != published or student_courses != expected_courses:
        raise RuntimeError("The student did not receive the expected published curriculum and courses")

    prerequisite_codes = [PREREQUISITE_COURSE_CODE]
    rule = api(
        "PUT",
        f"/api/v1/admin/academic/courses/{COURSE_CODE}/prerequisites",
        token=admin_token,
        body={"baseVersion": 0, "prerequisiteCourseCodes": prerequisite_codes},
    )["data"]
    if (
        rule["courseCode"] != COURSE_CODE
        or rule["version"] < 1
        or rule["prerequisiteCourseCodes"] != prerequisite_codes
    ):
        raise RuntimeError("The synthetic prerequisite rule was not saved")
    facts_path = (
        f"/api/v1/admin/academic/enrollment/terms/{term_id}"
        f"/teaching-classes/{teaching_class_id}?studentId={student_id}"
    )
    facts = api(
        "GET",
        facts_path,
        token=admin_token,
    )["data"]
    if facts["prerequisites"] != rule or facts["student"]["studentId"] != student_id:
        raise RuntimeError("Enrollment academic facts did not include the expected rule and student")


def compose_exec(args: list[str], stdin: str) -> None:
    completed = subprocess.run(
        [*COMPOSE, "exec", "-T", *args],
        cwd=ROOT,
        input=stdin,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Compose command failed: {' '.join(args)}\n{completed.stderr}"
        )


def seed_first_round(admin_token: str, term_id: int, class_id: int, student_id: int,
                     fixture: Path, test_env: Path) -> None:
    facts = api("GET", f"/api/v1/admin/academic/enrollment/terms/{term_id}/teaching-classes/"
                f"{class_id}?studentId={student_id}", token=admin_token)["data"]
    schedule, prerequisites, credit, student = (
        facts["publishedSchedule"], facts["prerequisites"], facts["curriculumCredit"], facts["student"]
    )
    round_id, rule_version = 101, 1
    now = datetime.now(timezone.utc)
    opens = int(now.timestamp() * 1000) + 30_000
    closes = opens + 900_000
    snapshot = {
        "roundId": round_id, "termId": term_id, "ruleVersion": rule_version,
        "capturedAt": now.isoformat(), "catalogComplete": True,
        "catalogVersion": "E2E-CATALOG", "registrationVersion": "E2E-REGISTRATION",
        "transcriptVersion": "E2E-TRANSCRIPT", "enrollmentVersion": "E2E-EMPTY-ENROLLMENT",
        "policyVersion": "E2E-POLICY", "operatorRef": "E2E-FIXTURE",
        "scheduleRevision": schedule["revision"], "acceptedTaskStatuses": [facts["teachingTaskStatus"]],
        "classes": {str(class_id): {
            "courseCode": facts["courseCode"], "termActive": facts["termActive"],
            "taskStatus": facts["teachingTaskStatus"], "capacity": facts["capacity"], "occupiedSeats": 0,
            "targetMajorCodes": facts["targetMajorCodes"], "majorPriority": facts["majorPriority"],
            "restrictToTargetMajors": True, "prerequisiteVersion": prerequisites["version"],
            "prerequisiteCourses": prerequisites["prerequisiteCourseCodes"],
            "slots": [{key: row[key] for key in ("date", "startsAt", "endsAt")} for row in schedule["slots"]],
            "allowedGradeYears": [student["gradeYear"]],
        }},
        "students": {str(student_id): {
            "active": student["active"], "registered": True,
            "gradeYear": student["gradeYear"], "majorCode": student["majorCode"],
            "completedCourses": [PREREQUISITE_COURSE_CODE],
            "confirmedCourses": [], "confirmedSlots": [], "currentCredits": 0, "creditLimit": 20,
        }},
        "rules": {f"{student_id}/{class_id}": {
            "priorityTier": 0, "allowRetake": False, "courseCredits": credit["credits"],
            "planId": credit["planId"], "creditSourceVersion": credit["planVersion"],
        }},
    }
    (fixture / "academic-snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    compose_exec(
        ["mysql", "sh", "-c", 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$FIRST_ROUND_DATABASE"'],
        "INSERT INTO fr_round (round_id, term_id, rule_version, opens_ms, closes_ms) "
        f"VALUES ({round_id}, {term_id}, {rule_version}, {opens}, {closes});",
    )
    compose_exec(["enrollment-service", "sh", "-c", """
        export ENROLLMENT_FIRST_ROUND_JDBC_URL="$ENROLLMENT_FIRSTROUND_JDBCURL"
        export ENROLLMENT_FIRST_ROUND_USERNAME="$ENROLLMENT_FIRSTROUND_USERNAME"
        export ENROLLMENT_FIRST_ROUND_PASSWORD="$ENROLLMENT_FIRSTROUND_PASSWORD"
        export ENROLLMENT_FIRST_ROUND_ACADEMIC_BASE_URL="$ENROLLMENT_FIRSTROUND_ACADEMICBASEURL"
        export ENROLLMENT_FIRST_ROUND_ACADEMIC_TOKEN="$ENROLLMENT_FIRSTROUND_ACADEMICTOKEN"
        exec java -Dloader.main=com.dhu.courseselection.enrollment.selection.academic.AcademicSnapshotImport \
            -cp /app/application.jar org.springframework.boot.loader.launch.PropertiesLauncher \
            /fixture/academic-snapshot.json
    """], "")
    time.sleep(max(0, (opens + 1 - time.time() * 1000) / 1000))
    with test_env.open("a", encoding="utf-8") as handle:
        handle.write(f"E2E_FIRST_ROUND_ID={round_id}\nE2E_FIRST_ROUND_CLASS_ID={class_id}\n")
    print(f"Synthetic first-round window ready: {round_id}")


def compose_service(*args: str) -> None:
    subprocess.run([*COMPOSE, *args], cwd=ROOT, check=True, timeout=150)


@contextmanager
def stopped(service: str):
    compose_service("stop", service)
    try:
        yield
    finally:
        compose_service("start", "--wait", "--wait-timeout", "120", service)


def expect_unavailable(scenario: str, action: Callable[[], Any], accepted_statuses: set[int],
                       *, allow_timeout: bool = False) -> None:
    try:
        action()
    except DemoHttpError as error:
        if error.status not in accepted_statuses:
            raise
        print(f"{scenario}: HTTP {error.status}, code={error.code}, trace={error.trace}")
    except RuntimeError as error:
        if not allow_timeout or not isinstance(error.__cause__, (TimeoutError, URLError)):
            raise
        print(f"{scenario}: 请求超时或连接中断")
    else:
        raise RuntimeError(f"{scenario}: expected an unavailable response")


def read_after_recovery(action: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    for attempt in range(10):
        try:
            return action()
        except RuntimeError as error:
            if isinstance(error, DemoHttpError):
                if error.status not in {500, 502, 503, 504}:
                    raise
            elif not isinstance(error.__cause__, (TimeoutError, URLError)):
                raise
            if attempt == 9:
                raise
            time.sleep(2)
    raise AssertionError("Recovery retry loop ended without a response")


def wait_confirmed(token: str, request_id: str) -> dict[str, Any]:
    for _ in range(30):
        receipt = api("GET", f"/api/v1/enrollment/requests/{request_id}", token=token)["data"]
        if receipt["status"] == "CONFIRMED":
            return receipt
        if receipt["status"] in {"REJECTED", "NEED_RECONCILE"}:
            raise RuntimeError(f"Unexpected realtime status for {request_id}: {receipt['status']}")
        time.sleep(1)
    raise RuntimeError(f"Realtime request {request_id} did not confirm")


def drill_recovery(student_token: str, teaching_class_id: int, request_id: str) -> None:
    receipt = wait_confirmed(student_token, request_id)
    enrollment_id = receipt["enrollmentId"]
    withdrawal_key = f"demo-fault-withdraw-{time.time_ns()}"

    def withdraw() -> dict[str, Any]:
        return api("POST", "/api/v1/enrollment/withdrawals", token=student_token,
                   body={"roundId": ROUND_ID, "enrollmentId": enrollment_id},
                   headers={"Idempotency-Key": withdrawal_key})["data"]

    with stopped("redis"):
        expect_unavailable("Redis 停止时提交退课", withdraw, {503})
        wait_confirmed(student_token, request_id)
        print(f"Redis 停止时原选课仍可读取 CONFIRMED: {request_id}")
    wait_confirmed(student_token, request_id)

    with stopped("kafka"):
        expect_unavailable("Kafka 停止时提交退课", withdraw, {503, 504}, allow_timeout=True)
    withdrawal_id = read_after_recovery(withdraw)["requestId"]
    wait_confirmed(student_token, withdrawal_id)
    if withdraw()["requestId"] != withdrawal_id:
        raise RuntimeError("Kafka 恢复后同一幂等键返回了不同请求号")
    print(f"Kafka 恢复后原退课请求确认: {withdrawal_id}")

    def curriculum() -> dict[str, Any]:
        return api("GET", "/api/v1/curriculum/me", token=student_token)["data"]

    with stopped("mysql"):
        expect_unavailable("MySQL 停止时查询培养方案", curriculum, {500, 502, 503, 504}, allow_timeout=True)
    if read_after_recovery(curriculum)["version"]["planVersion"] != CURRICULUM_VERSION:
        raise RuntimeError("MySQL 恢复后未返回同一培养方案版本")
    print(f"MySQL 恢复后返回已发布培养方案: {CURRICULUM_VERSION}")

    compose_service("restart", "enrollment-service")
    wait_url(f"{BASE_URL}/api/v1/enrollment/ping")
    wait_confirmed(student_token, withdrawal_id)
    timetable = api(
        "GET", f"/api/v1/timetables/me?{urlencode({'termCode': TERM_CODE, 'week': 1})}", token=student_token,
    )["data"]
    if any(int(lesson["teachingClassId"]) == teaching_class_id for lesson in timetable["lessons"]):
        raise RuntimeError("服务重启后退课仍显示在个人课表")
    print(f"选课服务重启后可查询原退课，个人课表已更新: {withdrawal_id}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seed-e2e", action="store_true", help="Prepare disposable data for browser write tests")
    mode.add_argument("--fault-drills", action="store_true", help="Stop and recover services on a local disposable demo")
    mode.add_argument("--first-round-env", type=Path, help="Write Playwright IDs after seeding the TLS demo overlay")
    args = parser.parse_args()
    if args.first_round_env and not os.environ.get("FIRST_ROUND_FIXTURE_DIR"):
        parser.error("--first-round-env requires the first-round demo overlay")
    seed_only = args.seed_e2e
    if args.fault_drills and (urlsplit(BASE_URL).hostname not in {"localhost", "127.0.0.1", "::1"}
            or (ROOT / COMPOSE_FILE).resolve() != ROOT / "infra/compose/docker-compose.full.yml"):
        parser.error("--fault-drills requires the local demo gateway and the repository demo Compose file")
    print("Waiting for the full-stack edge...")
    wait_url(f"{BASE_URL}/healthz")
    wait_url(f"{BASE_URL}/")
    wait_url(f"{BASE_URL}/admin/")
    wait_url(f"{BASE_URL}/actuator/health/readiness")

    admin_token = login(ADMIN_USERNAME, ADMIN_PASSWORD)
    if args.first_round_env:
        term_id = lookup_id("terms", TERM_CODE, admin_token)
        student_id = lookup_id("students", STUDENT_CODE, admin_token)
        if term_id is None or student_id is None:
            raise RuntimeError("Seed the browser demo before preparing first-round fixtures")
        base = "/api/v1/admin/academic/teaching/tasks"
        tasks = api("GET", f"{base}?{urlencode({'termCode': TERM_CODE, 'courseCode': COURSE_CODE})}",
                    token=admin_token)["data"]["items"]
        task = next(item for item in tasks if item["courseCode"] == COURSE_CODE)
        classes = api("GET", f"{base}/{task['id']}", token=admin_token)["data"]["classes"]
        class_id = next(item["id"] for item in classes if item["section"]["classNo"] == "01")
        seed_first_round(admin_token, term_id, class_id, student_id,
                         Path(os.environ["FIRST_ROUND_FIXTURE_DIR"]), args.first_round_env)
        return 0

    student_token = login(STUDENT_USERNAME, STUDENT_PASSWORD)

    print("Creating synthetic academic data through public application APIs...")
    term_id = ensure_record(
        "terms",
        TERM_CODE,
        record_body(
            TERM_CODE,
            "2026-2027 Spring Demo Term",
            starts_on="2027-02-22",
            ends_on="2027-06-25",
        ),
        admin_token,
    )
    department_id = ensure_record(
        "departments",
        DEPARTMENT_CODE,
        record_body(DEPARTMENT_CODE, "Demo Computing School"),
        admin_token,
    )
    major_id = ensure_record(
        "majors",
        MAJOR_CODE,
        record_body(MAJOR_CODE, "Software Engineering", parent_id=department_id),
        admin_token,
    )
    class_group_id = ensure_record(
        "class-groups",
        CLASS_GROUP_CODE,
        record_body(
            CLASS_GROUP_CODE,
            "Software Engineering 2026 Class 1",
            parent_id=major_id,
            grade_year=GRADE_YEAR,
        ),
        admin_token,
    )
    student_id = ensure_record(
        "students",
        STUDENT_CODE,
        record_body(STUDENT_CODE, "Demo Student", parent_id=class_group_id),
        admin_token,
    )
    ensure_record(
        "teachers",
        TEACHER_CODE,
        record_body(TEACHER_CODE, "Demo Teacher", parent_id=department_id),
        admin_token,
    )

    api(
        "PUT",
        f"/api/v1/admin/schedule/accounts/{STUDENT_USERNAME}",
        token=admin_token,
        body={"kind": "STUDENT", "code": STUDENT_CODE},
    )

    classes = [{
        "selectionNo": "000001",
        "classNo": "01",
        "capacity": 10,
        "appliedCount": 0,
        "enrolledCount": 0,
        "majorPriority": "Software Engineering first",
        "teacherCodes": [TEACHER_CODE],
        "majorCodes": [MAJOR_CODE],
        "meetings": [],
        "sourceLocation": None,
    }]
    if seed_only:
        classes.append({**classes[0], "selectionNo": "000002", "classNo": "02", "capacity": 0})

    teaching_task = api(
        "POST",
        "/api/v1/admin/academic/teaching/tasks",
        token=admin_token,
        body={
            "termCode": TERM_CODE,
            "courseCode": COURSE_CODE,
            "courseName": COURSE_NAME,
            "departmentCode": DEPARTMENT_CODE,
            "source": None,
            "classes": classes,
        },
    )
    class_ids = {item["section"]["classNo"]: int(item["id"]) for item in teaching_task["data"]["draft"]["classes"]}
    teaching_class_id = class_ids["01"]
    verify_curriculum(admin_token, student_token, term_id, teaching_class_id, student_id)

    scheduled_classes = [
        {
            "teachingClassId": class_id,
            "classGroupCodes": [CLASS_GROUP_CODE],
            "meetings": [{
                "roomCode": "DEMO-ROOM-A", "firstWeek": 1, "lastWeek": 4,
                "weekPattern": "ALL", "dayOfWeek": day, "periods": [1, 2],
            }],
        }
        for day, class_id in enumerate(class_ids.values(), start=1)
    ]
    api(
        "PUT",
        f"/api/v1/admin/schedule/{TERM_CODE}/draft",
        token=admin_token,
        body={
            "baseRevision": 0,
            "plan": {
                "calendar": {
                    "firstMonday": "2027-02-22",
                    "weeks": 18,
                    "closedDates": [],
                },
                "periods": [
                    {"number": 1, "startsAt": "08:00:00", "endsAt": "08:45:00"},
                    {"number": 2, "startsAt": "08:55:00", "endsAt": "09:40:00"},
                ],
                "rooms": [
                    {
                        "code": "DEMO-ROOM-A",
                        "campusCode": "SONG",
                        "type": "NORMAL",
                        "capacity": 60,
                    }
                ],
                "classes": scheduled_classes,
                "unavailable": [],
                "campusTransferMinutes": 0,
            },
        },
    )
    revision = {"termCode": TERM_CODE, "revision": 1}
    checked = api(
        "POST", "/api/v1/admin/schedule/check", token=admin_token, body=revision
    )
    if checked["data"]["conflicts"]:
        raise RuntimeError(f"Unexpected schedule conflicts: {checked}")
    if not seed_only:
        published = api(
            "POST", "/api/v1/admin/schedule/publish", token=admin_token, body=revision
        )
        if int(published["data"]["publication"]["revision"]) != 1:
            raise RuntimeError(f"Unexpected publication: {published}")

    print("Creating a synthetic realtime snapshot and confirming one enrollment...")
    sql = f"""
DELETE FROM rt_release WHERE class_id={teaching_class_id};
DELETE FROM rt_enrollment WHERE student_id='{STUDENT_USERNAME}' OR class_id={teaching_class_id};
DELETE FROM rt_waitlist WHERE student_id='{STUDENT_USERNAME}' OR class_id={teaching_class_id};
DELETE FROM rt_event WHERE student_id='{STUDENT_USERNAME}';

INSERT INTO rt_student (student_id, max_credits, used_credits)
VALUES ('{STUDENT_USERNAME}', 6000, 0)
ON DUPLICATE KEY UPDATE max_credits=VALUES(max_credits), used_credits=VALUES(used_credits);

INSERT INTO rt_class (class_id, round_id, capacity, occupied, credit_cost)
VALUES ({teaching_class_id}, {ROUND_ID}, 10, 0, 300)
ON DUPLICATE KEY UPDATE round_id=VALUES(round_id), capacity=VALUES(capacity),
    occupied=VALUES(occupied), credit_cost=VALUES(credit_cost);

INSERT INTO rt_permission (student_id, class_id, can_register, can_withdraw)
VALUES ('{STUDENT_USERNAME}', {teaching_class_id}, TRUE, TRUE)
ON DUPLICATE KEY UPDATE can_register=VALUES(can_register), can_withdraw=VALUES(can_withdraw);
"""
    if seed_only:
        full_class_id = class_ids["02"]
        sql += f"""
DELETE FROM rt_waitlist WHERE class_id={full_class_id};
INSERT INTO rt_class (class_id, round_id, capacity, occupied, credit_cost)
VALUES ({full_class_id}, {ROUND_ID}, 0, 0, 300)
ON DUPLICATE KEY UPDATE round_id=VALUES(round_id), capacity=0, occupied=0, credit_cost=300;
INSERT INTO rt_permission (student_id, class_id, can_register, can_withdraw)
VALUES ('{STUDENT_USERNAME}', {full_class_id}, TRUE, TRUE)
ON DUPLICATE KEY UPDATE can_register=VALUES(can_register), can_withdraw=VALUES(can_withdraw);
"""
    compose_exec(
        [
            "mysql",
            "sh",
            "-c",
            'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$ENROLLMENT_DATABASE"',
        ],
        sql,
    )

    snapshot_version = f"demo-{int(time.time())}"
    snapshot_prefix = f"dhu:rt:v:{snapshot_version}:"
    empty_hash = "0" * 64
    extra_commands = []
    if seed_only:
        extra_commands = [
            f"SADD {snapshot_prefix}classes:{ROUND_ID} {full_class_id}",
            f"HSET {snapshot_prefix}class:{full_class_id} cost 300 tokens DEMO-FULL-CLASS",
            f"HSET {snapshot_prefix}available {full_class_id} 0",
            f"HSET {snapshot_prefix}allow:{full_class_id} {STUDENT_USERNAME} RW",
        ]
    redis_commands = "\n".join(
        [
            f"HSET {snapshot_prefix}manifest term {TERM_CODE} "
            f"cutoff demo-synthetic sourceSha256 {empty_hash} initialEntries 8",
            f"HSET {snapshot_prefix}round:{ROUND_ID} phase SECOND opens 0 "
            "closes 4102444800000 withdraw DIRECT waitlist 1 rateLimit 60",
            f"SADD {snapshot_prefix}round-directory {ROUND_ID}",
            f"SADD {snapshot_prefix}classes:{ROUND_ID} {teaching_class_id}",
            f"HSET {snapshot_prefix}class:{teaching_class_id} "
            f"cost 300 tokens {COURSE_CODE}",
            f"HSET {snapshot_prefix}available {teaching_class_id} 10",
            f"HSET {snapshot_prefix}student:{STUDENT_USERNAME} used 0 max 6000",
            f"HSET {snapshot_prefix}allow:{teaching_class_id} {STUDENT_USERNAME} RW",
            *extra_commands,
            f"SET {snapshot_prefix}ready 1",
            f"SET dhu:rt:active {snapshot_version}",
            "DEL dhu:rt:admissions-paused",
            "",
        ]
    )
    compose_exec(["redis", "redis-cli"], redis_commands)

    if seed_only:
        print("Synthetic browser fixtures ready. Complete enrollment through the student UI.")
        return 0

    idempotency_key = f"demo-register-{int(time.time())}"
    registration = api(
        "POST",
        "/api/v1/enrollment/registrations",
        token=student_token,
        body={"roundId": ROUND_ID, "teachingClassId": teaching_class_id},
        headers={"Idempotency-Key": idempotency_key},
    )
    request_id = str(registration["data"]["requestId"])
    wait_confirmed(student_token, request_id)

    timetable = api(
        "GET",
        "/api/v1/timetables/me?"
        + urlencode({"termCode": TERM_CODE, "week": 1}),
        token=student_token,
    )
    if not any(
        int(lesson["teachingClassId"]) == teaching_class_id
        for lesson in timetable["data"]["lessons"]
    ):
        raise RuntimeError(f"Confirmed class missing from timetable: {timetable}")

    capacity = api(
        "GET",
        f"/api/v1/admin/enrollment/classes/{teaching_class_id}/capacity",
        token=admin_token,
    )
    if int(capacity["data"]["occupied"]) < 1:
        raise RuntimeError(f"Unexpected capacity result: {capacity}")

    print("Verifying observability endpoints...")
    wait_url(f"{PROMETHEUS_URL}/-/ready")
    credential = base64.b64encode(
        f"{GRAFANA_ADMIN_USER}:{GRAFANA_ADMIN_PASSWORD}".encode("utf-8")
    ).decode("ascii")
    health = request(
        "GET",
        f"{GRAFANA_URL}/api/health",
        headers={"Authorization": f"Basic {credential}"},
        check_envelope=False,
    )
    if health.get("database") != "ok":
        raise RuntimeError(f"Grafana health is not ready: {health}")

    if args.fault_drills:
        drill_recovery(student_token, teaching_class_id, request_id)

    print("Full-stack synthetic demo passed.")
    print(f"Student: {BASE_URL}/")
    print(f"Admin:   {BASE_URL}/admin/")
    print(f"Swagger: {BASE_URL}/swagger-ui.html")
    print(f"Grafana: {GRAFANA_URL}/")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Full-stack smoke failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
