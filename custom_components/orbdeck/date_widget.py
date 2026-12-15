"""Format the HA-local calendar date using bounded existing widget text."""
WEEKDAYS = {
    "en": ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"),
    "de": ("MONTAG", "DIENSTAG", "MITTWOCH", "DONNERSTAG", "FREITAG", "SAMSTAG", "SONNTAG"),
}


def date_fields(day, language="auto", ha_language="en"):
    """Return a sensor payload without numeric conversion or an entity."""
    if language == "auto":
        language = str(ha_language or "en").lower().replace("_", "-").split("-")[0]
    return {"label": WEEKDAYS.get(language, WEEKDAYS["en"])[day.weekday()],
            "value": f"{day.day:02d}.{day.month:02d}.",
            "unit": f"{day.year:04d}"}

# A compact month payload fits the existing label/value/unit fields.
import calendar

DATE_VIEWS = ("full", "month")
MONTHS = {"en": ("JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"),
          "de": ("JAN","FEB","MÄR","APR","MAI","JUN","JUL","AUG","SEP","OKT","NOV","DEZ")}


def month_fields(day, language="auto", ha_language="en"):
    if language == "auto":
        language = str(ha_language or "en").lower().replace("_", "-").split("-")[0]
    first, days = calendar.monthrange(day.year, day.month)
    return {"label": f"{MONTHS.get(language, MONTHS['en'])[day.month-1]} {day.year:04d}",
            "value": f"{day.day:02d}/{days:02d}",
            "unit": f"{'KW' if language == 'de' else 'W'} {day.isocalendar().week:02d}",
            "progress": first}
