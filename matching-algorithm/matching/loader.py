"""
Load data in the 1DGR schema shape (the files in data/sample) into the engine's models.

This is the only module that knows field names. When real 1DGR data arrives through
an export or API, replace or extend this module; the scoring code does not change.

Fields that are not in the 1DGR ERD are read from `proposed_*` columns first, then
from the plain name, so either works.

Schema 11.12 (work_preference, residency labels, FCRA dates, pay_min/pay_max, availability_date) is mapped below; older exports still load.
"""

from __future__ import annotations
import csv
import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional

from .config import MatchConfig
from .models import Candidate, Company, Dataset, EducationEntry, Job, WorkEntry
from .normalize import parse_date, parse_days

TABLES = ["users", "student_profiles", "student_higher_education", "company_profiles", "job_postings", "expected_matches"]

_HOURS_PER_YEAR = MatchConfig().hours_per_year
_ARRANGEMENTS = {"remote", "hybrid", "on-site", "onsite", "on site"}


# ------------------------------------------------------------------ reading files
def _decode(v: Any) -> Any:
    """CSV cells arrive as strings: decode JSON lists/objects, booleans, numbers, blanks."""
    if not isinstance(v, str):
        return v
    s = v.strip()
    if s == "":
        return None
    if s[0] in "[{":
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return s
    if s in ("true", "false"):
        return s == "true"
    return s


def _read_table(folder: Path, name: str) -> list[dict]:
    for sub in ("json", "", "csv"):
        base = folder / sub if sub else folder
        jp, cp = base / f"{name}.json", base / f"{name}.csv"
        if jp.exists():
            return json.loads(jp.read_text(encoding="utf-8"))
        if cp.exists():
            with open(cp, newline="", encoding="utf-8") as fh:
                return [{k: _decode(v) for k, v in row.items()} for row in csv.DictReader(fh)]
    # Fallback: a suffixed export such as student_profiles_1000.csv sitting in the folder itself.
    for cp in sorted(folder.glob(f"{name}_*.csv")):
        with open(cp, newline="", encoding="utf-8") as fh:
            return [{k: _decode(v) for k, v in row.items()} for row in csv.DictReader(fh)]
    return []


def _first(row: dict, *names, default=None):
    for n in names:
        if n in row and row[n] not in (None, ""):
            return row[n]
    return default


def _list(v) -> list:
    if v is None or v == "":
        return []
    if isinstance(v, str):
        v = _decode(v)
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
    return list(v) if isinstance(v, (list, tuple)) else [v]


def _bool(v) -> Optional[bool]:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("true", "1", "yes", "y")


def _num(v) -> Optional[float]:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _names(items) -> list[str]:
    """Lists may hold strings or {'name': ...} objects (awards, certifications)."""
    out = []
    for x in _list(items):
        out.append((x.get("name") or x.get("title") or "") if isinstance(x, dict) else str(x))
    return [x for x in out if x]


def _has_arrangement(text: str) -> bool:
    return any(p.strip().lower() in _ARRANGEMENTS for p in (text or "").split(","))


def _arrangement_and_employment(row: dict) -> tuple[str, str]:
    wt, wp = row.get("work_type") or "", row.get("work_preference") or ""
    if _has_arrangement(wp) and not _has_arrangement(wt):
        return wp, wt
    return wt, wp


def _residency(v) -> Optional[str]:
    s = (str(v) if v is not None else "").strip()
    if not s:
        return None
    low = s.lower()
    if low.upper() in ("CITIZEN", "PERMANENT_RESIDENT", "VISA_HOLDER", "OTHER"):
        return low.upper()
    if "prefer not" in low:
        return None
    if "permanent resident" in low or "green card" in low:
        return "PERMANENT_RESIDENT"
    if "not authorized" in low:
        return "OTHER"
    if "no sponsorship" in low:
        return "CITIZEN"
    if "sponsorship" in low:
        return "VISA_HOLDER"
    return "OTHER"


def _job_search_status(v) -> Optional[str]:
    s = (str(v) if v is not None else "").strip()
    return s.replace("_", " ").lower() if s else None


def _fcra(row: dict) -> Optional[bool]:
    cols = [c for c in ("fcra_disclosure_accepted_at", "fcra_disclosure_accepted_version") if c in row]
    if cols:
        return any(row.get(c) not in (None, "") for c in cols)
    return _bool(_first(row, "proposed_fcra_consent", "fcra_consent"))


