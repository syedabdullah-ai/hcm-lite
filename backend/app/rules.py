"""Shared business rules — used by REST services, dashboards and AI tools alike."""
from datetime import date, timedelta
from app.database import db

DEFAULTS = {
    "company_name": "",
    "office_start": "09:00",
    "grace_minutes": 15,
    "weekend": ["Sat", "Sun"],
    "office_lat": 0.0,
    "office_lng": 0.0,
    "radius_m": 150,
    "half_day_hours": 5,
}

async def get_settings() -> dict:
    s = await db.settings.find_one({})
    return {**DEFAULTS, **(s or {})}

async def holiday_dates() -> set:
    return {h["date"] async for h in db.holidays.find({}, {"date": 1})}

def is_weekend(d: date, weekend: list) -> bool:
    return d.strftime("%a") in weekend

async def working_days(start: date, end: date, weekend: list = None, holidays: set = None) -> int:
    """Count working days in [start, end], skipping weekends and public holidays."""
    if weekend is None:
        weekend = (await get_settings())["weekend"]
    if holidays is None:
        holidays = await holiday_dates()
    days, d = 0, start
    while d <= end:
        iso = d.isoformat()
        if not is_weekend(d, weekend) and iso not in holidays:
            days += 1
        d += timedelta(days=1)
    return days

def parse_date(s: str) -> date:
    return date.fromisoformat(s)
