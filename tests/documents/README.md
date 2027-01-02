# Documents for the score

Eighteen invented documents, with the right answers marked in the text. `python -m tests.score` shows how much of them the service hides.

Everything in them is made up. **Never put a real document here,** also not with changed names: this repo is public.

## The marks

`Call [[P|Gary Mason]] of [[C|Juniper Interiors]].`

| Mark | What must be hidden |
|---|---|
| `[[P\|...]]` | A person, without the title (Mr, dhr., Pani) |
| `[[C\|...]]` | A company, association, school or council |
| `[[A\|...]]` | An address, street, house number or town, without `ul.`, `al.` or `os.` |
| `[[E\|...]]` | An email address |
| `[[T\|...]]` | A phone number |

The service gets the text without the marks.

## Practice and exam

| Folder | Documents, in every language | What you may do |
|---|---|---|
| `practice/` | meeting, form, letter | Look at every mistake and make rules for it |
| `exam/` | emails, quote, notes | **Only look at the score** |

Rules made for one document can score 100% there and still fail on others. So a rule is only good if the exam also gets better, or at least not worse.

- `--details` never shows the exam, and please don't look up what goes wrong there. If you do, move that document to `practice/` and write a new one.
- The exam wears out: the more often you choose between rules by looking at its score, the less it says.

## recorded.json

How many were missed or hidden by mistake the last time we wrote it down. The test fails if a number gets higher. If it gets lower, the command says so: then lower it here too, otherwise nobody notices when it gets worse again.

## Add a document

1. **Write it before you make a rule for it,** and don't look at the result while you write.
2. Name it after the language: `practice/nl_something.txt`. A test checks that every language has the same number of documents, so change that number too.
3. Use emails at `example.com`, and phone numbers and postcodes that don't exist: `07700 900xxx` and `01632 960xxx`, `06-00...`, `000 ...`; `ZZ99 ...`, and Dutch postcodes that end in `SA`, `SD` or `SS`.
4. Mark everything, also if it is there five times.
5. Run the command and put the new numbers in `recorded.json`.
