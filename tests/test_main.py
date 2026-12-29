import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PRIVATE = "Call Gary Mason on 07700 900412"


def test_redact_endpoint_returns_the_redacted_texts_and_the_mapping():
    response = client.post("/v1/redact", json={"texts": ["Send a picture to +316 12341234", "Electrician"]})

    assert response.status_code == 200
    assert response.json() == {
        "texts": ["Send a picture to [PHONE_1]", "Electrician"],
        "mapping": {"[PHONE_1]": "+316 12341234"},
    }


def test_half_an_emoji_does_not_stop_the_request():
    response = client.post("/v1/redact", content=r'{"texts": ["Call 07700 900412 \ud83d", "It was fine \ud83d\ude00"]}',
                           headers={"Content-Type": "application/json"})

    assert response.status_code == 200
    assert response.json()["texts"] == ["Call [PHONE_1] \ufffd", "It was fine \U0001f600"]


def test_a_rejected_request_says_where_and_what_is_wrong():
    response = client.post("/v1/redact", json={"texts": ["Electrician", 5]})

    assert response.status_code == 422
    assert response.json() == {
        "detail": [{"type": "string_type", "loc": ["body", "texts", 1], "msg": "Input should be a valid string"}],
    }


@pytest.mark.parametrize("body", [
    pytest.param(json.dumps({"text": PRIVATE}), id="wrong field name"),
    pytest.param(json.dumps({"texts": PRIVATE}), id="one text instead of a list"),
    pytest.param(json.dumps({"texts": [[PRIVATE]]}), id="list in the list"),
    pytest.param(json.dumps({"texts": {PRIVATE: PRIVATE}}), id="text as a key"),
    pytest.param(json.dumps(PRIVATE), id="only a text"),
    pytest.param('{"texts": ["' + PRIVATE, id="broken JSON"),
    # Half an emoji can't be sent back. The error message then crashed, and the crash put the text in the log.
    pytest.param('{"texts": "' + PRIVATE + r' \ud83d"}', id="half an emoji"),
])
def test_a_rejected_request_never_repeats_the_text(body, caplog, capfd):
    caplog.set_level("DEBUG")

    response = client.post("/v1/redact", content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    printed = capfd.readouterr()
    for place in (response.text, caplog.text, printed.out, printed.err):
        assert "Mason" not in place
        assert "900412" not in place
