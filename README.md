# SWYNEX Task 2: Implement booking form

Web Development Internship, Task 2. A booking form that checks what the user types and shows **actionable errors**
(each message says what is wrong and how to fix it). It continues the Task 1 site (service list from `practice-data.csv`).
All data is **synthetic**. No passwords, real customers or accounts are used. Nothing typed into the form is saved or sent.

## What was built

| Page | File | What it does |
|---|---|---|
| Book a service | `booking.html` | The booking form, error box, and confirmation summary |
| Services | `index.html` | Task 1 list. Each card now has a **Book** button that opens the form with that service chosen |
| Service detail | `service.html` | Task 1 detail page. The old "request" button is now a link to the form |
| Data notes | `notes.html` | Fields, booking rules and limits |

## Original-to-output workflow

```
Task 1 output (index/service/notes pages, js/csv.js, data/practice-data.csv)   <- baseline, copied unchanged
        |
        +-- js/booking.js   NEW  booking rules (pure functions: values in, list of errors out)
        +-- booking.html    NEW  form, error summary, confirmation
        +-- js/app.js       CHANGED  booking page logic, Book links on cards and detail page
        +-- css/style.css   CHANGED  form, error and confirmation styles
        +-- notes.html      CHANGED  booking rules table
        v
data/practice-data.csv --> csv.js (validates services) --> booking.js (validates the form) --> errors OR confirmation
```

`data/practice-data.csv` and `data/data-dictionary.csv` are copies of the supplied files and were not edited.
`js/data-fallback.js` is generated from the CSV by `tools/build_fallback.py` so pages also open straight from a file.

## Booking form rules

| Field | Required | Rule | Example error |
|---|---|---|---|
| Service | Yes | A valid service from the data file. Start time, duration and price come from it | Choose a service from the list. |
| Booking date | Yes | A real date, today up to 90 days ahead. Today is refused if the slot has already started | The date 2026-12-20 is in the past. Choose today or a later date, up to 2027-03-25. |
| Full name | Yes | 2 to 60 characters: letters, spaces, hyphens, apostrophes, dots | Full name can only contain letters, spaces, hyphens, apostrophes and dots. Remove "1". |
| Email | Yes | Form name@example.com | "asha@" is not a valid email address. Use the form name@example.com. |
| Phone | No | If given, 10 to 15 digits (+ - ( ) and spaces allowed) | Phone number needs 10 to 15 digits. You entered 5. Add the missing digits, or leave it empty. |
| Notes | No | 200 characters or fewer | Notes must be 200 characters or fewer. You entered 230; remove 30. |
| Confirmation box | Yes | Must be ticked | Tick the box to confirm you understand this is a practice booking. |

How errors are shown:
- All mistakes appear together in a box at the top. Focus moves to the box, and each message is a link that jumps to its field.
- The same message appears under the field. The field gets `aria-invalid` and `aria-describedby`.
- Fixing a field removes only its own error.
- Missing or invalid data is never replaced silently. If the data file is empty or missing, the form is disabled with a message saying what to fix.

## How to run

- **Simplest:** open `booking.html` in a browser (works from a file because of the embedded data copy).
- **Local server:** `python3 -m http.server 8000`, then open `http://localhost:8000/booking.html`.
- **GitHub Pages:** Settings > Pages > deploy from the `main` branch, root folder.

Re-run the checks (needs Python 3, Node.js, and `pip install playwright` with Chromium):

```
python3 tools/build_fallback.py      # only if data/practice-data.csv changes
node tests/booking_tests.js
node tests/parser_tests.js
python3 tests/run_validation.py      # rewrites validation/validation-results.csv and evidence/*.png
```

## Tools

HTML, CSS and plain JavaScript (no framework, no libraries, no network calls). Python with Playwright (headless Chromium) for the browser checks; Node.js for the unit tests.

## Assumptions and decisions

