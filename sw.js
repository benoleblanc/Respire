/* Service worker de Respire : l'app fonctionne hors-ligne une fois installée.

   Stratégie « réseau d'abord, cache en secours » :
   - en ligne, on prend toujours la dernière version des fichiers (donc aucune mise à jour à gérer à la main,
     même quand la musique est régénérée) et on en garde une copie ;
   - hors-ligne (ou si le réseau met plus de 5 secondes à répondre), on sert la copie gardée.
   Les fichiers de l'application sont copiés dès l'installation. Chaque musique est copiée la première fois
   qu'elle est jouée : une musique déjà écoutée une fois peut donc être rejouée sans connexion. */
const VERSION = 'respire-v1';   // à changer seulement pour vider tout le cache d'un coup
const FICHIERS = [
  './', 'index.html', 'apropos.html', 'style.css', 'app.js', 'catalogue.js', 'manifest.webmanifest',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png'
];
const DELAI = 5000;

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(VERSION).then(function (c) { return c.addAll(FICHIERS); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys()
      .then(function (noms) { return Promise.all(noms.filter(function (n) { return n !== VERSION; }).map(function (n) { return caches.delete(n); })); })
      .then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET' || req.headers.has('range') || new URL(req.url).origin !== location.origin) return;
  e.respondWith(reseauPuisCache(req));
});

async function reseauPuisCache(req) {
  var cache = await caches.open(VERSION);
  var reseau = fetch(req).then(function (rep) {
    if (rep.status === 200) cache.put(req, rep.clone());   // on garde une copie pour le mode hors-ligne
    return rep;
  });
  reseau.catch(function () {});   // évite une erreur « non gérée » si on a déjà répondu avec la copie
  try {
    return await Promise.race([reseau, new Promise(function (_, ko) { setTimeout(function () { ko(new Error('réseau trop lent')); }, DELAI); })]);
  } catch (err) {
    var copie = await cache.match(req, { ignoreSearch: true });
    if (!copie && req.mode === 'navigate') copie = await cache.match('index.html');
    return copie || reseau;   // sans copie : on attend encore le réseau (ou l'erreur normale du navigateur)
  }
}
