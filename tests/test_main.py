import json
import re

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


def test_another_language_is_refused_with_a_fixed_code():
    text = "Der Kunde Gary Mason hat am Montag angerufen und gesagt, dass die Küche noch nicht fertig ist."

    response = client.post("/v1/redact", json={"texts": [text]})

    # Callers check the type, so it must never change. The answer never repeats the text.
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {
        "detail": [{
            "type": "unsupported_language",
            "loc": ["body", "texts"],
            "msg": "The language of the texts is not supported",
        }],
    }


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


@pytest.mark.parametrize("text, status", [
    pytest.param("Gary Mason called on Monday. Mail him at kev@example.com or call 07700 900412.", 200, id="redacted"),
    pytest.param("Der Kunde Gary Mason (kev@example.com, 07700 900412) hat am Montag angerufen und gesagt, dass die "
                 "Küche noch nicht fertig ist.", 422, id="refused because of the language"),
])
def test_a_request_leaves_nothing_in_the_log(text, status, caplog, capfd):
    # One forgotten print() while looking for a bug is enough to put personal data in the log
    caplog.set_level("DEBUG")

    response = client.post("/v1/redact", json={"texts": [text]})

    assert response.status_code == status
    printed = capfd.readouterr()
    for place in (caplog.text, printed.out, printed.err):
        assert "Mason" not in place
        assert "kev@" not in place
        assert "900412" not in place


def test_the_docs_page_uses_nothing_from_another_website():
    # People paste text on this page, and a script from another website could read it
    page = client.get("/docs")
    files = re.findall(r'(?:src|href)="([^"]*)"', page.text)

    assert page.status_code == 200
    # Every address of another website has // in it
    assert "//" not in page.text
    assert [file.split(".")[-1] for file in files] == ["css", "png", "js"]
    assert [client.get(file).status_code for file in files] == [200, 200, 200]


def test_there_is_no_second_docs_page():
    # FastAPI makes this one by itself, also with a script from another website
    assert client.get("/redoc").status_code == 404
