from dataclasses import dataclass


@dataclass(frozen=True)
class RedactionResult:
    texts: list[str]
    mapping: dict[str, str]  # placeholder -> original