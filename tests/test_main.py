from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_redact_endpoint_returns_the_redacted_texts_and_the_mapping():
    response = client.post("/v1/redact", json={"texts": ["Send a picture to +316 12341234", "Electrician"]})

    assert response.status_code == 200
    assert response.json() == {
        "texts": ["Send a picture to [PHONE_1]", "Electrician"],
        "mapping": {"[PHONE_1]": "+316 12341234"},
    }
