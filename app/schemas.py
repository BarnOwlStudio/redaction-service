from pydantic import BaseModel

class RedactionRequest(BaseModel):
    texts: list[str]

class RedactionResponse(BaseModel):
    texts: list[str]
    mapping: dict[str, str]