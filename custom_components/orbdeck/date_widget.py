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