def _annual(pay_type, value) -> Optional[float]:
    v = _num(value)
    if v is None:
        return None
    t = (pay_type or "").strip().lower()
    if t == "hourly" or (t == "contract" and v < 1000):
        return v * _HOURS_PER_YEAR
    return v


def _money(x: float) -> str:
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def _pay_text(pay_type, lo, hi) -> str:
    lo, hi = _num(lo), _num(hi)
    if lo is None and hi is None:
        return ""
    t = (pay_type or "").strip().lower()
    top = hi if hi is not None else lo
    unit = "per hour" if t == "hourly" or (t != "salary" and top < 1000) else "per year"
    if lo is not None and hi is not None and lo != hi:
        return f"${_money(lo)} - ${_money(hi)} {unit}"
    if hi is None:
        return f"${_money(lo)}+ {unit}"
    return f"${_money(top)} {unit}"


_PRESET_AVAILABILITY = {"less than a week": "ASAP", "1+ week": "Within 1 week",
                        "2+ weeks": "Within 2 weeks", "30+ days": "Within 1 month"}


def _availability(row: dict) -> str:
    d = row.get("availability_date")
    if d not in (None, ""):
        return str(d)[:10]
    s = str(row.get("availability_period") or "").strip()
    low = s.lower()
    if low in _PRESET_AVAILABILITY:
        return _PRESET_AVAILABILITY[low]
    return re.sub(r"^after\s+", "", s, flags=re.I)      # "After March 2027" -> "March 2027"


def _experience(row: dict) -> str:
    exp = row.get("experience")
    if exp:
        return exp
    items = [i for i in _list(row.get("industry_experience")) if isinstance(i, dict)]
    years = [y for y in (_num(i.get("minYears")) for i in items) if y is not None]
    if not years:
        return ""
    y = max(years)
    return "NO_EXPERIENCE" if y <= 0 else "1_2_YEARS" if y < 3 else "3_5_YEARS" if y < 5 else "5_PLUS_YEARS"


def _posting_status(row: dict) -> str:
    status = (row.get("status") or "open").strip()
    if status.lower() == "active":
        return "unlisted" if _bool(row.get("is_unlisted")) else "open"
    return status


def _split_posting_work_type(raw: str) -> tuple[str, str]:
    parts = [p.strip() for p in re.split(r"\s*[·•]\s*", raw or "")]
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", raw or ""


# ------------------------------------------------------------------ mapping
def _candidate(row: dict, edu: list[EducationEntry]) -> Candidate:
    first = _first(row, "preferred_name", "legal_first_name", default="")
    work = []
    for w in _list(row.get("work_history")):
        if not isinstance(w, dict):
            continue
        # Schema 11.12 uses jobTitle / dateStarted / dateEnded / ongoing; older exports use title / start / end.
        start, end = _first(w, "start", "dateStarted"), _first(w, "end", "dateEnded")
        end_raw = str(end or "").strip().lower()
        ongoing = _bool(w.get("ongoing"))
        work.append(WorkEntry(title=_first(w, "title", "jobTitle", default=""), description=w.get("description") or "",
                              start=parse_date(start), end=parse_date(end),
                              is_current=ongoing if ongoing is not None else end_raw in ("present", "current", "")))
    arrangement, employment = _arrangement_and_employment(row)
    # Schema 11.12 has no certifications column: they are awards entries with type "certification".
    certs = _first(row, "proposed_certifications", "certifications")
    if certs is None:
        certs = [a for a in _list(row.get("awards")) if isinstance(a, dict) and a.get("type") == "certification"]
    target = _annual(row.get("pay_type"), row.get("pay_min"))
    if target is None:
        target = _num(row.get("target_compensation"))
    return Candidate(
        profile_id=row["profile_id"], user_id=row["user_id"],
        display_name=f"{first} {row.get('legal_last_name') or ''}".strip(),
        open_to_work=_bool(row.get("open_to_work_status")),
        job_search_status=_job_search_status(_first(row, "proposed_job_search_status", "job_search_status")),
        fcra_consent=_fcra(row),
        residency=_residency(row.get("residency")),
        bio=row.get("bio") or "",
        location=row.get("location") or "",
        willing_to_relocate=_bool(_first(row, "proposed_willing_to_relocate", "willing_to_relocate")),
        work_type=arrangement,
        employment_type=employment,
        target_compensation=target,
        availability=_availability(row),
        experience=_experience(row),
        highest_education=row.get("highest_education") or "",
        education=edu,
        industry_interests=_list(row.get("industry_interests")),
        core_values=_list(row.get("core_values")),
        hard_skills=_list(row.get("hard_skills")),
        soft_skills=_list(row.get("soft_skills")),
        languages=_list(row.get("languages")),
        certifications=_names(certs),
        achievements=_names(row.get("achievements")),
        awards=_names(row.get("awards")),
        target_roles=_list(row.get("target_roles")),
        work_history=work,
    )


