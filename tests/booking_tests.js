// Node unit tests for js/booking.js. Prints one JSON array. "now" is fixed so results never change.
const B = require('../js/booking.js');
const S = require('../js/csv.js');
const fs = require('fs');
const services = S.validate(fs.readFileSync(__dirname + '/../data/practice-data.csv', 'utf8')).valid;
const NOW = new Date(2026, 11, 25, 12, 0, 0);          // 25 Dec 2026, 12:00 local
const good = { name: 'Asha Patil', email: 'asha@example.com', phone: '', service: 'SERVICE-0001', date: '2026-12-30', notes: '', consent: true };
const out = [];
function fields(over) { return B.validate(Object.assign({}, good, over), services, NOW).errors.map(e => e.field); }
function msg(over, f) { const e = B.validate(Object.assign({}, good, over), services, NOW).errors.filter(x => x.field === f)[0]; return e ? e.message : null; }
function t(name, expected, observed) { out.push({ name, expected, observed, pass: JSON.stringify(expected) === JSON.stringify(observed) }); }

t('valid booking has no errors', [], fields({}));
t('empty form: 5 required errors, listed in form order', ['service', 'date', 'name', 'email', 'consent'],
  B.validate({ name: '', email: '', phone: '', service: '', date: '', notes: '', consent: false }, services, NOW).errors.map(e => e.field));
t('name: 1 character rejected, 2 accepted', [['name'], []], [fields({ name: 'A' }), fields({ name: 'Al' })]);
t('name: digits rejected and named in message', 'Full name can only contain letters, spaces, hyphens, apostrophes and dots. Remove "1".', msg({ name: 'Asha1' }, 'name'));
t('name: apostrophe, hyphen and dot accepted', [], fields({ name: "Mary-Ann O'Neil Jr." }));
t('name: markup characters rejected', ['name'], fields({ name: '<script>alert(1)</script>' }));
t('name: 61 characters rejected, 60 accepted', [['name'], []], [fields({ name: 'a'.repeat(61) }), fields({ name: 'a'.repeat(60) })]);
t('email: missing domain rejected with example', '"asha@" is not a valid email address. Use the form name@example.com.', msg({ email: 'asha@' }, 'email'));
t('email: spaces and double dots rejected', [['email'], ['email']], [fields({ email: 'a sha@example.com' }), fields({ email: 'a..b@example.com' })]);
t('phone: empty is allowed', [], fields({ phone: '' }));
t('phone: 9 digits rejected, 10 accepted, 15 accepted, 16 rejected', [['phone'], [], [], ['phone']],
  [fields({ phone: '123456789' }), fields({ phone: '1234567890' }), fields({ phone: '+12 345 678 901 234' }), fields({ phone: '1234567890123456' })]);
t('phone: letters rejected and named', 'Phone number can only contain digits, spaces, + - and brackets. Remove "a", or leave it empty.', msg({ phone: '12345a7890' }, 'phone'));
t('service: unknown id rejected', ['service'], fields({ service: 'SERVICE-9999' }));
t('date: yesterday rejected, today (future slot) accepted', [['date'], []],
  [fields({ date: '2026-12-24', service: 'SERVICE-0001' }), fields({ date: '2026-12-25', service: 'SERVICE-0004' })]);
t('date: past message names the date and the last allowed day', 'The date 2026-12-20 is in the past. Choose today or a later date, up to 2027-03-25.', msg({ date: '2026-12-20' }, 'date'));
t('date: today after the slot started is rejected', 'The 11:00 slot for this service has already started today. Choose tomorrow or a later date.', msg({ date: '2026-12-25', service: 'SERVICE-0001' }, 'date'));
t('date: day 90 accepted, day 91 rejected', [[], ['date']], [fields({ date: '2027-03-25' }), fields({ date: '2027-03-26' })]);
t('date: impossible calendar date rejected', 'Enter a real date as YYYY-MM-DD, for example 2027-01-01.', msg({ date: '2027-02-30' }, 'date'));
t('notes: 200 accepted, 201 rejected with count', [[], 'Notes must be 200 characters or fewer. You entered 201; remove 1.'],
  [fields({ notes: 'x'.repeat(200) }), msg({ notes: 'x'.repeat(201) }, 'notes')]);
t('consent: unticked rejected', ['consent'], fields({ consent: false }));
t('several mistakes are all reported together', ['date', 'name', 'email', 'phone', 'notes'],
  fields({ name: 'A1', email: 'x@', phone: '12', date: '2020-01-01', notes: 'y'.repeat(300) }));
t('clean values are trimmed', ['Asha Patil', 'asha@example.com'],
  (r => [r.clean.name, r.clean.email])(B.validate(Object.assign({}, good, { name: '  Asha Patil ', email: ' asha@example.com ' }), services, NOW)));
console.log(JSON.stringify(out));
