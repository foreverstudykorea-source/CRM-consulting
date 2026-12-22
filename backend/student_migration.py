import argparse
import csv
import hashlib
import io
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from .config import DATA_DIR
from .database import Database
from .student_schema import apply_student_schema
from .students import SHEET_ID, SHEETS

NEW_FIELDS = [
    "contract_number", "contract_date", "owner_id", "intake", "document_deadline",
    "translation_dates", "application_number", "tracking_number", "interview_status",
    "admission_letter", "tuition_and_other_finances", "visa_process", "departure",
    "tasks", "activity_history", "private_files",
]


def cell(row, index):
    return row[index].strip() if index < len(row) else ""


def normalize_name(value):
    value = unicodedata.normalize("NFKC", value.casefold())
    return "".join(character for character in value if character.isalnum())


def digits(value):
    value = "".join(character for character in str(value or "") if character.isdigit())
    return value if len(value) >= 9 else ""


def normalized_key(value):
    return unicodedata.normalize("NFKC", str(value or "").casefold()).strip()


def row_hash(headers, row):
    payload = json.dumps({"headers": headers, "row": row}, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def fetch_source(config):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={quote(config['sheet'])}"
    request = Request(url, headers={"User-Agent": "Forever-CRM-Student-Migration/1.0"})
    with urlopen(request, timeout=30) as response:
        rows = list(csv.reader(io.StringIO(response.read().decode("utf-8-sig"))))
    headers = rows[0] if rows else []
    raw_rows = []
    records = []
    for row_number, row in enumerate(rows[1:], start=2):
        if not any(value.strip() for value in row):
            continue
        raw_rows.append({"rowNumber": row_number, "values": row, "rowHash": row_hash(headers, row)})
        name = cell(row, config["name"])
        if not name:
            continue
        kind = config["kind"]
        record = {
            "sheetId": SHEET_ID,
            "sheetName": config["sheet"],
            "sectionKey": config["key"],
            "rowNumber": row_number,
            "rowHash": raw_rows[-1]["rowHash"],
            "name": name,
            "normalizedName": normalize_name(name),
            "phone": digits(cell(row, 4)) if kind == "applications" else "",
            "email": normalized_key(cell(row, 5) if kind == "applications" else cell(row, 10) if kind == "registration" else ""),
            "birthDate": normalized_key(cell(row, 2) if kind == "applications" else cell(row, 5) if kind == "daewon" else cell(row, 6) if kind == "kyungwoon" else ""),
            "passport": normalized_key(cell(row, 6) if kind == "daewon" else cell(row, 7) if kind == "kyungwoon" else "").replace(" ", ""),
            "formKey": "",
            "mappedStatuses": {},
        }
        if kind == "applications":
            timestamp = normalized_key(cell(row, 0))
            record["formKey"] = hashlib.sha256(f"{timestamp}|{record['normalizedName']}|{record['phone']}".encode("utf-8")).hexdigest() if timestamp else ""
            note = cell(row, 14)
            record["mappedStatuses"]["visa_status"] = "approved" if re.search(r"viza.*oldi|visa\s+approved", note, re.IGNORECASE) else "unknown"
        elif kind == "documents":
            status = normalized_key(cell(row, 3))
            if "chala" in status or "tayyor emas" in status:
                completion = "incomplete"
            elif "tayyor" in status:
                completion = "complete"
            else:
                completion = "unknown"
            record["mappedStatuses"]["document_completion"] = completion
        elif kind in ("registration", "registration-copy"):
            result_indexes = (7, 9) if kind == "registration" else (4, 6, 8)
            statuses = []
            for index in result_indexes:
                value = cell(row, index)
                normalized = normalized_key(value)
                if "reg" in normalized and "done" in normalized:
                    mapped = "registration_completed"
                elif "waiting" in normalized:
                    mapped = "waiting"
                elif "fail" in normalized or "reject" in normalized:
                    mapped = "rejected"
                elif "accept" in normalized:
                    mapped = "accepted"
                elif "cancel" in normalized:
                    mapped = "cancelled"
                else:
                    mapped = "unknown"
                statuses.append({"sourceColumn": headers[index] if index < len(headers) else f"Ustun {index + 1}", "raw": value, "mapped": mapped})
            record["mappedStatuses"]["application_results"] = statuses
        records.append(record)
    return {"config": config, "headers": headers, "rows": raw_rows, "records": records}


def snapshot_sources():
    with ThreadPoolExecutor(max_workers=len(SHEETS)) as executor:
        sources = list(executor.map(fetch_source, SHEETS))
    return sources


def union_find(records):
    parent = list(range(len(records)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left, right):
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    strong_links = defaultdict(list)
    name_links = defaultdict(list)
    for index, record in enumerate(records):
        for field in ("phone", "email", "passport", "formKey"):
            if record[field]:
                strong_links[(field, record[field])].append(index)
        if record["normalizedName"]:
            name_links[record["normalizedName"]].append(index)
    for indexes in strong_links.values():
        for index in indexes[1:]:
            union(indexes[0], index)
    for indexes in name_links.values():
        for index in indexes[1:]:
            union(indexes[0], index)
    clusters = defaultdict(list)
    for index in range(len(records)):
        clusters[find(index)].append(index)
    duplicate_names = set()
    sheet_names = defaultdict(set)
    for record in records:
        key = (record["sheetName"], record["normalizedName"])
        if key in sheet_names and record["normalizedName"]:
            duplicate_names.add(key)
        sheet_names[key].add(record["rowNumber"])
    result = []
    for indexes in clusters.values():
        cluster_records = [records[index] for index in indexes]
        reasons = set()
        if len(indexes) > 1:
            reasons.add("cross_sheet_name_or_identity_match_requires_confirmation")
        for record in cluster_records:
            if (record["sheetName"], record["normalizedName"]) in duplicate_names:
                reasons.add("duplicate_name_within_sheet")
        for field in ("phone", "email", "passport", "birthDate"):
            values = {record[field] for record in cluster_records if record[field]}
            if len(values) > 1:
                reasons.add(f"conflicting_{field}")
        result.append({"records": cluster_records, "reasons": sorted(reasons)})
    return result


def build_report(sources):
    records = [record for source in sources for record in source["records"]]
    clusters = union_find(records)
    status_counts = defaultdict(Counter)
    for record in records:
        for field, value in record["mappedStatuses"].items():
            if isinstance(value, list):
                for item in value:
                    status_counts[field][item["mapped"]] += 1
            else:
                status_counts[field][value] += 1
    sheet_reports = []
    for source in sources:
        names = [record["normalizedName"] for record in source["records"] if record["normalizedName"]]
        counts = Counter(names)
        sheet_reports.append({
            "sheet": source["config"]["sheet"],
            "rawNonEmptyRows": len(source["rows"]),
            "namedRows": len(source["records"]),
            "uniqueNames": len(counts),
            "duplicateRows": len(names) - len(counts),
            "ambiguousNames": sum(1 for count in counts.values() if count > 1),
        })
    review = []
    for cluster in clusters:
        if not cluster["reasons"]:
            continue
        review.append({
            "reasons": cluster["reasons"],
            "records": [{
                "sheet": record["sheetName"],
                "row": record["rowNumber"],
                "name": record["name"],
                "rowHash": record["rowHash"],
            } for record in cluster["records"]],
        })
    return {
        "complete": True,
        "mode": "dry-run",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sourceSheetId": SHEET_ID,
        "databaseWrites": 0,
        "sheetWrites": 0,
        "studentsCreated": 0,
        "summary": {
            "sourceRows": len(records),
            "proposedStudents": len(clusters),
            "readyForReviewedImport": sum(1 for cluster in clusters if not cluster["reasons"]),
            "requiresIdentityReview": sum(1 for cluster in clusters if cluster["reasons"]),
            "overallStageAssigned": "unknown",
        },
        "sheets": sheet_reports,
        "statusMappings": {field: dict(counts) for field, counts in status_counts.items()},
        "unavailableFields": NEW_FIELDS,
        "identityReview": review,
    }


def write_dry_run(output_dir=None, sources=None):
    sources = sources or snapshot_sources()
    report = build_report(sources)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = Path(output_dir) if output_dir else (Path("/tmp") / f"student-migration-{timestamp}" if os.getenv("VERCEL") else DATA_DIR / "backups" / f"student-migration-{timestamp}")
    target.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "generatedAt": report["generatedAt"],
        "sourceSheetId": SHEET_ID,
        "sheets": [{
            "name": source["config"]["sheet"],
            "key": source["config"]["key"],
            "headers": source["headers"],
            "rows": source["rows"],
        } for source in sources],
    }
    (target / "sources.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    (target / "dry-run-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"outputDir": str(target), "summary": report["summary"], "sheets": report["sheets"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("dry-run", "apply", "import-ready"), nargs="?", default="dry-run")
    parser.add_argument("--output-dir")
    args = parser.parse_args()
    if args.command == "apply":
        result = apply_student_schema(Database())
    elif args.command == "import-ready":
        from .student_importer import import_ready_students

        sources = snapshot_sources()
        backup = write_dry_run(args.output_dir, sources)
        result = {"backup": backup, "import": import_ready_students(Database(), sources)}
    else:
        result = write_dry_run(args.output_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
