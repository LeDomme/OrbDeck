"""Bounded text presentation options; legacy layouts retain their exact defaults."""

TEXT_ALIGNMENTS = ("center", "left", "right")
TEXT_SIZES = ("auto", "medium", "small")
TEXT_LINES = ("1", "2", "3", "4")
MARQUEE_MODES = ("auto", "always", "off")
MARQUEE_SPEEDS = ("slow", "normal", "fast")

_TEXT_OPTIONS = {
    "text": {
        "text_alignment": (TEXT_ALIGNMENTS, "center"),
        "text_size": (TEXT_SIZES, "auto"),
        "text_max_lines": (TEXT_LINES, "4"),
    },
    "span_text": {
        "text_alignment": (TEXT_ALIGNMENTS, "center"),
        "marquee_mode": (MARQUEE_MODES, "auto"),
        "marquee_speed": (MARQUEE_SPEEDS, "normal"),
    },
}


def text_format_defaults(kind):
    return {key: default for key, (_, default) in _TEXT_OPTIONS.get(kind, {}).items()} if isinstance(kind, str) else {}


def has_text_format(config):
    return any(key in config for key in text_format_defaults(config.get("kind")))


def text_form_options(config):
    """Emit the complete optional field group only for formatted saved text."""
    if not has_text_format(config):
        return {}
    return {key: config.get(key, default)
            for key, default in text_format_defaults(config.get("kind")).items()}


def normalize_text_format(kind, data):
    """Keep only non-default options; reject malformed values before storage."""
    result = {}
    for key, (choices, default) in _TEXT_OPTIONS.get(kind, {}).items():
        value = data.get(key, default)
        if not isinstance(value, str) or value not in choices:
            return None
        if value != default:
            result[key] = value
    return result


def text_layout_progress(config):
    """The existing kind-specific progress field encodes 36 bounded layouts."""
    alignment = TEXT_ALIGNMENTS.index(config.get("text_alignment", "center"))
    size = TEXT_SIZES.index(config.get("text_size", "auto"))
    lines = int(config.get("text_max_lines", "4"))
    return -1 if (alignment, size, lines) == (0, 0, 4) else alignment * 12 + size * 4 + lines - 1


def marquee_progress(config):
    """The normal legacy step remains 500 ms; codes 0..2 enable other speeds."""
    speed = config.get("marquee_speed", "normal")
    return MARQUEE_SPEEDS.index(speed)
