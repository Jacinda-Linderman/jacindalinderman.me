/* Tiny hex "conquest" game on the home page map.
   Click/tap a hex: your Data Analyst marches there by the fastest route (highways: 3 tiles
   a turn, subways: 4, everything else: 1), claiming each tile it walks. Entering a
   neighborhood captures it, claims the tiles around it and collects its yield.
   Capture all of them for a Domination victory. Nothing resets until reload. */
(function () {
  var svg = document.querySelector('.hexmap');
  if (!svg) return;

  var R = 10, S3 = Math.sqrt(3);
  var NB = [[1, 0], [0, 1], [-1, 1], [-1, 0], [0, -1], [1, -1]];
  var FLAVOR = {
    'South Philly': '+3 Happiness (the Birds won)',
    'West Philly': '+3 Science',
    'North Philly': '+3 Science, +1 Cherry & White',
    'Old City': '+2 Culture, +1 Cobblestones',
    'Northern Liberties': '+2 Brunch',
    'Fishtown': '+5 Craft Beer',
    'Kensington': '+2 Production',
    'Frankford': '+2 Production (the El)',
    'Fairmount Park': '+3 Nature',
    'Manayunk': '+1 Hills (they climb the Wall)',
    'Germantown': '+2 History',
    'Chestnut Hill': '+3 Gold',
    'Overbrook': '+1 Housing',
    'Southwest': '+2 Food',
    'Northeast': '+2 Food',
    'Somerton': '+1 Distance from everything',
    'Airport': '+1 Trade Route (delayed)'
  };

  // short yield shown on the map (number, word) — collected when the neighborhood is captured
  var YIELD = {
    'South Philly': [3, 'Joy'], 'West Philly': [3, 'Science'], 'North Philly': [3, 'Science'],
    'Old City': [2, 'Culture'], 'Northern Liberties': [2, 'Brunch'], 'Fishtown': [5, 'Beer'],
    'Kensington': [2, 'Production'], 'Frankford': [2, 'Production'], 'Fairmount Park': [3, 'Nature'],
    'Manayunk': [1, 'Hills'], 'Germantown': [2, 'History'], 'Chestnut Hill': [3, 'Gold'],
    'Overbrook': [1, 'Housing'], 'Southwest': [2, 'Food'], 'Northeast': [2, 'Food'],
    'Somerton': [1, 'Distance'], 'Airport': [1, 'Trade']
  };

  // ---- board ----
  var tiles = {}, list = [];
  svg.querySelectorAll('.tiles polygon').forEach(function (p) {
    var t = { q: +p.dataset.q, r: +p.dataset.r, el: p };
    t.key = t.q + ',' + t.r;
    var title = p.querySelector('title');
    t.district = p.classList.contains('t-district') && title ? title.textContent : null;
    t.roads = (p.dataset.road || '').split(' ').filter(Boolean);
    t.transit = (p.dataset.transit || '').split(' ').filter(Boolean);
    tiles[t.key] = t; list.push(t);
  });
  var districts = list.filter(function (t) { return t.district; });
  function center(t) { return [R * S3 * (t.q + t.r / 2), R * 1.5 * t.r]; }
  function neighbours(t) {
    return NB.map(function (n) { return tiles[(t.q + n[0]) + ',' + (t.r + n[1])]; }).filter(Boolean);
  }

  // ---- territory + border ----
  var owned = {}, border = svg.querySelector('.border');
  function corner(q, r, k) {
    var cx = R * S3 * (q + r / 2), cy = R * 1.5 * r, a = Math.PI / 180 * (60 * k - 30);
    return (cx + R * Math.cos(a)).toFixed(1) + ',' + (cy + R * Math.sin(a)).toFixed(1);
  }
  function drawBorder() {
    var d = '';
    Object.keys(owned).forEach(function (key) {
      var c = key.split(','), q = +c[0], r = +c[1];
      NB.forEach(function (n, k) {
        if (!owned[(q + n[0]) + ',' + (r + n[1])]) d += 'M' + corner(q, r, k) + 'L' + corner(q, r, (k + 1) % 6);
      });
    });
    border.setAttribute('d', d);
  }
  function claim(t, quiet) {
    if (!t || owned[t.key]) return;
    owned[t.key] = true;
    t.el.classList.add('own');
    if (!quiet) t.el.classList.add('pop');
  }

  // ---- unit ----
  var NS = 'http://www.w3.org/2000/svg';
  var unit = document.createElementNS(NS, 'g');
  unit.setAttribute('class', 'unit');
  unit.innerHTML =
    '<ellipse class="u-shadow" cx="0" cy="7" rx="6" ry="2"/>' +
    '<circle class="u-body" cx="0" cy="0" r="6.2"/>' +
    '<path class="u-pole" d="M-1.5,4V-9"/>' +
    '<path class="u-flag" d="M-1.5,-9h7l-2,2.2l2,2.2h-7z"/>' +
    '<path class="u-chart" d="M-3.6,2.6V0.6M-1.4,2.6V-1.2M0.8,2.6V-0.2M3,2.6V-2.4"/>';
  svg.insertBefore(unit, svg.querySelector('.city-name'));
  var here = tiles['0,0'];

  // yield badges above each neighborhood
  var badges = {};
  districts.forEach(function (t) {
    var y = YIELD[t.district] || [1, 'Culture'], c = center(t);
    var g = document.createElementNS(NS, 'g');
    g.setAttribute('class', 'yield');
    g.setAttribute('transform', 'translate(' + c[0].toFixed(1) + ' ' + (c[1] - 12.5).toFixed(1) + ')');
    var label = '+' + y[0] + ' ' + y[1], w = 4 + label.length * 3.05;
    g.innerHTML = '<rect x="' + (-w / 2).toFixed(1) + '" y="-4" width="' + w.toFixed(1) + '" height="7" rx="3.5"/>' +
                  '<text y="1.6" text-anchor="middle">' + label + '</text>';
    svg.insertBefore(g, unit);
    badges[t.key] = g;
  });
  function place(t) {
    var c = center(t);
    unit.style.transform = 'translate(' + c[0] + 'px,' + c[1] + 'px)';
  }

  // ---- HUD ----
  var turn = 1, spent = 0, score = 0, captured = {}, marching = false, won = false;
  var hudTurn = document.getElementById('hud-turn');
  var hudHoods = document.getElementById('hud-hoods');
  var hudTip = document.getElementById('hud-tip');
  var toastEl = document.getElementById('toast'), toastTimer;
  function hud() {
    hudTurn.textContent = 'Turn ' + turn;
    hudHoods.textContent = Object.keys(captured).length + '/' + districts.length;
    var sc = document.getElementById('hud-score'); if (sc) sc.textContent = score;
  }
  function toast(html) {
    toastEl.innerHTML = html;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 2600);
  }

  // ---- movement ----
  function shared(a, b, key) {
    return a[key].some(function (x) { return b[key].indexOf(x) >= 0; });
  }
  function edgeCost(a, b) {
    if (shared(a, b, 'transit')) return 0.25;   // subway: 4 tiles a turn
    if (shared(a, b, 'roads')) return 1 / 3;    // highway: 3 tiles a turn
    return 1;
  }
  function path(from, to) {                      // Dijkstra over the board
    var dist = {}, prev = {}, done = {}, open = [from];
    dist[from.key] = 0;
    while (open.length) {
      open.sort(function (x, y) { return dist[x.key] - dist[y.key]; });
      var t = open.shift();
      if (done[t.key]) continue;
      done[t.key] = true;
      if (t === to) break;
      neighbours(t).forEach(function (n) {
        var d = dist[t.key] + edgeCost(t, n);
        if (dist[n.key] === undefined || d < dist[n.key] - 1e-9) { dist[n.key] = d; prev[n.key] = t; open.push(n); }
      });
    }
    if (dist[to.key] === undefined) return [];
    var out = [], k = to;
    while (k !== from) { out.unshift(k); k = prev[k.key]; }
    return out;
  }
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function ring2(t) {
    return list.filter(function (o) {
      var dq = o.q - t.q, dr = o.r - t.r;
      return Math.max(Math.abs(dq), Math.abs(dr), Math.abs(dq + dr)) <= 2;
    });
  }
  function step(t) {
    spent += edgeCost(here, t);
    turn = 1 + Math.floor(spent + 1e-9);
    here = t; place(t);
    claim(t);
    if (t.district && !captured[t.district]) {
      captured[t.district] = true;
      t.el.classList.add('captured');
      ring2(t).forEach(function (n, i) { setTimeout(function () { claim(n); drawBorder(); }, 40 * i); });
      var y = YIELD[t.district] || [1, 'Culture'];
      score += y[0];
      if (badges[t.key]) badges[t.key].classList.add('collected');
      toast('<b>' + t.district + '</b> joins your city. ' + (FLAVOR[t.district] || '+1 Culture'));
    }
    drawBorder();
    hud();
    if (!won && Object.keys(captured).length === districts.length) {
      won = true;
      setTimeout(victory, 1100);
    }
  }
  function march(target) {
    if (marching || target === here) return;
    var route = path(here, target);
    if (!route.length) return;
    marching = true;
    var from = here, fast = route.some(function (t, i) { return edgeCost(i ? route[i - 1] : from, t) < 1; });
    hudTip.textContent = fast ? 'Marching (taking the fast route)…' : 'Marching…';
    (function next() {
      if (!route.length) { marching = false; hudTip.textContent = 'Tap a hex to march your Data Analyst'; return; }
      var t = route.shift(), c = edgeCost(here, t);
      step(t);
      setTimeout(next, reduce ? 0 : Math.max(80, 260 * c));
    })();
  }
  svg.addEventListener('click', function (e) {
    var p = e.target.closest('.tiles polygon');
    if (p) march(tiles[p.dataset.q + ',' + p.dataset.r]);
  });

  function victory() {
    var d = document.getElementById('victory');
    var txt = document.getElementById('victory-text');
    if (txt) txt.textContent = 'You took all ' + districts.length + ' neighborhoods of Philadelphia in ' +
      turn + ' turns, with a score of ' + score + '. Wanna play Civ with me?';
    if (d && d.showModal && !d.open) d.showModal();
  }

  // ---- found the city ----
  claim(here, true);
  place(here);
  drawBorder();
  hud();
  neighbours(here).forEach(function (n, i) {
    setTimeout(function () { claim(n); drawBorder(); }, 450 + i * 110);
  });
})();
