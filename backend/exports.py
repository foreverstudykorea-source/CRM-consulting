import csv
import io
from datetime import datetime

from .config import APP_TIMEZONE

STAGE_LABELS = [
    ("yangi", "Yangi leadlar"),
    ("kotarmadi", "Ko‘tarmaganlar"),
    ("band", "Band ekan"),
    ("qiziqdi", "Qiziqdi"),
    ("oylab-koradi", "O‘ylab ko‘radi"),
    ("meeting", "Meeting belgilandi"),
    ("qayta-aloqa", "Qayta aloqa"),
    ("shartnoma", "Shartnoma qilmoqchi"),
    ("shartnoma-qildi", "Shartnoma qildi"),
    ("kuzga", "Kuzga qilishi mumkin"),
    ("kerak-emas", "Kerak emas"),
    ("sifatsiz", "Sifatsiz lead")
]


def cell(value):
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def report_csv(report):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    timestamp = datetime.now(APP_TIMEZONE).strftime("%d.%m.%Y %H:%M")
    writer.writerow(["FOREVER STUDY CONSULTING"])
    writer.writerow(["XODIMLAR BO‘YICHA HISOBOT"])
    writer.writerow(["Hisobot davri", report["label"]])
    writer.writerow(["Boshlanish sanasi", report["start"][:10]])
    writer.writerow(["Tugash sanasi", report["end"][:10]])
    writer.writerow(["Eksport vaqti", timestamp])
    writer.writerow([])
    writer.writerow(["Xodim", "Leadlar", "Bajarilgan qo‘ng‘iroqlar", "Qiziqdi", "Sifatli lead", "Sifatsiz lead", "Shartnoma", "Konversiya %"])
    for employee in report["employees"]:
        writer.writerow([cell(employee["name"]), employee["total"], employee["calls"], employee["interested"], employee["qualified"], employee["unqualified"], employee["contracts"], employee["conversion"]])
    writer.writerow([])
    writer.writerow(["UMUMIY NATIJALAR"])
    writer.writerow(["Ko‘rsatkich", "Qiymat"])
    summary = report["summary"]
    for label, key in [("Jami leadlar", "total"), ("Bajarilgan qo‘ng‘iroqlar", "calls"), ("Qiziqdi", "interested"), ("Sifatli lead", "qualified"), ("Sifatsiz lead", "unqualified"), ("Shartnoma", "contracts"), ("Konversiya %", "conversion")]:
        writer.writerow([label, summary[key]])
    writer.writerow([])
    writer.writerow(["STATUSLAR BO‘YICHA TAFSILOT"])
    writer.writerow(["Status", "Leadlar"])
    stage_totals = {key: 0 for key, label in STAGE_LABELS}
    for employee in report["employees"]:
        for stage, count in employee["stages"].items():
            stage_totals[stage] = stage_totals.get(stage, 0) + count
    for stage, label in STAGE_LABELS:
        writer.writerow([label, stage_totals.get(stage, 0)])
    return output.getvalue()
