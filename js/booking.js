/* booking.js - booking form rules. Pure functions: no page access, so they can be
   unit-tested in Node (tests/booking_tests.js) and reused by the page (js/app.js). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Booking = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var MAX_DAYS_AHEAD = 90;   // documented assumption
  var NOTES_MAX = 200;
  var NAME_MIN = 2, NAME_MAX = 60;
  var ORDER = ['service', 'date', 'name', 'email', 'phone', 'notes', 'consent']; // same order as the form

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function todayISO(now) { return iso(now || new Date()); }
  function addDaysISO(now, days) {
    var d = new Date((now || new Date()).getTime());
    d.setHours(12, 0, 0, 0);            // noon avoids daylight-saving edge cases
    d.setDate(d.getDate() + days);
    return iso(d);
  }
  // Returns a Date at local midnight for a real calendar date, otherwise null.
  function parseISODate(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
    if (!m) return null;
    var y = +m[1], mo = +m[2], d = +m[3], dt = new Date(y, mo - 1, d);
    return dt.getFullYear() === y && dt.getMonth() === mo - 1 && dt.getDate() === d ? dt : null;
  }

  function unique(chars) { return chars.filter(function (c, i) { return chars.indexOf(c) === i; }); }
  function quote(chars) { return chars.map(function (c) { return '"' + c + '"'; }).join(' '); }

  // values: {name,email,phone,service,date,notes,consent}; services: validated records from csv.js
  function validate(values, services, now) {
    now = now || new Date();
    var errors = [];
    function err(field, message) { errors.push({ field: field, message: message }); }
    var v = values || {};
    var name = (v.name || '').trim(), email = (v.email || '').trim(), phone = (v.phone || '').trim();
    var notes = v.notes || '', date = (v.date || '').trim(), serviceId = (v.service || '').trim();

    // Full name
    if (!name) err('name', 'Enter your full name, for example: Asha Patil.');
    else if (name.length < NAME_MIN || name.length > NAME_MAX)
      err('name', 'Full name must be ' + NAME_MIN + ' to ' + NAME_MAX + ' characters. You entered ' + name.length + '.');
    else {
      var badName = unique(name.split('').filter(function (c) { return !/[\p{L} .'\-]/u.test(c); }));
      if (badName.length) err('name', 'Full name can only contain letters, spaces, hyphens, apostrophes and dots. Remove ' + quote(badName) + '.');
      else if (!/\p{L}/u.test(name)) err('name', 'Full name must contain at least one letter.');
    }

    // Email
    if (!email) err('email', 'Enter your email address, for example: name@example.com.');
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email) || /\.\./.test(email) || email.length > 254)
      err('email', '"' + email + '" is not a valid email address. Use the form name@example.com.');

    // Phone (optional)
    if (phone) {
      var badPhone = unique(phone.split('').filter(function (c) { return !/[0-9+\-() ]/.test(c); }));
      var digits = phone.replace(/\D/g, '').length;
      if (badPhone.length) err('phone', 'Phone number can only contain digits, spaces, + - and brackets. Remove ' + quote(badPhone) + ', or leave it empty.');
      else if (digits < 10 || digits > 15)
        err('phone', 'Phone number needs 10 to 15 digits. You entered ' + digits + '. Add the missing digits, or leave it empty.');
    }

    // Service
    var svc = null;
    if (!serviceId) err('service', 'Choose a service from the list.');
    else {
      svc = (services || []).filter(function (s) { return s.service_id === serviceId; })[0] || null;
      if (!svc) err('service', 'Service "' + serviceId + '" is not available. Choose a service from the list.');
    }

    // Date (and the start time that comes with the service)
    if (!date) err('date', 'Choose a booking date.');
    else {
      var dt = parseISODate(date);
      var today = todayISO(now), last = addDaysISO(now, MAX_DAYS_AHEAD);
      if (!dt) err('date', 'Enter a real date as YYYY-MM-DD, for example ' + addDaysISO(now, 7) + '.');
      else if (date < today) err('date', 'The date ' + date + ' is in the past. Choose today or a later date, up to ' + last + '.');
      else if (date > last) err('date', 'The date ' + date + ' is more than ' + MAX_DAYS_AHEAD + ' days ahead. Choose a date on or before ' + last + '.');
      else if (svc && date === today) {
        var hm = svc.available_slot.split(':');
        var start = new Date(dt.getFullYear(), dt.getMonth(), dt.getDate(), +hm[0], +hm[1]);
        if (start <= now) err('date', 'The ' + svc.available_slot + ' slot for this service has already started today. Choose tomorrow or a later date.');
      }
    }

    // Notes (optional)
    if (notes.length > NOTES_MAX)
      err('notes', 'Notes must be ' + NOTES_MAX + ' characters or fewer. You entered ' + notes.length + '; remove ' + (notes.length - NOTES_MAX) + '.');

    // Consent
    if (!v.consent) err('consent', 'Tick the box to confirm you understand this is a practice booking.');

    errors.sort(function (a, b) { return ORDER.indexOf(a.field) - ORDER.indexOf(b.field); });
    return {
      ok: errors.length === 0,
      errors: errors,
      service: svc,
      clean: { name: name, email: email, phone: phone, service: serviceId, date: date, notes: notes.trim() }
    };
  }

  return { MAX_DAYS_AHEAD: MAX_DAYS_AHEAD, NOTES_MAX: NOTES_MAX, todayISO: todayISO,
           addDaysISO: addDaysISO, parseISODate: parseISODate, validate: validate };
});
