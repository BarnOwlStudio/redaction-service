# Decisions

What was decided and why. How to use the service is in the [README](../README.md), and what still has to be built is in the [GitHub issues](https://github.com/BarnOwlStudio/redaction-service/issues).

**Last updated:** 2027-01-02

## 1. One service does all the redacting

Finding, merging overlaps and putting in the placeholders all happen here. A caller gets safe text back and can't forget a step (such as emails). The service stays generic: it knows nothing about the applications that use it.

Putting the originals back is the caller's job, because each application decides for itself what may come back.

## 2. Placeholders

- **They carry their type:** `[PHONE_1]`, `[PERSON_2]`. So a caller can treat types differently.
- **One placeholder per exact text,** shared by all texts in one request. "Robert" and "Bob" get two: both are hidden, but the link between them is lost.
- **Never a placeholder that is already in the text.** A document can contain `[PERSON_1]` before we touch it; reusing it would put the wrong name back later. So those numbers are skipped, in every text of the request, and the existing placeholder stays as it is, also when spaCy calls it a name (the Dutch model does).

- **An email or phone number is never part of a name.** spaCy can mark `Gary gary@example.com Mason` as one person. The email is cut out and both names stay: `[PERSON_1] [EMAIL_1] [PERSON_2]`. Otherwise a caller that puts names back, but not emails, would put the email back too.
- **Two emails with nothing between them get one placeholder.** In `kev@example.comanna@example.com`, nobody can tell where the first one ends.
- **Half an emoji becomes `�`,** and is not restored later. Refusing the request would be stricter, but then one broken character stops all texts in it.
- **Accents get their normal form** (NFC) in the text we give back. An `é` can also be stored as an `e` and a separate accent, for example by some PDFs. spaCy doesn't know that form: it missed both names in "René Bakker belt maandag met José de Vries". Giving only spaCy a corrected copy would keep the text exactly the same, but then all positions have to be translated back.
- **A placeholder that was already there is never part of a phone number either.** The phone library read `[PERSON_1] 202-555-0143` as the number `1] 202-555-0143`, which broke the placeholder.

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
- **Times too.** `10:30` always, but `10.30` only next to a date, because it can also be a piece of a phone number.
- **Still wrong:** a phone number right before a short date takes a piece of it (`07700 900412 15.10.26`), and two short dates in a row can look like a phone number.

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

## 5. How names, companies and places are found

**spaCy, with one model per language** (`en_core_web_lg`, `pl_core_news_lg` and `nl_core_news_lg`).

- **Why not GLiNER:** it is more accurate on some documents, but took about a minute for a text of 57,000 characters; spaCy took 1.3 seconds. On real Polish council minutes the two were close.
- **The service works out the language itself,** from all texts in a request together. The caller doesn't know it, and the wrong model is useless: the English one hid 382 words by mistake in our Polish test document.
- **Texts in another language are refused** (`language_detector.py`), with status 422 and the type `unsupported_language`. Before, a Turkish text went to the English model, and came back with names in it and no warning.
  - **Why refuse, and not warn:** a caller can overlook a warning, and then sends the names to a third party.
  - **How:** spaCy has lists of common words ("und", "the") for many languages, without a model. Another language has to have at least 5 of them, and 1.5 times as many as English, Polish and Dutch. For another script (Chinese, Ukrainian), the letters are enough.
  - **When in doubt, it goes through.** Otherwise "Electrician" or a list of names would be refused too. This is the opposite of what we do with names, because a refused text is of no use to the caller at all.
  - **Measured on 22 public council minutes (2026-12-29):** no document refused, 0 of 546 pieces of 200 words, and 7 of about 5,600 pieces of 15 to 60 words. Of spaCy's own examples in 65 other languages, 58 were refused. Not noticed: languages that look like ours or that we have no list for (Luxembourgish, Sorbian, Basque, Azerbaijani, Luganda), and a short Turkish text.
- **All models are in the image, and this service is GPL 3.0.** One requirements file, and the service starts without a download. The image is public and the Polish model is GPL 3.0, which did not fit our earlier noncommercial licence (PolyForm), so we changed ours. An application that only calls the service over HTTP is a separate program and keeps its own licence. To be confirmed by a lawyer.
- **A name found once is hidden everywhere** (`repeat_detector.py`). spaCy decides per place, so it can find "Gary Mason" in one sentence and miss "Mason" in a list. All texts are searched again for every name that was found in any of them.
  - **People: every part of the name.** Companies and places only as a whole: from "Juniper Interiors", hiding every "Interiors" goes too far.
  - **Also without the `'s`,** and next to an underscore (`_Mason_`, `offer_Mason.pdf`).
  - **Only whole words with the same capitals,** of at least 3 letters. Never a title ("Mrs", "Pan", also with a dot: "Mrs.") or a common word ("Will", "van"). So "Will" from "Will Turner" is only hidden where spaCy finds it.
  - **A wrong hit spreads too.** If spaCy takes a word for a name by mistake, that word is now hidden everywhere. The English model does this with 16 of the 24 trades we tried ("Bricklayer", "Plumber"). **A caller that knows such words puts them back itself,** with the mapping: this service does not know what a text is about, so it stays usable for every project.
  - **Still missed:** other endings (Polish "Kowalskiego" after "Kowalski") and names in capitals only ("MASON").
- **House numbers and postcodes have their own rule** (`address_detector.py`). spaCy finds the street or the town, but not `14` and `ZZ99 9ZZ`, and together those still point to one house.
  - **Streets** are recognised by a word like "Road", "-straat" or "ul.", together with a house number. Words that are also ordinary words ("Hill", "Drive") only count after a number. If spaCy found the place, a number right after it counts too.
  - **One file per country, and all of them are tried on every text.** Not only the ones of the text's language: a document in English can contain a Polish address. Another country gets its own file in `addresses/`; the [README there](../app/redaction/detectors/addresses/README.md) explains how. The files are named after countries and not languages, because an American address looks different from a British one. Without a file, an address is often only partly hidden: from a French one, the house number, street and postcode stayed visible.
  - **Postcodes** by their fixed form. A Polish one only with a town after it, because `10-150` can be anything.
  - **One placeholder for a whole address,** also over several lines, so a caller puts it back in one piece. "Manchester, Leeds" stays two.
  - **Dates and times stay readable:** a year, a month or "uur" after a street is not a house number. Checked for every day of a year, in three languages.
  - **Measured on 22 public council minutes (2026-12-29):** 162 of 182 addresses hidden, it was 128. No extra words hidden by mistake. We looked at these documents while making the rule, so on others it can do worse.
- **Known gaps:** companies, above all Dutch ones, text without capitals, and Polish names with another ending. The scores are in the README.

**Every change is measured on eighteen invented documents** (`tests/score.py`, 2027-01-02). Without a score we can't see whether a rule helps.

- **Practice and exam:** we make rules while looking at the practice documents, and only look at the score of the exam. The nine exam documents were written before we made a rule for them. They score clearly lower (companies 52% instead of 76%), so a score on practice documents alone would look too good.
- **The right answers are marked in the text,** as `[[P|Gary Mason]]`. A separate list with line numbers is wrong as soon as someone changes a line.
- **A test fails if something gets worse,** per language and per kind. One total would hide that Dutch gets worse while English gets better. It's sometimes worth it anyway: then change `recorded.json`, and say why in the pull request.
- **If it gets better, the test doesn't fail.** The command says which numbers can be lowered. Forgetting that means that we don't notice when it gets worse again.
- **No training of our own model for now.** That takes hundreds to thousands of marked examples per language. Rules for what is often missed come first.

**One group at a time, and nothing is remembered** (measured on 2026-12-29 and 2026-12-31):

- **Short texts are read in groups** of at most 5,000 characters together (`groups` in `name_detector.py`). Starting the model for every text apart is slow: 750 short texts took 2.5 seconds, and now 0.9.
  - **Same result:** the 22 council minutes, whole, line by line and cut in random pieces, gave exactly the same texts and mapping as before.
  - **Why not larger groups:** they are hardly faster, but they need more memory.
- **A long text is read in pieces** of at most 20,000 characters (`pieces` in `name_detector.py`), preferably cut at an empty line. The text itself is small, but the model needs about 3 MB for every 1,000 characters it reads at once. A text of 400,000 characters needed 3.8 GB, and now 2.4, as much as a short one.
  - **Why not a maximum length:** how much fits depends on the memory that someone gives the service, and how long a document may be is up to the application. With pieces, nothing has to be refused and nobody has to choose a setting.
  - **Each next piece starts 200 characters before the cut** (`OVERLAP`). A line can break in the middle of a name, so a cut can be inside one. Without the overlap, the last name was still hidden in 135 of 150 names that we cut on purpose; with it in 149, as many as without a cut. Cutting only at the end of a sentence doesn't solve it: "Mr. Mason" has a dot too, and lists have no sentences.
  - **Same result:** all 22 council minutes gave exactly the same text and mapping as when they were read as a whole.
  - **What it doesn't solve:** time. 1,200,000 characters take about a minute.
- **The models read one group at a time,** and a piece of more than 5,000 characters is a group of its own. Before, four requests of 57,000 characters at once needed more than 3 GB, and the service stopped. Reading at the same time would hardly be faster, because they would have to share the processor.
- **Requests take turns, in a fair queue** (`fair_lock.py`). After each group, a request goes to the back of the queue. While a text of 400,000 characters was running, a short text waited 0.3 seconds instead of 5.4.
  - **Why our own lock:** with Python's `Lock` it is not defined who goes next. It went well in our tests, but a request could be passed over.
  - **The price:** a long text takes longer when other requests come in between.
- **Long rows of symbols are hidden from the model** (`==========`, from 40 symbols). spaCy needed 9 seconds for 8,000 of them, and four times as long for twice as many. There is never a name in them, and in the result they stay as they were.
- **`MALLOC_ARENA_MAX=1` in the Dockerfile is part of this.** Without it, every thread keeps its own memory, and 8 at once still stopped the service.
- **spaCy forgets the words of a text when it is done** (`memory_zone`). Before, it kept every new word, also names, until the service stopped. Results and speed stay the same.

## 6. Not a public service

There is no login, so it runs on a private network only. Each project runs its **own copy** next to its own application: private networks usually stop at the project, and data from different projects stays apart.

**The test page at `/docs` gets its files from us** (`fastapi-offline`, 2026-12-31). FastAPI makes this page with Swagger, and by default the browser loads the script from a public download site, in whatever version is the newest. If someone changed that script, it could read the text that people paste.

- **Why not a fixed version with a fingerprint:** FastAPI has no setting for the fingerprint, so we would have to maintain that part ourselves.
- **Why not a page of our own:** then we would have to change it along with the endpoint.
- **`/redoc` is off:** a second page with the same information.

## 7. CI and releases

- **CI (built):** the tests run on every push to `main` or `dev` and on every pull request.
- **Releases (built, `release.yml`):** merging a pull request into `main` runs the tests again, builds a Docker image, tries it, and stores it on GitHub with a version number, for example `ghcr.io/barnowlstudio/redaction-service:1.2.0`. **From the first release, also while there is only one project.**
  - **Why an image:** it runs on any host that runs Docker, not only on Railway.
  - **Why versions:** each project chooses when to upgrade. If every project deployed straight from `main`, one mistake would reach all of them at once.
  - **Why automatic:** publishing changes nothing for the projects, because each one chooses its own version. The last number goes up by itself; the labels `minor` and `major` on the pull request make a bigger step.
  - **A version never changes after release.** A fix gets a new number. The workflow refuses a version that already exists.
- **Only the libraries we use** (2026-12-31). FastAPI's "standard" package had brought along about 25 others, for example for cloud hosting and error reports. Every library can have a security problem and needs updates.
  - **The tests have their own list,** `requirements-test.txt`, so `pytest` is not in the released image.
  - **Every library has a fixed version,** also the ones that only exist for Linux (`uvloop`) or Windows (`colorama`). Otherwise two builds of the same commit can differ.
- **The base image and the GitHub Actions are pinned with a fingerprint** (2026-12-31): a sha256 or a commit. A name such as `v7` can point to something else tomorrow.
  - **Base image:** what we test is what we release. Otherwise a release with one small fix can also bring another Python or Linux, and nothing in our commits shows it.
  - **Actions:** `checkout` runs in the job that publishes the image. If someone took over an action, their code could end up in our image.
  - **The price:** security fixes don't come by themselves either. That is why Dependabot opens a pull request when there is a newer version (`.github/dependabot.yml`).
  - **Why `3.14.11-slim` and not `3.14-slim`:** Dependabot's code has a switch that skips an update if only the fingerprint changed and the name stayed the same. With the full number, the name changes too.
- **Dependabot also watches `phonenumbers`, but no other library** (2026-12-31). Countries keep adding phone numbers, so an old version slowly misses more. It had 25 new versions in 2026; once a month is enough.
  - **Why not the others:** that gives many more pull requests, and a new spaCy can change which names are found. spaCy and the three language models also belong together. Look at those on purpose.

## 8. To do

What still has to be built is in the [GitHub issues](https://github.com/BarnOwlStudio/redaction-service/issues). Check every change with the score (see the README).
