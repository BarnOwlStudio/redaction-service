from fastapi import FastAPI

from app.schemas import RedactionRequest, RedactionResponse

app = FastAPI()

@app.post("/v1/redact")
def redact (request: RedactionRequest) -> RedactionResponse:
    return RedactionResponse(texts= request.texts, mapping= {})