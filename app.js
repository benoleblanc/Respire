(function () {
  'use strict';

  /* ---------- Données (le catalogue vient de catalogue.js, généré avec la musique) ---------- */
  var CAT = window.CATALOGUE;
  // Un rythme = inspiration (insp), puis éventuellement « encore » (insp2, la petite inspiration en plus du
  // soupir cyclique), puis expiration (exp). Les rythmes 6-6, 5-5 et 4-6 n'ont pas d'insp2.
  var RYTHMES = CAT.rythmes.map(function (r) {
    var i2 = r.insp2 || 0;
    return {
      id: r.id, nom: r.nom || r.id, insp: r.insp, insp2: i2, exp: r.exp,
      desc: i2 ? 'Inspire ' + r.insp + ' s, encore ' + i2 + ' s, expire ' + r.exp + ' s'
               : 'Inspire ' + r.insp + ' s, expire ' + r.exp + ' s',
      libelle: i2 ? 'soupir cyclique' : 'rythme ' + r.id
    };
  });
  // « Silence » n'a pas de fichier : il s'ajoute ici aux musiques du catalogue (muet = rien à charger ni à jouer).
  var STYLES = CAT.styles.concat([{ id: 'silence', nom: 'Silence', instrument: 'Sans son', muet: true }]);
  var DUREES = CAT.durees.map(function (d) { return { id: d, titre: d + ' min' }; });
  var VUES = [
    { id: 'colline', titre: 'Colline' },
    { id: 'lac', titre: 'Lac' },
    { id: 'soleil', titre: 'Soleil' },
    { id: 'nuit', titre: 'Nuit' }
  ];

  // Au premier démarrage, on présélectionne le premier choix de chaque liste (l'ordre des listes est l'ordre de préférence).
  var etat = { rythme: RYTHMES[0].id, style: STYLES[0].id, duree: 5, vue: 'colline', vibration: false };
  // Les vignettes de l'accueil gardent leur apparence d'origine (rythme 6-6), quel que soit l'ordre des rythmes.
  var RYTHME_VIGNETTE = RYTHMES.filter(function (r) { return r.id === '6-6'; })[0] || RYTHMES[0];
  var LISTES = { rythme: RYTHMES, style: STYLES, duree: DUREES, vue: VUES, vibration: [{ id: false }, { id: true }] };
  try {
    var sauve = JSON.parse(localStorage.getItem('respire2') || '{}');
    Object.keys(etat).forEach(function (k) {
      if (sauve[k] != null && LISTES[k].some(function (o) { return o.id === sauve[k]; })) etat[k] = sauve[k];
    });
  } catch (e) { /* stockage indisponible : valeurs par défaut */ }
  function sauvegarder() { try { localStorage.setItem('respire2', JSON.stringify(etat)); } catch (e) {} }

  function rythmeCourant() { return RYTHMES.filter(function (r) { return r.id === etat.rythme; })[0] || RYTHMES[0]; }
  function styleCourant() { return STYLES.filter(function (s) { return s.id === etat.style; })[0] || STYLES[0]; }

  /* ---------- Courbe de respiration ---------- */
  // 0 = bas, 1 = haut. Monte pendant l'inspiration, redescend pendant l'expiration.
  // Soupir cyclique : la montée se fait en deux temps (la grande inspiration jusqu'à 82 %, puis « encore »).
  function niveau(t, r) {
    var i2 = r.insp2 || 0, cyc = r.insp + i2 + r.exp, p = ((t % cyc) + cyc) % cyc;
    if (!i2) {
      return p < r.insp ? 0.5 * (1 - Math.cos(Math.PI * p / r.insp))
                        : 0.5 * (1 + Math.cos(Math.PI * (p - r.insp) / r.exp));
    }
    var A = 0.82;
    if (p < r.insp) return A * 0.5 * (1 - Math.cos(Math.PI * p / r.insp));
    if (p < r.insp + i2) return A + (1 - A) * 0.5 * (1 - Math.cos(Math.PI * (p - r.insp) / i2));
    return 0.5 * (1 + Math.cos(Math.PI * (p - r.insp - i2) / r.exp));
  }
  function lerp(x, y, k) { return x + (y - x) * k; }
  function mix(c1, c2, k) {
    return 'rgb(' + Math.round(lerp(c1[0], c2[0], k)) + ',' + Math.round(lerp(c1[1], c2[1], k)) + ',' + Math.round(lerp(c1[2], c2[2], k)) + ')';
  }

  /* ---------- Les trois images ---------- */
  function dessinerColline(ctx, W, H, t, r) {
    var g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#122a3d'); g.addColorStop(1, '#1d3b4a');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    var cx = W * 0.3, ps = W / 15, base = H * 0.80, amp = H * 0.46;
    if (W > H) { ps = H / 15 * 1.2; cx = W * 0.35; }
    function yAt(tt) { return base - niveau(tt, r) * amp; }
    var pts = [];
    for (var x = -4; x <= W + 4; x += 4) { pts.push([x, yAt(t + (x - cx) / ps)]); }
    ctx.beginPath(); ctx.moveTo(pts[0][0], H);
    pts.forEach(function (p) { ctx.lineTo(p[0], p[1]); });
    ctx.lineTo(pts[pts.length - 1][0], H); ctx.closePath();
    var f = ctx.createLinearGradient(0, H * 0.3, 0, H);
    f.addColorStop(0, 'rgba(90,160,150,.38)'); f.addColorStop(1, 'rgba(20,50,60,.15)');
    ctx.fillStyle = f; ctx.fill();
    ctx.lineWidth = Math.max(2.5, W * 0.007); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath(); var d1 = true;
    pts.forEach(function (p) { if (p[0] <= cx) { if (d1) { ctx.moveTo(p[0], p[1]); d1 = false; } else ctx.lineTo(p[0], p[1]); } });
    ctx.strokeStyle = 'rgba(180,215,215,.30)'; ctx.stroke();
    ctx.beginPath(); var d2 = true;
    pts.forEach(function (p) { if (p[0] >= cx) { if (d2) { ctx.moveTo(p[0], p[1]); d2 = false; } else ctx.lineTo(p[0], p[1]); } });
    ctx.strokeStyle = 'rgba(200,236,230,.9)'; ctx.stroke();
    var y = yAt(t), rd = Math.max(8, Math.min(W, H) * 0.022);
    var halo = ctx.createRadialGradient(cx, y, 2, cx, y, rd * 4);
    halo.addColorStop(0, 'rgba(242,200,121,.55)'); halo.addColorStop(1, 'rgba(242,200,121,0)');
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(cx, y, rd * 4, 0, 7); ctx.fill();
    ctx.fillStyle = '#f2c879'; ctx.beginPath(); ctx.arc(cx, y, rd, 0, 7); ctx.fill();
  }

  var ETOILES = (function () {
    var s = 7, a = [];
    for (var i = 0; i < 26; i++) {
      s = (s * 9301 + 49297) % 233280; var x = s / 233280;
      s = (s * 9301 + 49297) % 233280; var y = s / 233280;
      a.push([x, y * 0.4, 0.4 + (i % 3) * 0.3]);
    }
    return a;
  })();

  function dessinerLac(ctx, W, H, t, r, maintenant) {
    var h = niveau(t, r);
    var sky = ctx.createLinearGradient(0, 0, 0, H);
    sky.addColorStop(0, '#0d1d33'); sky.addColorStop(1, '#2a4a62');
    ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255,255,255,.7)';
    ETOILES.forEach(function (s) { ctx.beginPath(); ctx.arc(s[0] * W, s[1] * H, s[2] * (W > 600 ? 1.6 : 1), 0, 7); ctx.fill(); });
    ctx.fillStyle = '#17304a'; ctx.beginPath(); ctx.moveTo(0, H * 0.62);
    [[.12, .50], [.25, .58], [.42, .44], [.60, .57], [.78, .47], [1, .60]].forEach(function (p) { ctx.lineTo(p[0] * W, p[1] * H); });
    ctx.lineTo(W, H); ctx.lineTo(0, H); ctx.closePath(); ctx.fill();
    var top = H * (0.80 - 0.46 * h);
    ctx.beginPath(); ctx.moveTo(0, H);
    for (var x = 0; x <= W; x += 4) {
      ctx.lineTo(x, top + Math.sin(x * 0.018 + maintenant * 0.9) * 4 + Math.sin(x * 0.041 - maintenant * 1.3) * 2.2);
    }
    ctx.lineTo(W, H); ctx.closePath();
    var wg = ctx.createLinearGradient(0, top, 0, H);
    wg.addColorStop(0, 'rgba(120,190,205,.85)'); wg.addColorStop(1, 'rgba(18,60,84,.97)');
    ctx.fillStyle = wg; ctx.fill();
    ctx.lineWidth = 1.5; ctx.lineCap = 'round';
    for (var i = 0; i < 9; i++) {
      var ry = top + 18 + i * ((H - top - 24) / 9), rx = ((i * 97) % 100) / 100 * W, sh = Math.sin(maintenant * 0.6 + i) * 10;
      ctx.strokeStyle = 'rgba(220,245,250,' + (0.22 - i * 0.015) + ')';
      ctx.beginPath(); ctx.moveTo(rx + sh - 22, ry); ctx.lineTo(rx + sh + 22, ry); ctx.stroke();
    }
  }

  function dessinerSoleil(ctx, W, H, t, r, maintenant) {
    var h = niveau(t, r), hor = H * 0.72, R = Math.min(W, H) * 0.13;
    var top = mix([13, 24, 48], [74, 112, 168], h), mid = mix([34, 40, 74], [226, 150, 128], h), low = mix([42, 48, 84], [250, 196, 120], h);
    var sky = ctx.createLinearGradient(0, 0, 0, hor);
    sky.addColorStop(0, top); sky.addColorStop(0.65, mid); sky.addColorStop(1, low);
    ctx.fillStyle = sky; ctx.fillRect(0, 0, W, hor);
    var sy = hor + R * 1.1 - h * (hor - H * 0.30 + R * 1.1);
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, hor); ctx.clip();
    var gr = R * (2.2 + 2.2 * h);
    var glow = ctx.createRadialGradient(W / 2, sy, R * 0.6, W / 2, sy, gr * 2);
    glow.addColorStop(0, 'rgba(255,214,140,' + (0.25 + 0.45 * h) + ')'); glow.addColorStop(1, 'rgba(255,214,140,0)');
    ctx.fillStyle = glow; ctx.fillRect(0, 0, W, hor);
    ctx.fillStyle = mix([240, 200, 150], [255, 232, 176], h); ctx.beginPath(); ctx.arc(W / 2, sy, R, 0, 7); ctx.fill();
    ctx.restore();
    var wg = ctx.createLinearGradient(0, hor, 0, H);
    wg.addColorStop(0, mix([30, 44, 70], [96, 110, 140], h)); wg.addColorStop(1, '#0d1a28');
    ctx.fillStyle = wg; ctx.fillRect(0, hor, W, H - hor);
    for (var i = 0; i < 12; i++) {
      var ry = hor + 8 + i * ((H - hor - 12) / 12), wv = R * (0.9 - i * 0.05) * (0.4 + h) * (1 + 0.15 * Math.sin(maintenant * 1.2 + i));
      ctx.strokeStyle = 'rgba(255,222,160,' + (0.5 * h * (1 - i / 14)) + ')'; ctx.lineWidth = 2.5; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(W / 2 - wv, ry); ctx.lineTo(W / 2 + wv, ry); ctx.stroke();
    }
    ctx.fillStyle = 'rgba(8,16,26,.85)'; ctx.fillRect(0, hor - 1, W, 2);
  }

  // « Nuit » : des gris sur du noir, pour émettre très peu de lumière. La lune monte et passe du croissant à la
  // pleine lune pendant l'inspiration, puis redescend et décroît pendant l'expiration.
  function dessinerNuit(ctx, W, H, t, r, maintenant) {
    var h = niveau(t, r), R = Math.min(W, H) * 0.17, x = W / 2, y = H * (0.62 - 0.17 * h);
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    ETOILES.forEach(function (s, i) {   // quelques étoiles pâles qui scintillent doucement
      ctx.fillStyle = 'rgba(190,190,200,' + (0.38 + 0.18 * Math.sin(maintenant * 0.7 + i * 1.9)) + ')';
      ctx.beginPath(); ctx.arc(s[0] * W, s[1] * 2.2 * H, s[2] * (W > 600 ? 1.8 : 1.25), 0, 7); ctx.fill();
    });
    var halo = ctx.createRadialGradient(x, y, R * 0.8, x, y, R * 2.6);
    halo.addColorStop(0, 'rgba(150,150,165,' + (0.03 + 0.09 * h) + ')'); halo.addColorStop(1, 'rgba(150,150,165,0)');
    ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(x, y, R * 2.6, 0, 7); ctx.fill();
    ctx.fillStyle = '#121214'; ctx.beginPath(); ctx.arc(x, y, R, 0, 7); ctx.fill();   // partie dans l'ombre
    // Partie éclairée : le bord droit, puis la limite de l'ombre (une demi-ellipse). f = fraction éclairée.
    var f = 0.14 + 0.86 * h;
    ctx.save(); ctx.beginPath();
    ctx.arc(x, y, R, -Math.PI / 2, Math.PI / 2);
    ctx.ellipse(x, y, R * Math.abs(1 - 2 * f), R, 0, Math.PI / 2, -Math.PI / 2, f < 0.5);
    ctx.closePath(); ctx.fillStyle = '#8e8e94'; ctx.fill(); ctx.clip();
    [[-.30, -.28, .24], [.22, -.40, .13], [.34, .10, .21], [-.08, .36, .17], [-.48, .16, .11], [.12, -.04, .09]].forEach(function (m) {
      var mx = x + m[0] * R, my = y + m[1] * R, mr = m[2] * R * 1.5;   // les « mers » de la lune, aux bords flous
      var mer = ctx.createRadialGradient(mx, my, 0, mx, my, mr);
      mer.addColorStop(0, 'rgba(60,60,68,.24)'); mer.addColorStop(0.5, 'rgba(60,60,68,.16)'); mer.addColorStop(1, 'rgba(60,60,68,0)');
      ctx.fillStyle = mer; ctx.beginPath(); ctx.arc(mx, my, mr, 0, 7); ctx.fill();
    });
    ctx.restore();
  }

  var DESSINS = { colline: dessinerColline, lac: dessinerLac, soleil: dessinerSoleil, nuit: dessinerNuit };

  /* ---------- Vibration ---------- */
  // Durées en millisecondes : moyenne = 500, courte = 250 (assez longues pour être senties, téléphone posé sur le ventre).
  // Pour « expire » : vibration, silence, vibration.
  var VIBRATIONS = { inspire: 500, encore: 250, expire: [500, 250, 500] };
  // Seuls les appareils tactiles qui savent vibrer (en pratique Android) voient l'interrupteur. iPhone et iPad ne le
  // permettent pas, Firefox non plus, et un ordinateur n'a pas de moteur de vibration.
  var PEUT_VIBRER = typeof navigator.vibrate === 'function' && !!window.matchMedia &&
    window.matchMedia('(pointer: coarse)').matches && !/Firefox/i.test(navigator.userAgent);
  function vibrer(motif) { if (PEUT_VIBRER) { try { navigator.vibrate(motif); } catch (e) {} } }

  /* ---------- Accueil ---------- */
  var goBtn = document.getElementById('go'), statut = document.getElementById('statut'), vibBtn = document.getElementById('vib');

  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

  function construireOptions(conteneur, liste, cle, rendu) {
    conteneur.innerHTML = '';
    liste.forEach(function (o) {
      var b = el('button', 'opt'); b.type = 'button'; b.dataset.id = o.id;
      rendu(b, o);
      b.addEventListener('click', function () {
        etat[cle] = o.id;
        if (cle === 'rythme' && o.insp2) etat.duree = 5;   // le soupir cyclique a été étudié sur des séances de 5 minutes
        sauvegarder(); majSelection();
      });
      conteneur.appendChild(b);
    });
  }
  function majSelection() {
    [['opt-rythme', 'rythme'], ['opt-style', 'style'], ['opt-duree', 'duree'], ['opt-vue', 'vue']].forEach(function (p) {
      document.querySelectorAll('#' + p[0] + ' button').forEach(function (b) {
        b.setAttribute('aria-pressed', String(b.dataset.id) === String(etat[p[1]]) ? 'true' : 'false');
      });
    });
    document.getElementById('d-rythme').textContent = rythmeCourant().desc.toLowerCase();
    var st = styleCourant();
    document.getElementById('desc-style').textContent = st.instrument + ' · ' +
      (st.muet ? (PEUT_VIBRER ? "Aucune musique : laisse-toi guider par l'image ou la vibration."
                              : "Aucune musique : laisse-toi guider par l'image.") : st.desc);
    goBtn.textContent = 'Commencer (' + etat.duree + ' min)';
    vibBtn.setAttribute('aria-pressed', etat.vibration ? 'true' : 'false');
    document.getElementById('vib-etat').textContent = etat.vibration ? 'oui' : 'non';
  }
  function vignettes() {
    document.querySelectorAll('#opt-vue canvas').forEach(function (cv) {
      var d = Math.min(window.devicePixelRatio || 1, 2), w = cv.clientWidth, h = cv.clientHeight;
      if (!w || !h) return;
      cv.width = Math.round(w * d); cv.height = Math.round(h * d);
      var c = cv.getContext('2d'); c.setTransform(d, 0, 0, d, 0, 0);
      // la vignette « Nuit » montre un croissant, plus reconnaissable qu'une lune presque pleine
      DESSINS[cv.dataset.vue](c, w, h, cv.dataset.vue === 'nuit' ? 2.6 : 4.5, RYTHME_VIGNETTE, 2);
    });
  }
  function construireAccueil() {
    construireOptions(document.getElementById('opt-rythme'), RYTHMES, 'rythme', function (b, o) {
      b.innerHTML = '<span class="t">' + o.nom + '</span>';
    });
    construireOptions(document.getElementById('opt-style'), STYLES, 'style', function (b, o) {
      b.innerHTML = '<span class="t">' + o.nom + '</span>';
    });
    construireOptions(document.getElementById('opt-duree'), DUREES, 'duree', function (b, o) {
      b.innerHTML = '<span class="t">' + o.titre + '</span>';
    });
    construireOptions(document.getElementById('opt-vue'), VUES, 'vue', function (b, o) {
      b.innerHTML = '<canvas data-vue="' + o.id + '"></canvas><span class="t">' + o.titre + '</span>';
    });
    majSelection();
    vignettes();
  }

  /* ---------- Moteur audio ---------- */
  // Chaque fichier contient 5 morceaux d'un cycle : les 4 accords + la fin. On les enchaîne avec Web Audio,
  // chacun démarrant exactement un cycle après le précédent. Les résonances se superposent comme dans
  // une seule longue pièce. La durée de la séance est donc au choix (3, 5 ou 10 minutes).
  var AC = window.AudioContext || window.webkitAudioContext;
  var ac = null, master = null, noeuds = [], T0 = 0, D = 0, tampon = { url: null, buf: null };
  var PREPARATION = 3;   // secondes de préparation avant la première inspiration (compte à rebours à l'écran)

  function decoder(ab) {
    return new Promise(function (ok, ko) {
      var p = ac.decodeAudioData(ab, ok, ko);
      if (p && p.catch) p.catch(ko);
    });
  }
  // Télécharge le fichier ; en cas d'échec passager (réseau instable, serveur local lent, fichier verrouillé un instant
  // par un logiciel de synchronisation), on réessaie deux fois avant d'abandonner.
  function recuperer(url, essai) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status + ' pour ' + url); return r.arrayBuffer(); })
      .catch(function (e) {
        if (essai >= 2) throw e;
        return new Promise(function (ok) { setTimeout(ok, 900); }).then(function () { return recuperer(url, essai + 1); });
      });
  }
  function charger(url) {
    if (tampon.url === url) return Promise.resolve(tampon.buf);
    return recuperer(url, 0).then(decoder).then(function (b) { tampon = { url: url, buf: b }; return b; });
  }
  function nettoyer() {
    vibrer(0);   // coupe une vibration en cours
    noeuds.forEach(function (s) { try { s.stop(); } catch (e) {} try { s.disconnect(); } catch (e) {} });
    noeuds = [];
    if (master) { try { master.disconnect(); } catch (e) {} master = null; }
  }
  function planifier(buf, r) {
    var cyc = r.insp + (r.insp2 || 0) + r.exp, n = Math.round(D / cyc);
    var PRE = CAT.pre, TAIL = CAT.tail, GAP = CAT.gap, reg = PRE + cyc + TAIL, stride = reg + GAP;
    // Fondu d'entrée (1,5 s) et de sortie (16 s) : sauf pour les styles qui le refusent (la voix, dont chaque mot doit s'entendre).
    var fondu = styleCourant().fondu !== false;
    master = ac.createGain(); master.gain.value = fondu ? 0 : 1; master.connect(ac.destination);
    T0 = ac.currentTime + 0.4 + PREPARATION;   // T0 = début de la première inspiration
    if (!buf) return;   // « Silence » : rien à jouer, l'horloge audio sert seulement à l'image et à la vibration
    for (var i = 0; i < n; i++) {
      var seg = i === n - 1 ? 4 : (i === n - 2 ? 3 : i % 4);
      var s = ac.createBufferSource(); s.buffer = buf; s.connect(master);
      var ts = T0 + i * cyc - PRE, off = seg * stride, dur = reg;
      if (i === 0) { ts = T0; off += PRE; dur -= PRE; }
      s.start(ts, off, dur); noeuds.push(s);
    }
    if (!fondu) return;
    var FI = 1.5, FO = 16, cin = new Float32Array(64), cout = new Float32Array(64);
    for (var k = 0; k < 64; k++) {
      cin[k] = Math.pow(Math.sin(k / 63 * Math.PI / 2), 2);
      cout[k] = Math.pow(Math.cos(k / 63 * Math.PI / 2), 2);
    }
    master.gain.setValueCurveAtTime(cin, T0, FI);
    master.gain.setValueCurveAtTime(cout, T0 + D - FO, FO);
  }
  // Temps écoulé dans la séance, d'après l'horloge audio (moins la latence de sortie quand le navigateur la connaît).
  function tempsSeance() { return ac.currentTime - T0 - (ac.outputLatency || 0); }

  /* ---------- Séance ---------- */
  var accueil = document.getElementById('accueil'), seance = document.getElementById('seance'), fin = document.getElementById('fin');
  var cv = document.getElementById('c'), ctx = cv.getContext('2d');
  var phaseEl = document.getElementById('phase'), countEl = document.getElementById('count'), remainEl = document.getElementById('remain');
  var pauseBtn = document.getElementById('pause');
  var W = 0, H = 0, dpr = 1, actif = false, verrou = null;
  var dernierRepere = -1;   // dernière phase signalée par une vibration (numéro qui ne fait qu'augmenter)

  function montrer(ecran) {
    accueil.hidden = ecran !== 'accueil'; seance.hidden = ecran !== 'seance'; fin.hidden = ecran !== 'fin';
    // Avec l'image « Nuit », la séance et l'écran de fin restent sombres.
    seance.classList.toggle('nuit', etat.vue === 'nuit'); fin.classList.toggle('nuit', etat.vue === 'nuit');
    document.body.classList.toggle('nuit', etat.vue === 'nuit' && ecran !== 'accueil');
    if (ecran === 'accueil') requestAnimationFrame(vignettes);
  }
  function redimensionner() {
    var rc = cv.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.round(rc.width), h = Math.round(rc.height);
    if (w !== W || h !== H || d !== dpr) { W = w; H = h; dpr = d; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function mmss(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }

  function image() {
    if (!actif) return;
    redimensionner();
    var r = rythmeCourant(), i2 = r.insp2 || 0, cyc = r.insp + i2 + r.exp;
    // L'image lit l'horloge audio : aucune horloge séparée, donc aucun décalage possible.
    var brut = tempsSeance(), t = Math.max(0, brut);
    if (t >= D) { terminer(); return; }
    ctx.clearRect(0, 0, W, H);
    DESSINS[etat.vue](ctx, W, H, t, r, performance.now() / 1000);
    if (brut < 0) {   // préparation : l'image attend en bas, compte à rebours 3, 2, 1
      phaseEl.textContent = 'Prépare-toi';
      countEl.textContent = Math.min(PREPARATION, Math.ceil(-brut));
    } else {
      var p = ((t % cyc) + cyc) % cyc;
      var phase = p < r.insp ? 0 : (p < r.insp + i2 ? 1 : 2);   // 0 inspire, 1 encore, 2 expire
      var debut = [0, r.insp, r.insp + i2][phase];
      phaseEl.textContent = ['Inspire', 'Encore', 'Expire'][phase];
      countEl.textContent = Math.ceil([r.insp, r.insp + i2, cyc][phase] - p);
      // Vibration au début de chaque phase, sur la même horloge que la musique et l'image.
      // Rien en pause, ni si on découvre la phase en retard (écran revenu après une absence).
      var repere = Math.floor(t / cyc) * 3 + phase;
      if (repere > dernierRepere && ac.state === 'running') {
        dernierRepere = repere;
        if (etat.vibration && p - debut < 0.5) vibrer(VIBRATIONS[['inspire', 'encore', 'expire'][phase]]);
      }
    }
    remainEl.textContent = mmss(D - t);
    requestAnimationFrame(image);
  }

  function garderEcranAllume() {
    try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(function (l) { verrou = l; }).catch(function () {}); } catch (e) {}
  }
  function relacherEcran() { try { if (verrou) { verrou.release(); verrou = null; } } catch (e) {} }
  document.addEventListener('visibilitychange', function () { if (actif && document.visibilityState === 'visible') garderEcranAllume(); });

  function demarrer() {
    if (!AC) { statut.textContent = "Ce navigateur ne sait pas jouer la musique de l'app."; return; }
    var muet = !!styleCourant().muet;
    statut.textContent = muet ? '' : 'Chargement de la musique…'; goBtn.disabled = true;
    // La création et la reprise du contexte audio doivent se faire pendant le geste de l'utilisateur.
    if (!ac) ac = new AC();
    // En silence, on ne prend pas la main sur le son du téléphone.
    try { if (navigator.audioSession) navigator.audioSession.type = muet ? 'auto' : 'playback'; } catch (e) {}
    ac.resume();
    var r = rythmeCourant();
    var url = 'musique/' + etat.style + '_' + r.id + '_majeur.mp3';
    (muet ? Promise.resolve(null) : charger(url)).then(function (buf) {
      nettoyer();
      D = etat.duree * 60;
      dernierRepere = -1;
      planifier(buf, r);
      statut.textContent = '';
      montrer('seance'); actif = true; pauseBtn.textContent = 'Pause';
      garderEcranAllume();
      requestAnimationFrame(image);
    }).catch(function (e) {
      console.error('Respire : impossible de démarrer la séance (' + url + ')', e);   // la vraie cause, visible dans la console (F12)
      statut.textContent = "Impossible de charger la musique. Vérifie ta connexion et réessaie.";
    }).then(function () { goBtn.disabled = false; });
  }
  function arreter() {
    actif = false; nettoyer(); relacherEcran();
    if (ac && ac.state === 'suspended') ac.resume();
    montrer('accueil');
  }
  function terminer() {
    actif = false; nettoyer(); relacherEcran();
    var r = rythmeCourant();
    document.getElementById('fin-detail').textContent =
      etat.duree + ' minutes, ' + styleCourant().nom + ', ' + r.libelle + '.';
    montrer('fin');
  }

  goBtn.addEventListener('click', demarrer);
  document.getElementById('stop').addEventListener('click', arreter);
  pauseBtn.addEventListener('click', function () {
    if (!ac) return;
    if (ac.state === 'running') { ac.suspend(); vibrer(0); pauseBtn.textContent = 'Reprendre'; }
    else { ac.resume(); pauseBtn.textContent = 'Pause'; garderEcranAllume(); }
  });
  document.getElementById('again').addEventListener('click', demarrer);
  document.getElementById('home').addEventListener('click', function () { montrer('accueil'); });
  window.addEventListener('resize', function () { if (!accueil.hidden) vignettes(); });

  vibBtn.hidden = !PEUT_VIBRER;
  vibBtn.addEventListener('click', function () {
    etat.vibration = !etat.vibration; sauvegarder(); majSelection();
    vibrer(etat.vibration ? VIBRATIONS.inspire : 0);   // un essai immédiat : on vérifie que le téléphone vibre
  });

  construireAccueil();

  /* ---------- Application installable et hors-ligne (PWA) ---------- */
  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('sw.js').catch(function () {}); });
  }
})();
