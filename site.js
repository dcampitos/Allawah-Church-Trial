/* Allawah Church — trial site scripts */
(function () {
  // Home header is see-through over the photo, then turns solid once you scroll
  var shOver = document.querySelector('.sh.over');
  if (shOver) {
    var onScroll = function () { shOver.classList.toggle('solid', window.scrollY > 40); };
    onScroll(); window.addEventListener('scroll', onScroll, { passive: true });
  }

  // The yellow roof: lifts on mouse-over (CSS), wiggles when clicked or tapped,
  // and on touch screens bounces once the first time it scrolls into view
  document.querySelectorAll('.roof').forEach(function (r) {
    r.addEventListener('click', function () {
      r.classList.remove('tap', 'bounce'); void r.offsetWidth; r.classList.add('tap');
    });
    r.addEventListener('animationend', function () { r.classList.remove('tap', 'bounce'); });
  });
  if ('IntersectionObserver' in window && window.matchMedia('(hover: none)').matches) {
    var roofIO = new IntersectionObserver(function (es) { es.forEach(function (e) {
      if (e.isIntersecting) { var r = e.target; setTimeout(function () { r.classList.add('bounce'); }, 450); roofIO.unobserve(r); }
    }); }, { threshold: 1, rootMargin: '0px 0px -15% 0px' });
    document.querySelectorAll('.roof').forEach(function (r) { roofIO.observe(r); });
  }

  // Sub-menu (About Us, Our Gatherings): highlight the section on screen and keep its link in view
  var sub = document.querySelector('.subnav');
  if (sub) {
    var links = [].slice.call(sub.querySelectorAll('a[href^="#"]'));
    var secs = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
    var current = null;
    var spy = function () {
      var line = sub.getBoundingClientRect().bottom + 40, idx = -1;
      secs.forEach(function (s, i) { if (s && s.getBoundingClientRect().top <= line) idx = i; });
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) idx = secs.length - 1;
      var a = links[idx] || null;
      if (a === current) return;
      if (current) current.classList.remove('on');
      current = a;
      if (a) {
        a.classList.add('on');
        sub.scrollTo({ left: a.offsetLeft - (sub.clientWidth - a.offsetWidth) / 2, behavior: 'smooth' });
      }
    };
    spy(); window.addEventListener('scroll', spy, { passive: true }); window.addEventListener('resize', spy);
  }

  // Full-screen menu
  var btn = document.getElementById('menuBtn'), menu = document.getElementById('siteMenu');
  if (btn && menu) {
    var setMenu = function (open) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      document.body.classList.toggle('menu-open', open);
      if (open) { menu.hidden = false; requestAnimationFrame(function () { menu.classList.add('show'); }); var f = menu.querySelector('a'); if (f) f.focus(); }
      else { menu.classList.remove('show'); menu.hidden = true; }
    };
    btn.addEventListener('click', function () { setMenu(btn.getAttribute('aria-expanded') !== 'true'); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !menu.hidden) { setMenu(false); btn.focus(); } });
    menu.querySelectorAll('a').forEach(function (l) { l.addEventListener('click', function () { setMenu(false); }); });
  }

  // Countdowns and auto-hide, driven by dates set in the editor
  //   data-countdown="2026-12-20T17:00"  data-tonight="Tonight · 5pm"  data-after="See you next year"
  //   data-hide-after="2026-12-21"  (element hides from that date)
  var now = new Date();
  var day = function (d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); };
  var parse = function (s) { if (!s) return null; var m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/); return m ? new Date(+m[1], m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0)) : null; };
  document.querySelectorAll('[data-hide-after]').forEach(function (el) { var h = parse(el.getAttribute('data-hide-after')); if (h && day(now) >= day(h)) el.hidden = true; });
  document.querySelectorAll('[data-countdown]').forEach(function (el) {
    var ev = parse(el.getAttribute('data-countdown')); if (!ev) return;
    var d = Math.round((day(ev) - day(now)) / 86400000);
    el.textContent = d > 1 ? d + ' days to go' : d === 1 ? 'Tomorrow!' : d === 0 ? (el.getAttribute('data-tonight') || 'Today') : (el.getAttribute('data-after') || '');
    if (d < 0 && !el.textContent) el.hidden = true;
  });

  // Upcoming events: events.json is written from the editor's Events list
  var evBoxes = document.querySelectorAll('[data-events]');
  if (evBoxes.length) {
    var DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
    var ymd = function (d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); };
    var nth = { first: 1, second: 2, third: 3, fourth: 4 };
    var inTerm = function (d, terms) {
      if (!terms || !terms.length) return true;
      return terms.some(function (t) { var s = parse(t.start), e = parse(t.end); return s && e && d >= day(s) && d <= day(e); });
    };
    // next date on or after `from` for one event, or null
    var nextDate = function (ev, from, terms) {
      var start = parse(ev.date); if (!start) return null; start = day(start);
      var end = parse(ev.ends_on); end = end ? day(end) : null;
      var skip = (ev.skip_dates || []).map(function (s) { var x = parse(s); return x ? ymd(x) : ''; });
      var ok = function (d) { return d >= from && d >= start && (!end || d <= end) && skip.indexOf(ymd(d)) < 0 && (!ev.term_time || inTerm(d, terms)); };
      var rep = ev.repeat || 'none';
      if (rep === 'none') return ok(start) ? start : null;
      var d, i;
      if (rep === 'weekly' || rep === 'fortnightly') {
        var step = rep === 'weekly' ? 7 : 14;
        d = new Date(start);
        if (from > d) { var n = Math.ceil((from - d) / 86400000 / step); d.setDate(d.getDate() + n * step); }
        for (i = 0; i < 120; i++) { if (end && d > end) return null; if (ok(d)) return d; d.setDate(d.getDate() + step); }
        return null;
      }
      if (rep === 'monthly') {
        var wd = start.getDay(), which = ev.monthly_week || 'first';
        var base = new Date(Math.max(from, start)), y = base.getFullYear(), m = base.getMonth();
        for (i = 0; i < 36; i++, m++) {
          var first = new Date(y, m, 1);
          if (which === 'last') { d = new Date(y, m + 1, 0); while (d.getDay() !== wd) d.setDate(d.getDate() - 1); }
          else { d = new Date(first); while (d.getDay() !== wd) d.setDate(d.getDate() + 1); d.setDate(d.getDate() + 7 * ((nth[which] || 1) - 1)); if (d.getMonth() !== first.getMonth()) continue; }
          if (end && d > end) return null;
          if (ok(d)) return d;
        }
      }
      return null;
    };
    var src = (document.querySelector('[data-events-src]') || {}).getAttribute ? document.querySelector('[data-events-src]').getAttribute('data-events-src') : 'events.json';
    fetch(src, { cache: 'no-cache' }).then(function (r) { return r.json(); }).then(function (data) {
      var today = day(now);
      var list = (data.events || []).filter(function (e) { return e.show !== false; }).map(function (e) { return { e: e, d: nextDate(e, today, data.terms) }; })
        .filter(function (x) { return x.d; }).sort(function (a, b) { return a.d - b.d || String(a.e.start_time || '').localeCompare(String(b.e.start_time || '')); });
      evBoxes.forEach(function (box) {
        var homeOnly = box.getAttribute('data-home') === 'true', max = +box.getAttribute('data-max') || 6;
        var items = list.filter(function (x) { return !homeOnly || x.e.show_on_home; }).slice(0, max);
        var sec = box.closest('[data-events-section]');
        if (!items.length) { if (sec) sec.hidden = true; return; }
        box.innerHTML = items.map(function (x) {
          var e = x.e, d = x.d, t = [e.start_time, e.end_time].filter(Boolean).join(' – ');
          var img = e.image ? '<div class="ev-img" style="background-image:url(\'' + esc(String(e.image).replace(/^\//, '')) + '\')"></div>' : '';
          var btn = e.button_label && e.button_link ? '<a class="ev-btn" href="' + esc(e.button_link) + '"' + (/^https?:/.test(e.button_link) ? ' target="_blank" rel="noopener"' : '') + '>' + esc(e.button_label) + '</a>' : '';
          return '<article class="ev">' + img + '<div class="ev-body"><div class="ev-date"><span class="ev-d">' + d.getDate() + '</span><span class="ev-m">' + MON[d.getMonth()] + '</span></div>' +
            '<div class="ev-main"><h3 class="ev-t">' + esc(e.title) + '</h3><p class="ev-when">' + DAYS[d.getDay()] + (t ? ' · ' + esc(t) : '') + '</p>' +
            (e.location ? '<p class="ev-where">' + esc(e.location) + '</p>' : '') + (e.description ? '<p class="ev-p">' + esc(e.description) + '</p>' : '') + btn + '</div></div></article>';
        }).join('');
        if (sec) sec.hidden = false;
      });
    }).catch(function () { evBoxes.forEach(function (box) { var s = box.closest('[data-events-section]'); if (s) s.hidden = true; }); });
  }

  // Twinkling stars over the Christmas graphics — [left %, top %, size (% of width), delay s, duration s]
  var SPARK = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 0c.8 6.5 4.7 10.9 12 12-7.3 1.1-11.2 5.5-12 12-.8-6.5-4.7-10.9-12-12C7.3 10.9 11.2 6.5 12 0z"/></svg>';
  var STARS = [[4,16,4.8,0,3.0],[3,52,3.1,1.2,2.6],[7,82,3.6,2.0,3.2],[13,6,2.8,0.6,2.8],[31,5,3.4,1.6,3.0],
    [47,8,2.5,2.4,2.7],[62,6,3.1,0.3,3.1],[93,9,4.2,1.0,2.9],[96,38,2.8,2.2,2.6],[92,62,3.6,0.8,3.2],
    [86,90,3.4,1.8,2.8],[75,86,2.5,0.4,3.0],[56,80,2.2,2.6,2.7],[34,79,2.8,1.4,3.3],[19,79,2.2,0.9,2.9]];
  document.querySelectorAll('[data-stars]').forEach(function (box) {
    var sky = document.createElement('div'); sky.className = 'sky'; sky.setAttribute('aria-hidden', 'true');
    STARS.forEach(function (s) {
      var st = document.createElement('span'); st.className = 'star'; st.innerHTML = SPARK;
      st.style.left = s[0] + '%'; st.style.top = s[1] + '%'; st.style.width = s[2] + '%'; st.style.aspectRatio = '1';
      st.style.animationDelay = s[3] + 's'; st.style.animationDuration = s[4] + 's';
      sky.appendChild(st);
    });
    box.appendChild(sky);
  });

  // Photos fade to colour, sections rise in
  if ('IntersectionObserver' in window) {
    var thr = []; for (var k = 0; k <= 20; k++) thr.push(k / 20);
    var cio = new IntersectionObserver(function (es) { es.forEach(function (e) {
      var rb = e.rootBounds, fills = rb && e.intersectionRect.height >= rb.height * 0.5;
      e.target.classList.toggle('color', e.intersectionRatio >= 0.5 || !!fills);
    }); }, { threshold: thr });
    document.querySelectorAll('.cz').forEach(function (el) { cio.observe(el); });
    // Sections fade up as they scroll into view; items in a row arrive one after another
    // delay only the fade-up; the black & white to colour change always starts straight away
    var stagger = function (el, ms) {
      el.classList.add('rv');
      el.style.transitionDelay = el.classList.contains('cz') ? ms + 'ms,' + ms + 'ms,0s' : ms + 'ms';
    };
    var GROUPS = '.split,.cards,.grid3,.people,.mosaic,.socials,.values,.xp-hl,.facts,.btns';
    document.querySelectorAll('main > section:not(.hero):not(.h2o)').forEach(function (sec) {
      var wrap = sec.querySelector(':scope > .wrap') || sec;
      [].forEach.call(wrap.children, function (el, i) {
        if (el.matches(GROUPS) && el.children.length > 1) {
          [].forEach.call(el.children, function (c, k) { stagger(c, Math.min(k, 6) * 100); });
        } else { stagger(el, Math.min(i, 6) * 110); }
      });
    });
    var rio = new IntersectionObserver(function (es) { es.forEach(function (e) {
      if (e.isIntersecting) { e.target.classList.add('in'); rio.unobserve(e.target); }
    }); }, { rootMargin: '0px 0px -12% 0px' });
    document.querySelectorAll('.rv').forEach(function (el) { rio.observe(el); });
  } else {
    document.querySelectorAll('.cz').forEach(function (el) { el.classList.add('color'); });
    document.querySelectorAll('.rv').forEach(function (el) { el.classList.add('in'); });
  }

  // Connect form: interest chips (pre-select from ?interest=...) and send by email
  var form = document.getElementById('connectForm');
  if (form) {
    var want = new URLSearchParams(location.search).get('interest');
    form.querySelectorAll('.chip').forEach(function (c) {
      if (want && c.dataset.interest === want) c.setAttribute('aria-pressed', 'true');
      c.addEventListener('click', function () {
        c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
      });
    });
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var f = form.elements, picks = [];
      form.querySelectorAll('.chip[aria-pressed="true"]').forEach(function (c) { picks.push(c.dataset.interest); });
      var body = 'Name: ' + f.name.value + '\nEmail: ' + f.email.value + (f.phone.value ? '\nPhone: ' + f.phone.value : '') +
        (picks.length ? '\nInterested in: ' + picks.join(', ') : '') + '\n\n' + f.message.value;
      location.href = 'mailto:' + (form.getAttribute('data-to') || 'info@allawahchurch.com') + '?subject=' + encodeURIComponent('Connect with us — ' + f.name.value) +
        '&body=' + encodeURIComponent(body);
      var t = document.getElementById('thanks'); if (t) { t.hidden = false; t.focus(); }
    });
  }

  // Share button (Christmas page): menu with link, image and copy options, as on the main site
  document.querySelectorAll('[data-share]').forEach(function (sb) {
    var wrap = sb.parentNode;
    var url = new URL(sb.getAttribute('data-share-url') || location.pathname.split('/').pop() || 'index.html', location.href).href;
    var title = sb.getAttribute('data-share-title') || document.title;
    var text = sb.getAttribute('data-share-text') || '';
    var shareImg = sb.getAttribute('data-share-image');
    var pop = document.createElement('div'); pop.className = 'share-pop'; pop.hidden = true;
    pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Share this event');
    pop.innerHTML = '<div class="share-pop-h">Share this event</div>';
    var msg = document.createElement('div'); msg.className = 'share-msg'; msg.setAttribute('aria-live', 'polite');
    var note = function (t) { msg.textContent = t; };
    var copy = function (t, ok) {
      if (navigator.clipboard) navigator.clipboard.writeText(t).then(function () { note(ok); }, function () { note(t); });
      else note(t);
    };
    var opt = function (label, sub, fn) {
      var o = document.createElement('button'); o.type = 'button'; o.className = 'share-opt';
      var bl = document.createElement('b'); bl.textContent = label;
      var sp = document.createElement('span'); sp.textContent = sub;
      o.appendChild(bl); o.appendChild(sp); o.addEventListener('click', fn); pop.appendChild(o);
    };
    opt('Send a link', 'Opens your phone\u2019s share menu', function () {
      if (navigator.share) navigator.share({ title: title, text: text, url: url }).catch(function () {});
      else copy(url, 'Link copied \u2014 paste it into a message');
    });
    if (shareImg) opt('Send as an image', 'Shares the invite picture', function () {
      fetch(shareImg).then(function (r) { return r.blob(); }).then(function (blob) {
        var f = new File([blob], 'allawah-invite.jpg', { type: blob.type || 'image/jpeg' });
        if (navigator.canShare && navigator.canShare({ files: [f] })) return navigator.share({ files: [f], title: title, text: text + ' ' + url });
        var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'allawah-invite.jpg';
        document.body.appendChild(a); a.click(); a.remove();
        note('Image saved \u2014 attach it to a message or post');
      }).catch(function (e) { if (!e || e.name !== 'AbortError') note('Could not share the image on this device'); });
    });
    opt('Copy link', url.replace(/^https?:\/\//, ''), function () { copy(url, 'Link copied'); });
    pop.appendChild(msg);
    wrap.appendChild(pop);
    var toggle = function (show) {
      pop.hidden = !show; sb.setAttribute('aria-expanded', show ? 'true' : 'false');
      if (show) {
        note('');
        // open below the button when there isn't room above it (under the sticky header)
        var head = document.querySelector('.sh'), top = head ? head.getBoundingClientRect().bottom : 0;
        pop.classList.toggle('below', sb.getBoundingClientRect().top - pop.offsetHeight - 16 < top);
      }
    };
    sb.addEventListener('click', function (e) { e.stopPropagation(); toggle(pop.hidden); });
    document.addEventListener('click', function (e) { if (!pop.hidden && !pop.contains(e.target) && !sb.contains(e.target)) toggle(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !pop.hidden) { toggle(false); sb.focus(); } });
  });
})();
