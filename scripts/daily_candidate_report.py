import datetime as dt
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

KST = dt.timezone(dt.timedelta(hours=9))
DATA = Path(__file__).resolve().parents[1] / "data"
LABELS = {"core": "A-G", "expanded_ak": "A-K", "ah": "AH", "first_rise": "첫날상승"}


def read(name):
    try:
        return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"{name}: {type(exc).__name__}")
        return {}


def report(day, common, ah, first):
    scan = common.get("candidateScan", {})
    rise = first.get("candidateScan", {})
    ah_summary = ah.get("summary", {})
    common_ok = bool(scan.get("checkedStocks") and scan.get("currentDayData")
                     and scan.get("asOf") == day and scan.get("completedAt", "")[:10] == day)
    ah_checked = bool(ah.get("scanDay") == day and ah.get("generatedAt", "")[:10] == day
                      and ah_summary.get("scanned"))
    rise_checked = bool(rise.get("asOf") == day and rise.get("completedAt", "")[:10] == day
                        and rise.get("checkedStocks") and rise.get("registrationAllowed"))
    status = {
        "core": "완료" if common_ok else "실행 확인 안 됨",
        "expanded_ak": "완료" if common_ok else "실행 확인 안 됨",
        "ah": "일부 데이터 오류" if ah_checked and ah_summary.get("dataErrors") else
              "완료" if ah_checked else "실행 확인 안 됨",
        "first_rise": "일부 데이터 오류" if rise_checked and first.get("summary", {}).get("dataErrors") else
                      "완료" if rise_checked else "최종 검색 확인 안 됨",
    }
    groups = {key: {} for key in LABELS}
    for payload, tiers, default in ((common, ("core", "expanded_ak"), "core"),
                                    (ah, ("ah",), "ah"), (first, ("first_rise",), "first_rise")):
        for row in payload.get("candidates", []) + payload.get("history", []):
            tier = row.get("candidateTier", default)
            if tier in tiers and row.get("code") and str(row.get("registeredAt") or "")[:10] == day:
                groups[tier][row["code"]] = row.get("name") or row["code"]
    total = len(set().union(*(set(rows) for rows in groups.values())))
    lines = [f"{day} · 확인된 신규 등록 {total}종목"]
    for key, label in LABELS.items():
        names = sorted(groups[key].values())
        suffix = f" · {status[key]}" if status[key] != "완료" else ""
        count = f"{len(names)}종목" if names or not suffix else "등록 기록 없음"
        listed = ", ".join(names[:8]) + (f" 외 {len(names)-8}종목" if len(names) > 8 else "")
        lines.append(f"{label}: {count}{suffix}" + (f" ({listed})" if names else ""))
    return "\n".join(lines)


def main():
    import exchange_calendars

    day = dt.datetime.now(KST).date().isoformat()
    if not exchange_calendars.get_calendar("XKRX").is_session(day):
        print(f"{day}: KRX closed; no report")
        return
    start = dt.datetime.fromisoformat(day).replace(tzinfo=KST).astimezone(dt.timezone.utc)
    query = urllib.parse.urlencode({"status": "success", "created": f">={start.isoformat()}", "per_page": 100})
    url = (f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}"
           f"/actions/workflows/daily-candidate-report.yml/runs?{query}")
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"})
    with urllib.request.urlopen(request, timeout=20) as response:
        runs = json.load(response)["workflow_runs"]
    if any(str(run["id"]) != os.environ["GITHUB_RUN_ID"] for run in runs):
        print(f"{day}: successful report already recorded; skipping")
        return
    message = report(day, read("candidate-monitor"), read("ah-monitor"), read("first-rise-monitor"))
    print(message)
    topic = os.environ["NTFY_TOPIC"]
    if not topic:
        raise SystemExit("NTFY_TOPIC is not configured")
    body = json.dumps({"topic": topic, "title": "신규 대상종목 검색 결과", "message": message}).encode("utf-8")
    request = urllib.request.Request("https://ntfy.sh", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        print(f"ntfy accepted: HTTP {response.status}")


if __name__ == "__main__":
    main()
