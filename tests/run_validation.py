"""Runs the browser validation cases for Task 2 and writes validation/validation-results.csv
plus screenshots in evidence/.   Usage:  python3 tests/run_validation.py
Needs: python3, playwright (chromium), node.
Fixed clock: every page believes it is 2026-12-25 12:00 (Asia/Kolkata), so date rules are repeatable.
Expected values come from Python's csv module and from the rules written in README.md, not from the page code."""
import csv, json, subprocess, threading, functools, http.server, socketserver, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"; EV.mkdir(exist_ok=True)
PORT = 8766
BASE = f"http://127.0.0.1:{PORT}/"
NOW = "2026-12-25T12:00:00+05:30"
GOOD_DATE, PAST_DATE, LAST_DATE, TODAY = "2026-12-30", "2026-12-20", "2027-03-25", "2026-12-25"

rows = {r["service_id"]: r for r in csv.DictReader(open(ROOT / "data/practice-data.csv", newline="", encoding="utf-8"))}
results = []

def record(tid, case, expected, observed, ok, evidence):
    results.append([tid, case, expected, observed, "PASS" if ok else "FAIL", evidence])
    print(("PASS " if ok else "FAIL ") + tid, case)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()

def lum(h):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)

def err_texts(pg): return [t.strip() for t in pg.locator("#error-list li").all_inner_texts()]
def fill(pg, service="SERVICE-0003", date=GOOD_DATE, name="Asha Patil", email="asha.patil@example.com", phone="", notes="", consent=True):
    if service: pg.select_option("#f-service", service)
    pg.fill("#f-date", date); pg.fill("#f-name", name); pg.fill("#f-email", email); pg.fill("#f-phone", phone); pg.fill("#f-notes", notes)
    pg.set_checked("#f-consent", consent)
