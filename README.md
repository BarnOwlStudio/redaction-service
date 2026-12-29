# Redaction Service

A small web service that replaces personal data in text with placeholders, so the text can be sent to a third party (such as an AI provider) without the personal data in it.

> **Early version: names, companies and addresses are regularly missed.** In our two invented test documents, about 1 in 8 stayed visible. Do not rely on it for real personal data yet.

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
| `ADDRESS` | towns, some streets | NER | yes |
| `PERSON` | names of people | NER | yes |
| `COMPANY` | names of companies | NER | yes |

NER (Named Entity Recognition) is a language model that marks which words in a text are names. Target languages: English, Polish and Dutch.

## Privacy rules

- **Nothing is stored, and no text is ever logged.** Not the input, not the result, not the mapping.
- **The mapping is personal data.** Never send it to a third party together with the redacted text, and don't keep it longer than you need it.
- **If a request fails, do not send the original text instead.** Treat it as "not safe to send".
- **Redaction is not perfect.** Names can be missed. Decide whether that risk is acceptable before using it with real data.
- **The service has no login.** Run it on a private network, never open to the internet.

## Run it with Docker

This works on every computer. You need Docker Desktop (or Docker with Compose), and it has to be running.

```powershell
docker compose up service
```

Then open http://127.0.0.1:8000/docs to try it in the browser.

The first time, it builds the image, which downloads the language models (about 1.5 GB). Changes in `app/` are picked up by themselves.

The image itself listens on port 8000, or on the port in the environment variable `PORT`. It needs about 3 GB of memory: the three models alone take 2.3 GB.

## Run it without Docker

On Windows this may not work, see [Windows blocks spaCy](#windows-blocks-spacy).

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

### Windows blocks spaCy

Does the service or do the tests stop with this error?

```text
ImportError: DLL load failed while importing cymem: An Application Control policy has blocked this file.
```

Then Smart App Control is on. This part of Windows 11 blocks program files that are not signed and that it does not know. spaCy, the library that finds names, needs such files (`cymem` is the first one). Installing it again does not help, and Windows cannot make an exception for one file.

**Solution: [run it with Docker](#run-it-with-docker), and the [tests](#tests) too.** The container runs Linux, so Windows does not check those files. You do not have to turn off Smart App Control.

## Project structure

| Path | What it does |
|---|---|
| `app/main.py` | The web endpoint |
| `app/schemas.py` | The request and response |
| `app/redaction/redactor.py` | Combines what the detectors found and puts in the placeholders |
| `app/redaction/detectors/` | Find personal data in a text: one file per method (regex, NER, repeats of a found name) |
| `tests/` | The tests |
| `docs/decisions.md` | What was decided and why, and what still has to be built |

Calls go one way: `main` → `redactor` → `detectors`. Nothing in `app/redaction/` imports from outside that folder, so the redaction does not depend on the API.

## Tests

```powershell
docker compose run --rm test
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

## Language models

The image contains these models from [spaCy](https://github.com/explosion/spacy-models). They are not covered by the license of this project, but by their own:

| Model | Language | License |
|---|---|---|
| [`en_core_web_lg`](https://github.com/explosion/spacy-models/releases/tag/en_core_web_lg-3.8.0) 3.8.0 | English | MIT |
| [`pl_core_news_lg`](https://github.com/explosion/spacy-models/releases/tag/pl_core_news_lg-3.8.0) 3.8.0 | Polish | GNU GPL 3.0 |
| [`nl_core_news_lg`](https://github.com/explosion/spacy-models/releases/tag/nl_core_news_lg-3.8.0) 3.8.0 | Dutch | CC BY-SA 4.0 |

## License

Copyright 2026 BarnOwlStudio. Licensed under the [GNU General Public License, version 3](LICENSE) (GPL-3.0-only).

You may use, read, change and share it, also commercially. If you share it or your changed version, you have to do that under the same license and include the source code. There is no warranty.
