import json
import os
import urllib.request
from datetime import datetime

from .config import APP_TIMEZONE
from .exports import STAGE_LABELS

STATUS_TEXT = dict(STAGE_LABELS)


def lead_lines(items, callback=False):
    lines = []
    for lead in items[:5]:
        if callback and lead.get("callback"):
            details = f"{lead['callback']['date']} {lead['callback']['time']}"
        else:
            details = STATUS_TEXT.get(lead["stage"], lead["stage"])
        lines.append(f"- {lead['name']} | {lead['phone']} | {details} | {lead['owner']}")
    return lines


def report_answer(database, user, message):
    period = "daily" if "bugun" in message or "kunlik" in message else "monthly" if "oylik" in message or "oy" in message else "weekly"
    report = database.report(user, period)
    summary = report["summary"]
    lines = [
        f"{report['label']} hisoboti:",
        f"- Leadlar: {summary['total']}",
        f"- Bajarilgan qo‘ng‘iroqlar: {summary['calls']}",
        f"- Shartnomalar: {summary['contracts']}",
        f"- Konversiya: {summary['conversion']}%"
    ]
    if report["employees"]:
        best = max(report["employees"], key=lambda employee: employee["total"])
        lines.append(f"- Eng faol xodim: {best['name']} ({best['total']} ta lead, {best['contracts']} ta shartnoma)")
    return "\n".join(lines)


def rule_answer(database, user, message):
    text = message.casefold().strip()
    leads = database.list_leads(user)
    now = datetime.now(APP_TIMEZONE)
    overdue = []
    upcoming = []
    for lead in leads:
        callback = lead.get("callback")
        if not callback or callback.get("done"):
            continue
        due = datetime.fromisoformat(f"{callback['date']}T{callback['time']}").replace(tzinfo=APP_TIMEZONE)
        (overdue if due <= now else upcoming).append((due, lead))
    overdue.sort(key=lambda item: item[0])
    upcoming.sort(key=lambda item: item[0])

    if any(term in text for term in ["kechik", "eslatma", "qayta aloqa", "qo‘ng‘iroq", "qongiroq"]):
        if overdue:
            return f"Vaqtida bajarilmagan {len(overdue)} ta qayta aloqa bor:\n" + "\n".join(lead_lines([lead for _, lead in overdue], True))
        if upcoming:
            return "Kechikkan qayta aloqa yo‘q. Eng yaqin rejalashtirilgan aloqalar:\n" + "\n".join(lead_lines([lead for _, lead in upcoming], True))
        return "Hozircha rejalashtirilgan qayta aloqa yo‘q. Lead tanlab, sana va vaqt belgilashingiz mumkin."

    if "bugun" in text and "lead" in text:
        today_leads = [lead for lead in leads if datetime.fromisoformat(lead["createdAt"]).astimezone(APP_TIMEZONE).date() == now.date()]
        if not today_leads:
            return "Bugun yangi lead kelmagan. Yangi lead qo‘shish yoki Sheets integratsiyasini tekshirish mumkin."
        return f"Bugun {len(today_leads)} ta lead keldi:\n" + "\n".join(lead_lines(today_leads))

    if any(term in text for term in ["hisobot", "natija", "konversiya", "statistika"]):
        return report_answer(database, user, text)

    if any(term in text for term in ["tavsiya", "nima qilish", "keyingi qadam", "reja"]):
        if overdue:
            return f"Avval {len(overdue)} ta kechikkan qayta aloqani bajaring. Eng eski lead: {overdue[0][1]['name']} — {overdue[0][1]['phone']}. So‘ng yangi leadlarni operatorlarga taqsimlang."
        unassigned = [lead for lead in leads if lead.get("ownerId") is None]
        if unassigned:
            return f"{len(unassigned)} ta lead operatorga biriktirilmagan. Avval shu leadlarni taqsimlang, so‘ng har biriga keyingi aloqa vaqtini belgilang."
        return "Bugungi leadlarni ko‘rib chiqing, har biriga keyingi aloqa vaqtini belgilang va shartnomaga yaqin leadlarni prioritet qiling."

    digits = "".join(character for character in text if character.isdigit())
    search_terms = ["top", "qidir", "haqida", "malumot", "mijoz", "lead"]
    if len(digits) >= 5 or any(term in text for term in search_terms):
        if len(digits) >= 5:
            query = digits
        else:
            query = text
            for term in search_terms:
                query = query.replace(term, " ")
            query = " ".join(query.split())
        if query:
            matches = [lead for lead in leads if query in "".join(character for character in lead["phone"] if character.isdigit()) or query in lead["name"].casefold() or query in lead["service"].casefold()]
            if matches:
                return f"{len(matches)} ta lead topildi:\n" + "\n".join(lead_lines(matches))
            return f"“{query}” bo‘yicha lead topilmadi. Ism yoki telefonni aniqroq yozing."

    if any(term in text for term in ["salom", "assalom", "qalay", "yordam"]):
        return "Salom! Men CRM yordamchisiman. “Bugungi leadlar”, “Kechikkan qayta aloqalar”, “Haftalik hisobot” yoki lead ismini/telefonini yozing."

    return "Savolni aniqroq yozing. Men lead qidiruvi, bugungi leadlar, kechikkan qayta aloqalar, hisobot va keyingi qadam tavsiyasini bera olaman."


def gemini_context(database, user):
    fields = ["id", "name", "phone", "stage", "owner", "service", "source", "intent", "createdAt", "callback"]
    leads = [{key: lead.get(key) for key in fields} for lead in database.list_leads(user, {"limit": 60})]
    report = database.report(user, "weekly")
    return json.dumps({"leads": leads, "weekly_summary": report["summary"]}, ensure_ascii=False)


def gemini_answer(database, user, message):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    prompt = (
        "You are Forever CRM assistant. Answer in Uzbek, clearly and concisely. "
        "Use the supplied CRM JSON only for factual answers about leads, operators, callbacks and reports. "
        "If the answer is missing from the data, say so honestly. Do not invent leads, dates, statuses or results.\n\n"
        f"CRM data: {gemini_context(database, user)}\n\nUser question: {message}"
    )
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 700}
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Goog-Api-Key": api_key},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())
    parts = result.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "\n".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise RuntimeError("Gemini bo‘sh javob qaytardi")
    return text


def answer(database, user, message):
    try:
        generated = gemini_answer(database, user, message)
        if generated:
            return generated
    except Exception as error:
        print(f"Gemini xatosi: {type(error).__name__}")
    return rule_answer(database, user, message)
