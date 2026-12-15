"""Read the public launch notice, update log and download counter."""

import re
from datetime import date

from bs4 import BeautifulSoup


DATE = r"(?:(?P<year>\d{4})[年/.-])?(?P<month>\d{1,2})[月/.-](?P<day>\d{1,2})日?"
CLOCK = r"(?:(?P<period>凌晨|早上|上午|中午|下午|晚上|早|晚)?\s*(?P<hour>\d{1,2})(?:[:：](?P<minute>\d{2})|[点时](?:(?P<minutes>\d{1,2})分?)?))"
NOTICE = re.compile(r"上线时间\s*[:：]?\s*" + DATE + r"\s*" + CLOCK + "?")
EVENT = re.compile(
    DATE + r"(?:\s*\([^)]*\))?\s*" + CLOCK + r"?\s*"
    r"(?:移动[、与和]PC端同步|提前开服|正式开服|正式|同步)?(?:上线|开服|首发)[！!。\s]*$"
)
COUNT = r"\d[\d,]*(?:\.\d+)?\s*[万亿]?"


def _event_time(match: re.Match, reference: date | None = None) -> str | None:
    year = match["year"]
    if not year and not reference:
        return None
    try:
        day = date(int(year) if year else reference.year, int(match["month"]), int(match["day"]))
        if not year and reference and abs((day - reference).days) > 183:
            day = day.replace(year=day.year + (1 if day < reference else -1))
    except ValueError:
        return None
    if not match["hour"]:
        return day.isoformat()
    hour = int(match["hour"])
    if match["period"] in {"下午", "晚上", "晚", "中午"} and hour < 12:
        hour += 12
    minute = int(match["minute"] or match["minutes"] or 0)
    if hour > 23 or minute > 59:
        return None
    return f"{day.isoformat()} {hour:02d}:{minute:02d}"


def parse_haoyoukuaibao_fields(soup: BeautifulSoup) -> dict[str, object]:
    fields = {}
    preview = soup.find(string=re.compile(r"^\s*上线预告\s*$"))
    if preview:
        for block in list(preview.parents)[:4]:
            match = NOTICE.search(block.get_text(" ", strip=True))
            if match:
                launch = _event_time(match)
                if launch:
                    fields.update(launch_date_raw=launch, launch_status_raw="scheduled", launch_evidence_raw=match[0])
                    break

    if "launch_date_raw" not in fields:
        for row in soup.select("#gameUdLog li"):
            stamp, message = row.select_one("span"), row.select_one("p")
            if not stamp or not message:
                continue
            try:
                reference = date.fromisoformat(stamp.get_text(strip=True))
            except ValueError:
                continue
            for clause in re.split(r"[；;，,。]", message.get_text(" ", strip=True).replace("（", "(").replace("）", ")")):
                match = EVENT.search(clause)
                if not match or re.search(r"测试|联动|赛季|版本|皮肤|活动|福利|预下载|重新|回归", clause):
                    continue
                # A dated announcement is evidence of the event only when
                # the text confirms it happened, or explicitly schedules it.
                prefix = clause[:match.start()]
                prefix = prefix.strip()
                if re.fullmatch(r"(?:游戏)?(?:已定档|定档|官宣|游戏定档)?\s*将(?:于)?", prefix):
                    status = "scheduled"
                elif re.fullmatch(r"(?:游戏)?(?:现已|已)(?:于)?", prefix):
                    status = "released"
                else:
                    continue
                launch = _event_time(match, reference)
                if not launch:
                    continue
                if status == "released" or "launch_date_raw" not in fields:
                    fields.update(launch_date_raw=launch, launch_status_raw=status, launch_evidence_raw=clause.strip())
                if status == "released":
                    break
            if fields.get("launch_status_raw") == "released":
                break

    count = None
    for label in soup.find_all(string=re.compile(r"^\s*下载人数\s*$")):
        match = re.fullmatch(rf"({COUNT})\s*下载人数", label.parent.parent.get_text(" ", strip=True))
        if match:
            count = match[1]
            break
    if not count:
        # This duplicate summary belongs to the current game. Its rating
        # badge is separate from the text containing the download count.
        summary = soup.select_one(".GD-info .sp-info")
        if summary:
            value = " ".join(summary.find_all(string=True, recursive=False))
            match = re.search(rf"({COUNT})\s*下载人数", value)
            count = match[1] if match else None
    if count:
        fields["download_count_raw"] = re.sub(r"\s+", "", count)
        fields["download_or_heat_raw"] = fields["download_count_raw"] + "下载"
    return fields
