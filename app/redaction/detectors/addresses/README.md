# Address formats

How the service recognises addresses, and how to add a country. Why it works this way is in [`docs/decisions.md`](../../../../docs/decisions.md).

| File | What is in it |
|---|---|
| `shared.py` | Parts that several countries use: a house number, a year, a town |
| `united_kingdom.py`, `netherlands.py`, `poland.py` | One country each, with two patterns: `STREET` and `POSTCODE` |
| `../address_detector.py` | Tries every country on every text, and joins the parts into one address |

## The rules

1. **One file per country,** named after the country and not the language. British and American addresses are both in English, but look different.
2. **Share parts, not whole formats.** There are no official names for address formats, like "metric" and "imperial". Countries share a part and differ in the rest: Germany and Spain both have a postcode of five digits, but other words for a street. As soon as two countries need the same part, it moves to `shared.py`, with a name that says what it looks like (`FIVE_DIGITS_AND_TOWN`, not `GERMAN_POSTCODE`).
3. **A region only gets its own file if its addresses really differ** and we need them. All American states share one format, for example, but Puerto Rico has mostly Spanish street names.
4. **Only countries we need.** Every pattern can also hide something that isn't an address. Five digits can be an order number too.

## Add a country

An example: Germany, with addresses like `Jasminstraße 14, 10999 Berlin`. This is not in the service yet.

**1. Make `germany.py`** with a `STREET` and a `POSTCODE`:

```python
import re

from app.redaction.detectors.addresses.shared import (CAPITAL, HOUSE_NUMBER, POSTCODE_END, POSTCODE_START,
                                                      STREET_START, TOWN)

# Jasminstraße 14
STREET = re.compile(rf"{STREET_START} {CAPITAL}\w{{1,30}}(?:straße|weg|platz) [ ] {HOUSE_NUMBER}", re.VERBOSE)

# 10999 Berlin. Only with a town of at least three letters: "10999" and "10999 AB" can be anything
POSTCODE = re.compile(rf"{POSTCODE_START} \d{{5}} [ ] (?=\w{{3}}){TOWN} {POSTCODE_END}", re.VERBOSE)
```

`re.VERBOSE` ignores spaces in a pattern, so a real space is written as `[ ]`.

**2. Import it in `address_detector.py`, and add it to both lists:**

```python
STREETS = [united_kingdom.STREET, netherlands.STREET, poland.STREET, germany.STREET]
POSTCODES = [united_kingdom.POSTCODE, netherlands.POSTCODE, poland.POSTCODE, germany.POSTCODE]
```

**3. Check the parts that know about languages:**
- `NOT_A_HOUSE` in `shared.py` has the names of the months. Without the German ones, the 14 in "Jasminstraße 14 März" is taken for a house number.
- `NOT_A_NAME` in `address_detector.py` has words like "ul." and "Flat", which are not the name of a street.

**4. Add tests** to `tests/test_address_detector.py`: addresses it has to find, and also dates, prices and ordinary words it has to leave alone. Use only invented addresses. The existing tests must still pass: a new country is tried on the texts of all the others too.
