# Decisions

What was decided, why, and what still has to be built. How to use the service is in the [README](../README.md).

**Last updated:** 2026-12-23

## 1. One service does all the redacting

Finding, merging overlaps and putting in the placeholders all happen here. A caller gets safe text back and can't forget a step (such as emails). The service stays generic: it knows nothing about the applications that use it.

Putting the originals back is the caller's job, because each application decides for itself what may come back.

## 2. Placeholders

- **They carry their type:** `[PHONE_1]`, `[PERSON_2]`. So a caller can treat types differently.
- **One placeholder per exact text,** shared by all texts in one request. "Robert" and "Bob" get two: both are hidden, but the link between them is lost.
- **Never a placeholder that is already in the text.** A document can contain `[PERSON_1]` before we touch it; reusing it would put the wrong name back later. (Not built yet.)

## 3. When in doubt, redact, but keep dates

A missed phone number has already left the building; a wrongly hidden order number can be looked up. Dates are the exception: whoever reads the redacted text needs them, for example to work out deadlines.

## 4. How phone numbers are found

Two detectors, and anything either one finds is hidden:

| | Finds | Misses |
|---|---|---|
| **`phonenumbers`** (Google's libphonenumber), strictness `VALID` | Numbers with a country code from every country; local numbers of the countries in `REGIONS` | Numbers it considers invalid, such as typos; short local numbers |
| **Our regex** | 9 to 15 digits in any grouping, `123 45 67`, `555-1234` | Dots and slashes, short foreign formats |

- **No words like "tel" or "call".** That would need a list for every language.
- **Not `POSSIBLE`** (the library's looser setting): it hid 24 of 30 dates, prices and codes in our test.
- **Norway is not in `REGIONS`:** its rules matched more than half of random 8-digit numbers. Norwegian numbers with +47 are still found.
- **Dates are blanked out before the search.** Otherwise about a third of dates like `15.10.2026` look like a phone number in some country.

**Measured on random examples, 1,000 of each kind (2026-12-23).** The phone library also generated the numbers, so real documents will score lower.

| Hidden, as it should be | |
|---|---|
| With a country code, all countries | 100% |
| Local, countries in `REGIONS` | 100% |
| Local, other countries | about 65% |
| Six digits without spaces | about 6% |

| Kept, as it should be | |
|---|---|
| Dates, day or month first, full or short year | 100% |
| Range with short years and no spaces (`15.10.26-20.12.26`) | about 75% |
| Prices | 94 to 100% |
| Order numbers of 6 or 8 digits | 94 to 98% |
| Order numbers of 10 digits | 0%: they look exactly like a phone number |

## 5. Not a public service

There is no login, so it runs on a private network only. Each project runs its **own copy** next to its own application: private networks usually stop at the project, and data from different projects stays apart.

## 6. CI and releases

- **CI (built):** the tests run on every push to `main` or `dev` and on every pull request.
- **Releases (built, `release.yml`):** merging a pull request into `main` runs the tests again, builds a Docker image, tries it, and stores it on GitHub with a version number, for example `ghcr.io/barnowlstudio/redaction-service:1.2.0`. **From the first release, also while there is only one project.**
  - **Why an image:** it runs on any host that runs Docker, not only on Railway.
  - **Why versions:** each project chooses when to upgrade. If every project deployed straight from `main`, one mistake would reach all of them at once.
  - **Why automatic:** publishing changes nothing for the projects, because each one chooses its own version. The last number goes up by itself; the labels `minor` and `major` on the pull request make a bigger step.
  - **A version never changes after release.** A fix gets a new number. The workflow refuses a version that already exists.

## 7. To do

- [x] Merge overlapping matches, placeholders and the mapping (`app/redaction/redactor.py`)
- [ ] Postcodes
- [ ] Don't repeat the input in error messages: FastAPI does that by default, and it is personal data
- [x] Dockerfile
- [x] Publish a versioned image to GitHub on every release
- [ ] NER for names, companies and places; try Microsoft Presidio first. Check that the libraries support our Python version (3.14)
- [ ] Update `phonenumbers` regularly: countries add new numbers