def _company(row: dict) -> Company:
    locs = []
    for l in _list(row.get("locations")):
        if isinstance(l, dict):
            locs.append(", ".join(x for x in (l.get("city"), l.get("state")) if x))
        elif l:
            locs.append(str(l))
    return Company(user_id=row["user_id"], name=row.get("company_name") or "", industry=row.get("industry") or "",
                   headquarters=row.get("headquarters") or "", locations=locs,
                   core_values=_list(row.get("core_values")),
                   mission_statement=row.get("mission_statement") or "", why_us=row.get("why_us") or "",
                   created_at=str(row.get("created_at") or ""))


def _job(row: dict) -> Job:
    req = row.get("application_requirements") or {}
    if isinstance(req, str):
        req = _decode(req) or {}
    types, arrangements = _split_posting_work_type(row.get("work_type") or "")
    employment = types or _first(row, "proposed_employment_type", "employment_type", default="")
    salary = _pay_text(row.get("pay_type"), row.get("pay_min"), row.get("pay_max")) or str(row.get("salary") or "")
    start = parse_date(_first(row, "hire_by_date", "proposed_start_date", "start_date"))
    time_to_fill = parse_days(row.get("time_to_fill"))
    if _bool(row.get("is_asap")) and start is None:
        time_to_fill = 0
    return Job(
        id=row["id"], company_id=row["company_id"], title=row.get("title") or "",
        description=row.get("description") or "", salary_text=salary,
        location=row.get("location") or "", work_type=arrangements,
        employment_type=employment,
        is_relocation_covered=_bool(row.get("is_relocation_covered")),
        skills=_list(row.get("skills")),
        status=_posting_status(row), is_paused=bool(_bool(row.get("is_paused"))),
        posted_date=parse_date(row.get("posted_date")),
        time_to_fill_days=time_to_fill,
        start_date=start,
        min_education=req.get("min_education"),
        required_languages=_list(req.get("required_languages") or req.get("languages_required")),
        required_certifications=_names(req.get("required_certifications") or req.get("certifications_required")),
        requires_us_work_authorization=_bool(req.get("us_work_authorization_required")) is not False,
        sponsorship_available=bool(_bool(req.get("sponsorship_available"))),
        job_level=[str(x) for x in _list(row.get("job_level"))],
    )


def load_dataset(path: str | Path) -> Dataset:
    """`path` is a folder containing json/ and/or csv/ subfolders (like data/sample), or the files directly."""
    folder = Path(path)
    t = {name: _read_table(folder, name) for name in TABLES}
    if not t["student_profiles"] or not t["job_postings"]:
        raise FileNotFoundError(f"No student_profiles or job_postings found under {folder}")
    edu_by_user: dict[str, list[EducationEntry]] = {}
    for e in t["student_higher_education"]:
        edu_by_user.setdefault(e["user_id"], []).append(EducationEntry(
            level=e.get("education_level"), field_of_study=e.get("field_of_study") or "",
            graduation_year=int(e["graduation_year"]) if e.get("graduation_year") else None,
            institution=e.get("university_label") or ""))
    candidates = {r["profile_id"]: _candidate(r, edu_by_user.get(r["user_id"], [])) for r in t["student_profiles"]}
    companies = {r["user_id"]: _company(r) for r in t["company_profiles"]}
    jobs = {r["id"]: _job(r) for r in t["job_postings"]}
    return Dataset(candidates=candidates, companies=companies, jobs=jobs, expected=t["expected_matches"])
