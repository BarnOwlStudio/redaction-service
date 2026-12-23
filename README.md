# Redaction Service

A small web service that replaces personal data in text with placeholders, so the text can be sent to a third party (such as an AI provider) without the personal data in it.

> **Early version: only emails and phone numbers are redacted, not names, companies or addresses.** Do not rely on it for real personal data yet.

## How it works

You send one or more texts. You get back the same texts with placeholders, plus a mapping from each placeholder to the original.

`POST /v1/redact`

```json
{ "texts": ["Call Gary Mason on 01632 960918"] }
```

```json
{
  "texts": ["Call [PERSON_1] on [PHONE_1]"],
  "mapping": {
    "[PERSON_1]": "Gary Mason",
    "[PHONE_1]": "01632 960918"
  }
}
```

- All texts in one request share the same placeholders: the same name gets the same placeholder everywhere.
- To put the originals back later, use the mapping. The service does not do this for you, because each application decides for itself what may come back.

## What it redacts

| Type | Examples | Found by | Built |
|---|---|---|---|
| `EMAIL` | email addresses | regex | yes |
| `PHONE` | phone numbers | regex and a phone number library | yes |
| `ADDRESS` | postcodes | regex | no |
| `ADDRESS` | streets, towns | NER | no |
| `PERSON` | names of people | NER | no |
| `COMPANY` | names of companies | NER | no |

NER (Named Entity Recognition) is a language model that marks which words in a text are names. Target languages: English and Polish.

## Privacy rules

- **Nothing is stored, and no text is ever logged.** Not the input, not the result, not the mapping.
- **The mapping is personal data.** Never send it to a third party together with the redacted text, and don't keep it longer than you need it.
- **If a request fails, do not send the original text instead.** Treat it as "not safe to send".
- **Redaction is not perfect.** Names can be missed. Decide whether that risk is acceptable before using it with real data.
- **The service has no login.** Run it on a private network, never open to the internet.

## Run it locally

You need Python 3. The commands are for Windows PowerShell; on macOS and Linux, use `.venv/bin/` instead of `.venv\Scripts\`.

Create the virtual environment and install the libraries:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Start the service:

```powershell
.venv\Scripts\fastapi dev app/main.py
```

Then open http://127.0.0.1:8000/docs to try it in the browser.

## Run it with Docker

```powershell
docker build -t redaction-service .
docker run --rm -p 127.0.0.1:8000:8000 redaction-service
```

It listens on port 8000, or on the port in the environment variable `PORT`.

## Project structure

| Path | What it does |
|---|---|
| `app/main.py` | The web endpoint |
| `app/schemas.py` | The request and response |
| `app/redaction/redactor.py` | Combines what the detectors found and puts in the placeholders |
| `app/redaction/detectors/` | Find personal data in a text: one file per method (regex, NER) |
| `tests/` | The tests |
| `docs/decisions.md` | What was decided and why, and what still has to be built |

Calls go one way: `main` → `redactor` → `detectors`. Nothing in `app/redaction/` imports from outside that folder, so the redaction does not depend on the API.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

Use only invented names, addresses and phone numbers in tests and examples.

## Make a release

Merge a pull request into `main`. GitHub then runs the tests, builds the image, and stores it as `ghcr.io/barnowlstudio/redaction-service:<version>`.

The version goes up by itself. For a bigger step, put a label on the pull request **before you merge it**:

| Label | Use it for | After `v0.1.0` comes |
|---|---|---|
| none | a fix | `v0.1.1` |
| `minor` | something new | `v0.2.0` |
| `major` | a change that breaks the projects that use it | `v1.0.0` |

Nothing is released if the image would stay the same, for example when only the docs or the tests changed. A version is never replaced: a fix gets a new number.

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): you may read, use and change it for any noncommercial purpose, without any warranty.

Commercial use is not allowed, and that includes using it as a part of a paid product or service. Want to use it commercially? Open an issue to ask for permission.
