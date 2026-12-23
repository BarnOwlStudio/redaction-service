import re

from app.pii_match import PiiMatch

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def detect(text: str) -> list[PiiMatch]:
    matches = []

    for found in EMAIL.finditer(text):
        matches.append(PiiMatch("EMAIL", found.start(), found.end()))
    return matches