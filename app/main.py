from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import RedactionRequest, RedactionResponse
from app.redaction.redactor import redact

app = FastAPI()

@app.exception_handler(RequestValidationError)
def rejected_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Says where and what is wrong in a rejected request. FastAPI also repeats the input by default,
    but that can be personal data, and callers often log error messages."""

    # Only the fields we name here, so a new version of FastAPI can't add one that repeats the text.
    problems = [{"type": e["type"], "loc": e["loc"], "msg": e["msg"]} for e in error.errors()]

    return JSONResponse(status_code=422, content={"detail": problems})

@app.post("/v1/redact")
def redact_endpoint (request: RedactionRequest) -> RedactionResponse:

    results = redact(request.texts)

    return RedactionResponse(texts= results.texts, mapping= results.mapping)
