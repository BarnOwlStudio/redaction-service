from dataclasses import dataclass

@dataclass(frozen=True)
class PiiMatch:
    type: str
    start: int
    end: int