"""Format the HA-local calendar date using bounded existing widget text."""
WEEKDAYS = {
    'en': ('MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY'),
    'de': ('MONTAG', 'DIENSTAG', 'MITTWOCH', 'DONNERSTAG', 'FREITAG', 'SAMSTAG', 'SONNTAG'),
    'fr': ('LUNDI', 'MARDI', 'MERCREDI', 'JEUDI', 'VENDREDI', 'SAMEDI', 'DIMANCHE'),
    'es': ('LUNES', 'MARTES', 'MIERCOLES', 'JUEVES', 'VIERNES', 'SABADO', 'DOMINGO'),
    'it': ('LUNEDI', 'MARTEDI', 'MERCOLEDI', 'GIOVEDI', 'VENERDI', 'SABATO', 'DOMENICA'),
    'nl': ('MAANDAG', 'DINSDAG', 'WOENSDAG', 'DONDERDAG', 'VRIJDAG', 'ZATERDAG', 'ZONDAG'),
    'pl': ('PONIEDZ.', 'WTOREK', 'SRODA', 'CZWARTEK', 'PIATEK', 'SOBOTA', 'NIEDZIELA'),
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
MONTHS = {
    'en': ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'),
    'de': ('JAN', 'FEB', 'MÄR', 'APR', 'MAI', 'JUN', 'JUL', 'AUG', 'SEP', 'OKT', 'NOV', 'DEZ'),
    'fr': ('JAN', 'FEV', 'MAR', 'AVR', 'MAI', 'JUN', 'JUL', 'AOU', 'SEP', 'OCT', 'NOV', 'DEC'),
    'es': ('ENE', 'FEB', 'MAR', 'ABR', 'MAY', 'JUN', 'JUL', 'AGO', 'SEP', 'OCT', 'NOV', 'DIC'),
    'it': ('GEN', 'FEB', 'MAR', 'APR', 'MAG', 'GIU', 'LUG', 'AGO', 'SET', 'OTT', 'NOV', 'DIC'),
    'nl': ('JAN', 'FEB', 'MRT', 'APR', 'MEI', 'JUN', 'JUL', 'AUG', 'SEP', 'OKT', 'NOV', 'DEC'),
    'pl': ('STY', 'LUT', 'MAR', 'KWI', 'MAJ', 'CZE', 'LIP', 'SIE', 'WRZ', 'PAZ', 'LIS', 'GRU'),
}
WEEK_PREFIXES = {'en': 'W', 'de': 'KW', 'fr': 'S', 'es': 'S', 'it': 'S', 'nl': 'W', 'pl': 'T'}


def month_fields(day, language="auto", ha_language="en"):
    if language == "auto":
        language = str(ha_language or "en").lower().replace("_", "-").split("-")[0]
    first, days = calendar.monthrange(day.year, day.month)
    return {"label": f"{MONTHS.get(language, MONTHS['en'])[day.month-1]} {day.year:04d}",
            "value": f"{day.day:02d}/{days:02d}",
            "unit": f"{WEEK_PREFIXES.get(language, 'W')} {day.isocalendar().week:02d}",
            "progress": first}