def submit(pg): pg.click("button[type=submit]")
def ready(pg): pg.wait_for_selector("#f-service option:nth-child(2)", state="attached")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    def new(width=375, height=812):
        ctx = br.new_context(viewport={"width": width, "height": height}, timezone_id="Asia/Kolkata", locale="en-IN")
        ctx.clock.set_fixed_time(NOW)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        return ctx, pg, errs

    # ---- T01 normal booking
    ctx, pg, errs = new(); pg.goto(BASE + "booking.html"); ready(pg)
    fill(pg, phone="+00 000 000 0000", notes="Practice note"); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
    r = rows["SERVICE-0003"]
    shown = pg.locator("#conf-list").inner_text().replace("\n", " | ")
    ref = pg.locator("#conf-ref").inner_text(); form_hidden = pg.locator("#booking-form").is_hidden()
    focus = pg.evaluate("document.activeElement.id")
    pg.screenshot(path=str(EV / "T01-booking-confirmation.png"), full_page=True)
    exp_bits = [f"Sample C (SERVICE-0003)", GOOD_DATE, r["available_slot"], f"{r['duration_min']} min", r["price"], "Asha Patil", "asha.patil@example.com"]
    ok = ref == "BK-0003-20261230" and all(b in shown for b in exp_bits) and form_hidden and focus == "confirmation" and not errs
    record("T01", "Normal booking: valid details for SERVICE-0003",
           f"Confirmation shown, reference BK-0003-20261230, details {exp_bits}; form hidden; focus moves to confirmation; no console errors",
           f"reference {ref}; details '{shown}'; form hidden={form_hidden}; focus on '{focus}'; console errors {len(errs)}",
           ok, "evidence/T01-booking-confirmation.png")
    ctx.close()

    # ---- T02 empty submit
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])")
    got = err_texts(pg); title = pg.locator("#error-summary-title").inner_text()
    inline = pg.locator(".field-error:visible").count()
    exp = ["Choose a service from the list.", "Choose a booking date.", "Enter your full name, for example: Asha Patil.",
           "Enter your email address, for example: name@example.com.", "Tick the box to confirm you understand this is a practice booking."]
    pg.screenshot(path=str(EV / "T02-empty-submit.png"), full_page=True)
    record("T02", "Empty input: submit the blank form",
           f"Title 'There are 5 problems with your booking'; 5 messages {exp}; 5 inline errors; optional phone and notes not flagged",
           f"title '{title}'; messages {got}; inline errors {inline}", title == "There are 5 problems with your booking" and got == exp and inline == 5,
           "evidence/T02-empty-submit.png"); ctx.close()

    # ---- T02b missing / empty data file
    obs, ok = [], True
    for fx, want in [("tests/fixtures/empty.csv", "Booking is unavailable. The data file has no valid services to book. Fix the data file, then reload."),
                     ("tests/fixtures/does-not-exist.csv", "Booking is unavailable. The service data could not be loaded. Check that data/practice-data.csv is in the project folder, then reload.")]:
        ctx, pg, _ = new(); pg.goto(BASE + f"booking.html?data={fx}"); pg.wait_for_selector("#booking-status:not([hidden])")
        msg = pg.locator("#booking-status").inner_text()
        dis = pg.evaluate("['f-service','f-date','f-name','f-email','f-phone','f-notes','f-consent'].every(i => document.getElementById(i).matches(':disabled')) && document.querySelector('#booking-form button[type=submit]').matches(':disabled')")
        obs.append(f"{fx.split('/')[-1]}: '{msg}', all fields and the submit button disabled={dis}"); ok &= (msg == want and dis)
        if "empty" in fx: pg.screenshot(path=str(EV / "T02b-missing-data.png"), full_page=True)
        ctx.close()
    record("T02b", "Missing input: header-only CSV and a data file that does not exist",
           "Form disabled and a clear 'Booking is unavailable' message for each, with what to fix", " | ".join(obs), ok, "evidence/T02b-missing-data.png")

    # ---- T03 constraint violations
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg)
    fill(pg, service="SERVICE-0002", date=PAST_DATE, name="Asha1", email="asha@", phone="12345", notes="x" * 230)
    submit(pg); pg.wait_for_selector("#error-summary:not([hidden])"); got = err_texts(pg)
    exp = [f"The date {PAST_DATE} is in the past. Choose today or a later date, up to {LAST_DATE}.",
           'Full name can only contain letters, spaces, hyphens, apostrophes and dots. Remove "1".',
           '"asha@" is not a valid email address. Use the form name@example.com.',
           "Phone number needs 10 to 15 digits. You entered 5. Add the missing digits, or leave it empty.",
           "Notes must be 200 characters or fewer. You entered 230; remove 30."]
    pg.screenshot(path=str(EV / "T03-constraint-violations.png"), full_page=True)
    record("T03", "Constraint violations: past date, digit in name, bad email, short phone, 230-character notes",
           f"5 errors, each says what is wrong and how to fix it: {exp}", f"{got}", got == exp, "evidence/T03-constraint-violations.png"); ctx.close()

    # ---- T04 same-day slot already started
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg)
    fill(pg, service="SERVICE-0001", date=TODAY); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])"); got = err_texts(pg)
    pg.screenshot(path=str(EV / "T04-slot-already-started.png"), full_page=True)
    fill(pg, service="SERVICE-0004", date=TODAY); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
    okc = "15:30" in pg.locator("#conf-list").inner_text()
    exp = ["The 11:00 slot for this service has already started today. Choose tomorrow or a later date."]
    record("T04", "Same-day rule at 12:00: SERVICE-0001 (11:00) refused, SERVICE-0004 (15:30) accepted",
           f"{exp}; then confirmation for the 15:30 slot", f"{got}; 15:30 confirmation shown={okc}", got == exp and okc, "evidence/T04-slot-already-started.png"); ctx.close()

    # ---- T05 fix and resubmit
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])")
    pg.fill("#f-name", "Asha Patil"); after_name = pg.locator("#error-list li").count(); title1 = pg.locator("#error-summary-title").inner_text()
    name_err_hidden = pg.locator("#e-name").is_hidden(); invalid_gone = pg.get_attribute("#f-name", "aria-invalid") is None
    pg.screenshot(path=str(EV / "T05-fixing-errors.png"), full_page=True)
    fill(pg); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
    summary_hidden = pg.locator("#error-summary").is_hidden()
    record("T05", "Fix and resubmit: correcting a field clears only its own error, then the booking succeeds",
           "After typing a name: 4 errors left, title says 4 problems, name error and aria-invalid removed; after fixing all: confirmation, error box hidden",
           f"errors left {after_name}; title '{title1}'; name error hidden={name_err_hidden}; aria-invalid removed={invalid_gone}; confirmation shown, error box hidden={summary_hidden}",
           after_name == 4 and title1 == "There are 4 problems with your booking" and name_err_hidden and invalid_gone and summary_hidden, "evidence/T05-fixing-errors.png"); ctx.close()

    # ---- T06 service details follow the data
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg); obs, ok = [], True
    hidden_first = pg.locator("#service-summary").is_hidden()
    for sid in ["SERVICE-0001", "SERVICE-0002", "SERVICE-0013"]:
        pg.select_option("#f-service", sid); r = rows[sid]
        got = (pg.locator("#s-slot").inner_text(), pg.locator("#s-duration").inner_text(), pg.locator("#s-price").inner_text())
        want = (r["available_slot"], f"{r['duration_min']} min", r["price"]); ok &= got == want; obs.append(f"{sid}: {got}")
    pg.screenshot(path=str(EV / "T06-service-details.png"), full_page=True)
    record("T06", "Choosing a service shows its start time, duration and price from the CSV",
           "Summary hidden until a service is chosen; then values equal the CSV row for SERVICE-0001, 0002, 0013",
           f"summary hidden at start={hidden_first}; " + "; ".join(obs), ok and hidden_first, "evidence/T06-service-details.png"); ctx.close()

    # ---- T07 link from a service card
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html?service=SERVICE-0007"); ready(pg)
    val = pg.input_value("#f-service"); vis = pg.locator("#service-summary").is_visible()
    ctx.close(); ctx, pg, _ = new(); pg.goto(BASE + "booking.html?service=SERVICE-9999"); ready(pg)
    val2 = pg.input_value("#f-service"); st = pg.locator("#booking-status").inner_text()
    pg.screenshot(path=str(EV / "T07-unknown-service-link.png"), full_page=True)
    e2 = 'Service "SERVICE-9999" was not found. Choose a service from the list.'
    record("T07", "Preselect from link: ?service=SERVICE-0007 and an unknown ?service=SERVICE-9999",
           f"SERVICE-0007 preselected with summary shown; unknown id leaves the list empty and says '{e2}'",
           f"preselected '{val}', summary visible={vis}; unknown: selected '{val2}', message '{st}'", val == "SERVICE-0007" and vis and val2 == "" and st == e2, "evidence/T07-unknown-service-link.png"); ctx.close()

    # ---- T08 error summary, focus and ARIA
    ctx, pg, _ = new(); pg.goto(BASE + "booking.html"); ready(pg); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])")
    focus_summary = pg.evaluate("document.activeElement.id") == "error-summary"
    aria = pg.evaluate("""() => ['service','date','name','email','consent'].map(f => { const c = document.getElementById('f-' + f);
        return c.getAttribute('aria-invalid') === 'true' && c.getAttribute('aria-describedby').split(' ').includes('e-' + f) && document.getElementById('e-' + f).textContent.length > 0 })""")
    pg.locator("#error-list a").nth(2).click(); focus_name = pg.evaluate("document.activeElement.id")
    pg.locator("#error-list a").nth(0).click(); focus_service = pg.evaluate("document.activeElement.id")
    pg.screenshot(path=str(EV / "T08-error-links-focus.png"))
    record("T08", "Errors are reachable: focus moves to the error box, links jump to fields, ARIA links messages to fields",
           "Focus on error box after submit; aria-invalid and aria-describedby set on all 5 fields; clicking error 3 focuses f-name, error 1 focuses f-service",
           f"focus on box={focus_summary}; aria ok per field={aria}; link 3 focuses '{focus_name}'; link 1 focuses '{focus_service}'",
           focus_summary and all(aria) and focus_name == "f-name" and focus_service == "f-service", "evidence/T08-error-links-focus.png"); ctx.close()

    # ---- T09 safe output, nothing saved or sent
    ctx, pg, _ = new(); reqs = []
    pg.on("request", lambda r: reqs.append((r.method, r.url)))
    pg.goto(BASE + "booking.html"); ready(pg)
    fill(pg, name="<script>alert(1)</script>"); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])")
    rejected = any(e.startswith("Full name can only contain") for e in err_texts(pg))
    fill(pg, notes="<b>bold</b> & <i>x</i>"); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
    literal = "<b>bold</b> & <i>x</i>" in pg.locator("#conf-list").inner_text(); no_tags = pg.locator("#conf-list b, #conf-list i").count() == 0
    storage = pg.evaluate("[localStorage.length, sessionStorage.length, document.cookie.length]")
    posts = [m for m, u in reqs if m != "GET"]; foreign = [u for m, u in reqs if not u.startswith(BASE)]
    pg.screenshot(path=str(EV / "T09-safe-output.png"), full_page=True)
    record("T09", "Safe output: script and HTML typed into the form; nothing saved or sent",
           "Script in name rejected; HTML in notes shown as plain text (no <b>/<i> elements); only GET requests to this site; storage and cookies empty",
           f"name rejected={rejected}; shown literally={literal}, tag elements={0 if no_tags else 'found'}; non-GET requests {posts}; other-site requests {foreign}; storage/cookie sizes {storage}",
           rejected and literal and no_tags and not posts and not foreign and storage == [0, 0, 0], "evidence/T09-safe-output.png"); ctx.close()

    # ---- T10 responsive
    obs, ok = [], True
    for w in (320, 375, 768, 1280):
        ctx, pg, _ = new(w, 800)
        for name in ["booking.html", "index.html", "service.html?id=SERVICE-0001", "notes.html"]:
            pg.goto(BASE + name); pg.wait_for_load_state("networkidle")
            sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            if sw > cw: ok = False; obs.append(f"{name}@{w}: overflow {sw}>{cw}")
        pg.goto(BASE + "booking.html"); ready(pg); submit(pg); pg.wait_for_selector("#error-summary:not([hidden])")
        sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        if sw > cw: ok = False; obs.append(f"booking with errors@{w}: overflow {sw}>{cw}")
        fill(pg, notes="long " * 30); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
        sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        if sw > cw: ok = False; obs.append(f"confirmation@{w}: overflow {sw}>{cw}")
        if w in (320, 1280): pg.goto(BASE + "booking.html?service=SERVICE-0001"); ready(pg); pg.screenshot(path=str(EV / f"T10-booking-{w}px.png"), full_page=True)
        ctx.close()
    record("T10", "Responsive: booking page (blank, with errors, confirmation) and the other pages at 320, 375, 768, 1280 px",
           "No sideways scrolling in any state", "no overflow found" if ok else "; ".join(obs), ok, "evidence/T10-booking-320px.png, evidence/T10-booking-1280px.png")

    # ---- T11 accessibility
    ctx, pg, _ = new(1280, 900); pg.goto(BASE + "booking.html"); ready(pg)
    info = pg.evaluate("""() => ({lang: document.documentElement.lang, h1: document.querySelectorAll('h1').length,
        lm: ['header','nav','main','footer'].every(t => document.querySelector(t)),
        unlabelled: [...document.querySelectorAll('input,select,textarea')].filter(e => !(e.labels && e.labels.length)).length,
        badDesc: [...document.querySelectorAll('[aria-describedby]')].filter(e => e.getAttribute('aria-describedby').split(' ').some(i => !document.getElementById(i))).length,
        requiredMarked: ['f-service','f-date','f-name','f-email','f-consent'].every(i => document.getElementById(i).getAttribute('aria-required') === 'true'),
        title: document.title})""")
    pg.keyboard.press("Tab"); skip = pg.evaluate("document.activeElement.classList.contains('skip')")
    ids = []
    for _ in range(16):
        pg.keyboard.press("Tab"); ids.append(pg.evaluate("document.activeElement.id || document.activeElement.tagName"))
        if ids[-1] == "f-service": break
    ring = pg.evaluate("(() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle + ' ' + s.outlineWidth })()")
    order = []
    for _ in range(14):   # Chrome's date box has 3 tab stops (day, month, year) plus the picker button
        pg.keyboard.press("Tab"); cur = pg.evaluate("document.activeElement.id || document.activeElement.tagName")
        if not order or order[-1] != cur: order.append(cur)   # count each field once
    want_order = ["f-date", "f-name", "f-email", "f-phone", "f-notes", "f-consent", "BUTTON"]
    pairs = {"ink on bg": ("#172b36", "#eef3f5"), "muted on bg": ("#455a66", "#eef3f5"), "error on white": ("#8a1c1c", "#ffffff"),
             "error on error-bg": ("#8a1c1c", "#fdecec"), "error on field-error bg": ("#8a1c1c", "#eef3f5"), "white on accent": ("#ffffff", "#0b6e6e"), "ink on slot": ("#172b36", "#f2c14e"), "ok on ok-bg": ("#0c4b3a", "#e3f4ee")}
    cr = {k: round(ratio(*v), 1) for k, v in pairs.items()}
    pg.screenshot(path=str(EV / "T11-keyboard-focus.png"))
    ok = info["lang"] == "en" and info["h1"] == 1 and info["lm"] and info["unlabelled"] == 0 and info["badDesc"] == 0 and info["requiredMarked"] and skip \
         and ring.startswith("solid") and order[:7] == want_order and all(v >= 4.5 for v in cr.values())
    record("T11", "Accessibility: labels, required fields, tab order, focus ring, colour contrast (WCAG AA 4.5:1)",
           f"lang=en, one h1, landmarks, every control labelled, aria-describedby targets exist; skip link first; tab order {want_order}; solid focus outline; all contrast >= 4.5:1",
           f"{info}; skip link first={skip}; focus ring '{ring}'; tab order {order[:7]}; contrast {cr}", ok, "evidence/T11-keyboard-focus.png"); ctx.close()

    # ---- T12 file:// (phone file manager)
    ctx, pg, _ = new(); pg.goto((ROOT / "booking.html").as_uri() + "?service=SERVICE-0001"); ready(pg)
    src = pg.locator("#data-source").inner_text(); pre = pg.input_value("#f-service")
    fill(pg, service=None); submit(pg); pg.wait_for_selector("#confirmation:not([hidden])")
    done = pg.locator("#conf-ref").inner_text()
    pg.screenshot(path=str(EV / "T12-file-protocol.png"), full_page=True)
    record("T12", "Booking page opened directly from a file (no web server)", "Embedded data copy used, SERVICE-0001 preselected, booking completes (BK-0001-20261230)",
           f"'{src}'; preselected {pre}; reference {done}", "embedded copy" in src and pre == "SERVICE-0001" and done == "BK-0001-20261230", "evidence/T12-file-protocol.png"); ctx.close()

    # ---- T13 Task 1 pages still work and link to the form
    ctx, pg, errs = new(); pg.goto(BASE + "index.html"); pg.wait_for_selector("#service-list > li")
    n = pg.locator("#service-list > li").count(); books = pg.locator("#service-list a[href^='booking.html?service=']").count()
    pg.goto(BASE + "service.html?id=SERVICE-0001"); pg.wait_for_selector("#detail h1")
    link = pg.get_by_role("link", name="Book the 11:00 slot").get_attribute("href")
    pg.screenshot(path=str(EV / "T13-service-detail-book-link.png"), full_page=True)
    record("T13", "Regression: Task 1 pages still work and now link to the booking form",
           f"{len(rows)} cards each with a Book link; detail page link 'booking.html?service=SERVICE-0001'; no console errors",
           f"{n} cards, {books} Book links; detail link '{link}'; console errors {len(errs)}",
           n == len(rows) and books == len(rows) and link == "booking.html?service=SERVICE-0001" and not errs, "evidence/T13-service-detail-book-link.png"); ctx.close()
    br.close()
srv.shutdown()

# ---- unit tests (node)
bt = json.loads(subprocess.check_output(["node", str(ROOT / "tests/booking_tests.js")], cwd=ROOT))
record("T14", f"Booking rules unit tests ({len(bt)} cases: name, email, phone, service, date, notes, consent, boundaries)", f"{len(bt)} of {len(bt)} pass",
       f"{sum(c['pass'] for c in bt)} of {len(bt)} pass", all(c["pass"] for c in bt), "tests/booking_tests.js (run: node tests/booking_tests.js)")
pt = json.loads(subprocess.check_output(["node", str(ROOT / "tests/parser_tests.js")], cwd=ROOT))
record("T15", f"CSV parser unit tests from Task 1 ({len(pt)} cases)", f"{len(pt)} of {len(pt)} pass",
       f"{sum(c['pass'] for c in pt)} of {len(pt)} pass", all(c["pass"] for c in pt), "tests/parser_tests.js (run: node tests/parser_tests.js)")

out = ROOT / "validation/validation-results.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]); w.writerows(results)
print(f"\n{sum(r[4]=='PASS' for r in results)} of {len(results)} passed -> {out.relative_to(ROOT)}")
