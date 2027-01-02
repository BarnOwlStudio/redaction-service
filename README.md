# Redaction Service

A small web service that replaces personal data in text with placeholders, so the text can be sent to a third party (such as an AI provider) without the personal data in it.

> **Early version: names, companies and addresses are regularly missed.** In 22 public council minutes, about 1 in 14 stayed visible (see [Current standings](#current-standings)). Do not rely on it for real personal data yet.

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
- Two things in a text can change. Half an emoji (from a text that was cut off) is not a valid character: it comes back as `�`. And accents get their normal form: `é` as one character, instead of an `e` and a separate accent. That looks the same, but a program that compares the texts can see the difference.
- To put the originals back later, use the mapping. The service does not do this for you, because each application decides for itself what may come back.
- A wrong request gets status 422. The answer says where and what is wrong, but never repeats your text: `{"detail": [{"type": "missing", "loc": ["body", "texts"], "msg": "Field required"}]}`

### When a request is refused

A refused request gets status 422 and this JSON, which any programming language can read:

```json
{
  "detail": [
    {
      "type": "unsupported_language",
      "loc": ["body", "texts"],
      "msg": "The language of the texts is not supported"
    }
  ]
}
```

- **Check `type` in your code, not `msg`:** the type stays the same, the message can change.
- **`unsupported_language`** means that the texts together are clearly in another language than English, Polish or Dutch. Names in them would stay visible, so nothing is redacted: treat the texts as "not safe to send".
- **Every other `type`** means that the request itself is wrong, for example `missing` if there is no `texts`.
- **Not every other language is noticed.** A short text ("Elektriker"), a list of names, one foreign paragraph in a long text, or a language that looks very much like one of ours (Afrikaans) goes through.

## What it redacts

| Type | Examples | Found by | Built |
|---|---|---|---|
| `EMAIL` | email addresses | regex | yes |
| `PHONE` | phone numbers | regex and a phone number library | yes |
| `ADDRESS` | streets with a house number, postcodes | regex | yes |
| `ADDRESS` | towns, other streets | NER | yes |
| `PERSON` | names of people | NER | yes |
| `COMPANY` | names of companies | NER | yes |

NER (Named Entity Recognition) is a language model that marks which words in a text are names. Target languages: English, Polish and Dutch.

## Current standings

How much personal data the service hides today: version 1.0.3. There are two measurements, and something is only hidden if every word of it is hidden. A name that appears five times counts five times.

### Our own documents

Eighteen short invented documents, six per language. They are [in this repo](tests/documents/README.md), so you can repeat this with [one command](#the-score).

| | Practice | Exam |
|---|---|---|
| People | 126 of 132 (**95%**) | 80 of 93 (**86%**) |
| Companies | 28 of 37 (**76%**) | 17 of 33 (**52%**) |
| Addresses | 44 of 47 (**94%**) | 20 of 30 (**67%**) |
| Emails | 8 of 8 | 21 of 21 |
| Phone numbers | 6 of 6 | 12 of 12 |
| Words hidden by mistake | 14 | 7 |

- **Practice** is a meeting, a form and a letter. We look at these documents when we make rules, so they score better than other texts.
- **Exam** is emails, a quote and quick notes. We only look at the score, so this is the more honest number.
- **Quick notes without capitals go wrong most often:** 19 of 30 people, 4 of 12 companies and 0 of 9 addresses are hidden there. In the emails and the quote it is 61 of 63, 13 of 21 and 20 of 21.
- **Dutch companies are the weakest point:** 6 of 21 are hidden, in all documents together.
- **It is a small test.** One or two names more or less say little.

### Public council minutes

| | English | Dutch | Polish | Total |
|---|---|---|---|---|
| People | 151 of 151 | 95 of 99 | 89 of 92 | **98%** |
| Companies | 18 of 21 | 32 of 44 | 4 of 4 | **78%** |
| Addresses | 67 of 79 | 37 of 42 | 58 of 61 | **89%** |
| Emails | 16 of 16 | 15 of 15 | 4 of 4 | **100%** |
| Phone numbers | not in the texts | 1 of 5 | not in the texts | **1 of 5** |

- **Measured on:** 1 to 2 pages from each of 22 public council minutes (11 English, 4 Dutch, 7 Polish). They contain real people, so they are not in this repo. Most of the emails were added by us.
- **How it counts:** towns count as addresses, schools and clubs as companies.
- **The same as in version 0.3.0 with the address rule:** the versions after that changed speed, memory and safety, not what is found.
- **Not final:** the right answers were marked by hand and still have to be checked by a second person.
- **Addresses were 70% before the address rule.** Still missed: names of houses and neighbourhoods ("Rose Cottage"), and a house number without its street ("my neighbour at number 29").
- **Phone numbers are hardly tested here.** The four that were missed are Dutch local numbers without an area code.
- **Also hidden by mistake:** 322 words in English, 66 in Dutch and 120 in Polish. Often titles ("Cllr") and words like "committee", but also the time "7.00pm".

### Rules that don't work for Polish

We tried these two and left them out, because they hid ordinary words:

- **The word after a title is a name:** also hid "Dyrektor" in "Pani Dyrektor" (8 words).
- **Find a Polish name with another ending:** also hid the ordinary word "Skarżący" (5 words). Together the two rules make each other worse: 16 words.

## Privacy rules

- **Nothing is stored, and no text is ever logged.** Not the input, not the result, not the mapping.
- **The mapping is personal data.** Never send it to a third party together with the redacted text, and don't keep it longer than you need it.
- **If a request fails, do not send the original text instead.** Treat it as "not safe to send".
- **Redaction is not perfect.** Names can be missed. Decide whether that risk is acceptable before using it with real data.
- **The service has no login.** Run it on a private network, never open to the internet.
- **The test page at `/docs` loads nothing from another website,** so no outside script can read what you paste there.

## Run it with Docker

This works on every computer. You need Docker Desktop (or Docker with Compose), and it has to be running.

```powershell
docker compose up service
```

Then open http://127.0.0.1:8000/docs to try it in the browser.

The first time, it builds the image, which downloads the language models (about 1.5 GB). Changes in `app/` are picked up by themselves.

The image itself listens on port 8000, or on the port in the environment variable `PORT`. Give it 3 GB of memory: it uses about 2.4 GB, almost all of it for the three models.

### Long texts and many requests

There is no maximum length. A long text is read in pieces, so it doesn't need more memory, but it does take longer:

| Characters in one text | Time |
|---|---|
| 57,000 | about 1 second |
| 200,000 | about 6 seconds |
| 400,000 | about 14 seconds |
| 1,200,000 | about 1 minute |

- **Requests take turns.** The models read one piece at a time, and after each piece the next request in the queue gets a turn. So a short text doesn't wait for a whole long one, but a long text takes longer when it is busy.
- **Decide in your application how long you wait,** and how long a text may be there.
- **Many short texts are fast in one request:** 750 of them take about 1 second.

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
.venv\Scripts\python -m uvicorn app.main:app --reload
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
| `app/redaction/fair_lock.py` | The queue in which requests wait for the models |
| `app/redaction/detectors/` | Find personal data in a text: one file per method (regex, addresses, NER, repeats of a found name) |
| `app/redaction/detectors/addresses/` | What addresses look like: one file per country, and [how to add one](app/redaction/detectors/addresses/README.md) |
| `tests/` | The tests |
| `tests/score.py`, `tests/documents/` | The [score](#the-score): invented documents with the right answers, and the command that counts |
| `docs/decisions.md` | What was decided and why. What still has to be built is in the [issues](https://github.com/BarnOwlStudio/redaction-service/issues) |

Calls go one way: `main` → `redactor` → `detectors`. Nothing in `app/redaction/` imports from outside that folder, so the redaction does not depend on the API.

## Tests

```powershell
docker compose run --rm test
```

Without Docker, install `requirements-test.txt` instead of `requirements.txt`, and run `.venv\Scripts\python -m pytest`.

**After a change in one of the requirements files,** add `--build`, otherwise Docker keeps using the old libraries: `docker compose run --rm --build test`.

Use only invented names, addresses and phone numbers in tests and examples.

### The score

Shows how much personal data the service hides in our own documents, and how many words it hides by mistake:

```powershell
docker compose run --rm test python -m tests.score
```

With `--details` you also see what goes wrong in the practice documents:

```powershell
docker compose run --rm test python -m tests.score --details
```

**A test fails if the score gets worse,** also on GitHub. What the marks in the documents mean, and how to add one, is in [`tests/documents/README.md`](tests/documents/README.md).

## Make a release

Merge a pull request into `main`. GitHub then runs the tests, builds the image, and stores it as `ghcr.io/barnowlstudio/redaction-service:<version>`.

The version goes up by itself. For a bigger step, put a label on the pull request **before you merge it**:

| Label | Use it for | After `v0.1.0` comes |
|---|---|---|
| none | a fix | `v0.1.1` |
| `minor` | something new | `v0.2.0` |
| `major` | a change that breaks the projects that use it | `v1.0.0` |

Nothing is released if the image would stay the same, for example when only the docs or the tests changed. A version is never replaced: a fix gets a new number.

## Newer versions

The base image, the GitHub Actions and all libraries have a fixed version, so they never change by themselves. For three things, **Dependabot tells you when there is a newer one:** the base image in the `Dockerfile`, the GitHub Actions, and `phonenumbers`, the library that knows which phone numbers exist. It looks once a month, and opens a pull request into `dev`.

1. Read in the pull request what changed.
2. **GitHub Actions:** the check on the pull request already runs with the new version of the actions in `ci.yml`.
3. **Phone number library:** that check runs all tests with the new version.
4. **Base image:** the check doesn't use Docker, so run the tests on the branch yourself: `docker compose run --rm --build test`.
5. Merge it. A new base image or library reaches the projects that use the service with the next release.

- **To get an email,** choose *Watch* at the top of the repository on GitHub.
- **To look right away,** for example after news about a security problem: *Insights* > *Dependency graph* > *Dependabot* > *Check for updates*.
- **Not included:** the other libraries and the language models in `requirements.txt`, and a step to a new Python such as 3.15. Look at those yourself now and then.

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
