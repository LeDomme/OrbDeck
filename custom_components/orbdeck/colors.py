"""Widget accent colors, compatible with named legacy firmware colors."""
import re

NAMED_RGB = {
    "teal": "#35D6CA", "green": "#67E878", "amber": "#FFB030",
    "red": "#FF5252", "blue": "#62ACFF", "white": "#EEEEEE",
}


def normalize_color(value):
    """Accept old names, #RRGGBB, or a native HA RGB selector array."""
    if isinstance(value, str):
        if value in NAMED_RGB:
            return value
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            return None
        value = value.upper()
    elif isinstance(value, (tuple, list)) and len(value) == 3 and all(
        type(channel) is int and 0 <= channel <= 255 for channel in value
    ):
        value = "#{:02X}{:02X}{:02X}".format(*value)
    else:
        return None
    return next((name for name, rgb in NAMED_RGB.items() if rgb == value), value)


def rgb_array(value):
    color = normalize_color(value) or "teal"
    rgb = NAMED_RGB.get(color, color)
    return [int(rgb[i:i+2], 16) for i in (1, 3, 5)]


def legacy_color(value):
    """Nearest old palette color; never send unsupported hex to old firmware."""
    color = normalize_color(value) or "teal"
    if color in NAMED_RGB:
        return color
    rgb = rgb_array(color)
    return min(NAMED_RGB, key=lambda name: sum(
        (a-b)**2 for a, b in zip(rgb, rgb_array(name))
    ))
