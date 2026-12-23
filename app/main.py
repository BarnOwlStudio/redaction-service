from fastapi import FastAPI

from app.schemas import RedactionRequest, RedactionResponse
from app.redaction.redactor import redact

app = FastAPI()

@app.post("/v1/redact")
def redact_endpoint (request: RedactionRequest) -> RedactionResponse:

    results = redact(request.texts)

    return RedactionResponse(texts= results.texts, mapping= results.mapping)