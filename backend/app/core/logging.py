import logging
import re

# Masque les secrets susceptibles d'apparaître dans les journaux.
_PATTERNS = [
    (re.compile(r"dak_(live|test)_[A-Za-z0-9_\-]+"), "dak_\\1_[MASQUÉ]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"), "\\1[MASQUÉ]"),
    (re.compile(r"(?i)(password|secret|token)(['\"]?\s*[:=]\s*['\"]?)[^\s,'\"}]+"), "\\1\\2[MASQUÉ]"),
]


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for pattern, replacement in _PATTERNS:
            message = pattern.sub(replacement, message)
        record.msg = message
        record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