1. **90 days ahead, 200-character notes, 2 to 60 character names.** These limits are not in the supplied data, so they were chosen and documented.
2. **Phone is optional** and email is required, so a booking can always be confirmed by email.
3. **Start time is not typed.** It comes from the chosen service (`available_slot`), so it cannot be wrong; the same-day rule uses it.
4. **Names with digits or symbols are rejected.** This is a deliberate simple rule; real names outside it would need the rule relaxed.
5. **Email check is a format check only.** It does not prove the address exists.
6. **Booking is simulated.** The confirmation reference (`BK-<service number>-<date>`) is made on screen only. No storage, cookies or requests.
7. **Fixed clock in tests:** every browser test runs as if it is 2026-12-25 12:00 (Asia/Kolkata), so date rules give the same result every time.
8. **Test hook:** `?data=tests/fixtures/<name>.csv` loads a synthetic data file instead of the real one. Only that folder is allowed.
9. Form text is always inserted as plain text (never HTML), so typed markup cannot run.

## Validation

Full expected and observed text: `validation/validation-results.csv` (the supplied template, filled in from a real run). Observed values were produced by the test run, not typed by hand.

| ID | Case | Result | Evidence |
|---|---|---|---|
| T01 | Normal booking: valid details for SERVICE-0003 | PASS | `evidence/T01-booking-confirmation.png` |
| T02 | Empty input: submit the blank form | PASS | `evidence/T02-empty-submit.png` |
| T02b | Missing input: header-only CSV and a data file that does not exist | PASS | `evidence/T02b-missing-data.png` |
| T03 | Constraint violations: past date, digit in name, bad email, short phone, 230-character notes | PASS | `evidence/T03-constraint-violations.png` |
| T04 | Same-day rule at 12:00: SERVICE-0001 (11:00) refused, SERVICE-0004 (15:30) accepted | PASS | `evidence/T04-slot-already-started.png` |
| T05 | Fix and resubmit: correcting a field clears only its own error, then the booking succeeds | PASS | `evidence/T05-fixing-errors.png` |
| T06 | Choosing a service shows its start time, duration and price from the CSV | PASS | `evidence/T06-service-details.png` |
| T07 | Preselect from link: ?service=SERVICE-0007 and an unknown ?service=SERVICE-9999 | PASS | `evidence/T07-unknown-service-link.png` |
| T08 | Errors are reachable: focus moves to the error box, links jump to fields, ARIA links messages to fields | PASS | `evidence/T08-error-links-focus.png` |
| T09 | Safe output: script and HTML typed into the form; nothing saved or sent | PASS | `evidence/T09-safe-output.png` |
| T10 | Responsive: booking page (blank, with errors, confirmation) and the other pages at 320, 375, 768, 1280 px | PASS | `evidence/T10-booking-320px.png` |
| T11 | Accessibility: labels, required fields, tab order, focus ring, colour contrast (WCAG AA 4.5:1) | PASS | `evidence/T11-keyboard-focus.png` |
| T12 | Booking page opened directly from a file (no web server) | PASS | `evidence/T12-file-protocol.png` |
| T13 | Regression: Task 1 pages still work and now link to the booking form | PASS | `evidence/T13-service-detail-book-link.png` |
| T14 | Booking rules unit tests (22 cases: name, email, phone, service, date, notes, consent, boundaries) | PASS | `tests/booking_tests.js (run: node tests/booking_tests.js)` |
| T15 | CSV parser unit tests from Task 1 (9 cases) | PASS | `tests/parser_tests.js (run: node tests/parser_tests.js)` |

The three required cases are T01 (normal), T02 and T02b (empty or missing input) and T03 (constraint violations).

## Limitations

- Tested in headless Chromium and by viewing screenshots; not tested on every phone, or in Safari or Firefox.
- The date box is the browser's own date picker. Its look (for example dd/mm/yyyy) follows the device language, and in Chrome it has separate tab stops for day, month and year.
- Accessibility was checked with scripted checks and keyboard use, not with a screen reader.
- No server: nothing is stored, and there is no real availability or double-booking check.
