from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi_offline import FastAPIOffline

from app.schemas import RedactionRequest, RedactionResponse
from app.redaction.redactor import redact
from app.redaction.unsupported_language_error import UnsupportedLanguageError

# The same as FastAPI(), but the page at /docs gets its scripts from us instead of from another website: people paste
# text on that page. /redoc is a second page with the same information, so it is off.
app = FastAPIOffline(redoc_url=None)

@app.exception_handler(RequestValidationError)
def rejected_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Says where and what is wrong in a rejected request. FastAPI also repeats the input by default,
    but that can be personal data, and callers often log error messages."""

    # Only the fields we name here, so a new version of FastAPI can't add one that repeats the text.
    problems = [{"type": e["type"], "loc": e["loc"], "msg": e["msg"]} for e in error.errors()]

    return JSONResponse(status_code=422, content={"detail": problems})

@app.exception_handler(UnsupportedLanguageError)
def unsupported_language(request: Request, error: UnsupportedLanguageError) -> JSONResponse:
    """Refuses the request, because names in another language would stay visible. It looks like every other 422.
    Callers in any programming language check the type, so that must stay the same; the message can change."""
    problem = {
        "type": "unsupported_language",
        "loc": ["body", "texts"],
        # No list of languages: it would have to change with every new one
        "msg": "The language of the texts is not supported",
    }

    return JSONResponse(status_code=422, content={"detail": [problem]})

@app.post("/v1/redact")
def redact_endpoint (request: RedactionRequest) -> RedactionResponse:

    results = redact(request.texts)

    return RedactionResponse(texts= results.texts, mapping= results.mapping)
