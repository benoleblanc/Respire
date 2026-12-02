# Respire

Application de **cohérence cardiaque** (respiration rythmée) accompagnée de musique.

## L'application

Une application web (HTML, CSS, JavaScript, sans dépendance) à la racine du dépôt :

- `index.html`, `style.css`, `app.js`, `catalogue.js` : l'accueil, la séance plein écran et l'écran de fin.
- **Rythme** : 6-6, 5-5 ou 4-6 (inspiration-expiration, en secondes), ou le **soupir cyclique** (voir plus bas).
- **Musique** : quatre pièces au choix (voir plus bas), ou **Silence** (aucun son : image et vibration seulement).
- **Durée** : 3, 5 ou 10 minutes.
- **Image** : colline, lac, soleil ou **nuit** (une lune grise sur fond noir ; texte, boutons et écran de fin assombris),
  selon l'humeur du jour.
- **Vibration** (désactivée au départ), sur les téléphones Android : 500 ms pour inspirer, deux fois 500 ms pour expirer, 250 ms
  pour « encore ». Réglage : `VIBRATIONS` dans `app.js`. L'interrupteur est caché sur les appareils qui ne peuvent pas vibrer
  (iPhone, iPad, Firefox, ordinateur). L'écran doit rester allumé.
- Pause, arrêt, temps restant. L'écran reste allumé pendant la séance quand le navigateur le permet.
- Les derniers choix de l'utilisateur sont mémorisés sur son appareil.

Pour l'essayer en local : `npm run dev` (ou `python -m http.server 8000`), puis ouvrir `http://localhost:8000`.

## Page « À propos »

`apropos.html` présente l'application, son mode d'emploi, la différence entre 6-6, 5-5 et 4-6, la cohérence cardiaque
et ses bienfaits **avec les références scientifiques** (9 références, citées dans le texte). Elle est accessible par le lien
« À propos » à côté du titre de l'accueil.

C'est une vraie page HTML (et non un écran de l'application) pour que les moteurs de recherche puissent l'indexer :
titre et description propres, un seul `h1`, des titres `h2`/`h3` qui contiennent les mots clés (cohérence cardiaque,
respiration synchronisée, respiration guidée, 6-6 / 5-5 / 4-6…), un sommaire, et des données structurées (FAQ, JSON-LD).
Le texte reste volontairement nuancé : les études sur la cohérence cardiaque sont souvent petites et de qualité inégale.
Si tu modifies une affirmation, vérifie-la dans la source citée.

**Mode test : `noindex`.** Tant que le site est en test, `index.html` et `apropos.html` contiennent
`<meta name="robots" content="noindex">` (repérable par le commentaire « MODE TEST »). Les moteurs de recherche
n'indexent donc pas le site. **Avant la publication, retire cette ligne dans les deux fichiers**, sinon le site ne
sera jamais trouvé sur Google. N'ajoute pas de `robots.txt` qui bloque l'accès au site : un robot qui n'a pas le droit
de lire la page ne verrait jamais la balise `noindex`.

Une fois l'application hébergée, il restera à ajouter l'adresse du site (balise `canonical`, `og:url`, `sitemap.xml`).

## Application installable et hors-ligne (PWA)

Respire peut s'installer sur l'écran d'accueil d'un téléphone ou d'un ordinateur et fonctionner sans connexion.

- `manifest.webmanifest` : nom, couleurs et icônes de l'application. `icons/` : les icônes, dessinées par `outils/creer_icones.py`.
- `sw.js` : le service worker. « Réseau d'abord, cache en secours » : en ligne, on prend toujours les derniers fichiers
  (aucune mise à jour à gérer à la main) ; hors-ligne, on sert la copie gardée. Les fichiers de l'application sont copiés à
  l'installation ; **chaque musique est copiée la première fois qu'elle est jouée** (environ 1 Mo). Une musique jamais jouée
  n'est pas disponible sans connexion.
- Pour que l'installation soit proposée, l'application doit être servie en **HTTPS** (ou depuis `localhost`, pour tester).
  Un double-clic sur `index.html` (`file://`) ne l'active pas.
- Installer : Chrome / Edge, icône « Installer » dans la barre d'adresse ; Android, menu ⋮ puis « Installer l'application » ;
  iPhone / iPad (Safari), bouton Partager puis « Sur l'écran d'accueil ».

## La musique

**Règle de composition : les temps forts sont le début de l'inspiration et le début de l'expiration.**
Un accord franc est frappé à chacun de ces deux instants (plus haut et plus clair pour inspirer, plus grave pour expirer),
il résonne pendant sa phase puis s'éteint juste avant le suivant. Tout le reste (arpèges, mélodie, sons tenus) est nettement plus doux.
`outils/verifier_temps_forts.py` mesure cela sur les fichiers produits (en simulant l'enchaînement fait par l'app).

| Nom | Instrument | Idée |
|---|---|---|
| Résonance | Cloches douces | Une note claire à chaque inspiration, une note plus grave à chaque expiration, qui s'éteignent lentement. |
| Voix | Voix | Une voix douce qui dit « Inspire » au début de chaque inspiration et « Expire » au début de chaque expiration. |
| Sentier | Piano | Des accords posés au début de chaque souffle et une mélodie lente, pas à pas. |
| Éclosion | Sons tenus | Les notes d'un accord s'ajoutent une à une à l'inspiration, puis se retirent à l'expiration. |

L'ordre des musiques et celui des rythmes (« Soupir cyclique », 5-5, 6-6, 4-6) sont ceux de l'accueil : ils viennent des
listes `STYLES` et `RYTHMES`/`SOUPIR` du générateur, qui écrit `catalogue.js`. Au premier démarrage, le premier choix de
chaque liste est présélectionné.

Chaque pièce existe pour les 3 rythmes et pour le soupir cyclique, uniquement en do majeur (do, sol, la mineur, fa),
soit 16 fichiers dans `musique/` (nommés `style_rythme_majeur.mp3`, par exemple `sentier_5-5_majeur.mp3`, et
`style_soupir_majeur.mp3` pour le soupir cyclique). Le dossier `midi/` contient une version MIDI de 5 minutes
de chaque pièce musicale, pour modifier le son dans un logiciel comme BandLab ou MuseScore
(pas pour Voix, qui n'est pas faite de notes).

La pièce **Voix** utilise des enregistrements, `sources_voix/inspire.mp3`, `sources_voix/expire.mp3` et, pour le soupir
cyclique, `sources_voix/encore.mp3` (sans réverbération). Le générateur les place de façon que le début du mot tombe pile sur le début de l'inspiration ou de l'expiration.

### Le soupir cyclique

Exercice distinct de la cohérence cardiaque, inspiré de Balban et al. (*Cell Reports Medicine*, 2023) : une inspiration
par le nez, une seconde petite inspiration (« encore »), puis une longue expiration, pendant 5 minutes.
**L'étude ne donne aucune durée en secondes** : celles de Respire sont une adaptation, définies dans `SOUPIR` du
générateur (`outils/generer_musique.py`) : inspire 3 s, encore 1 s, expire 8 s, soit un cycle de 12 s.

- **App** : un cycle à trois phases (« Inspire », « Encore », « Expire »). La courbe monte en deux temps (82 % puis 100 %),
  et les trois images la suivent sans changement. Choisir « Soupir » règle la durée sur 5 minutes (celle de l'étude).
- **Musique** : chaque style a trois repères par cycle (le troisième marque « encore ») ; `outils/verifier_temps_forts.py`
  les mesure aussi. Pour changer les durées, modifier `SOUPIR` puis régénérer.

### Comment les durées au choix fonctionnent

Chaque fichier MP3 est une « planche » de 5 petits morceaux d'un cycle : les 4 accords de la
progression et la fin (retour à la tonique). L'app les enchaîne avec Web Audio, chacun démarrant
exactement un cycle après le précédent, et ajoute un fondu d'entrée (1,5 s) et un fondu de fermeture de 16 s, sauf pour la pièce Voix
(`fondu=False` dans le générateur) : chaque mot doit s'entendre pleinement, jusqu'au dernier.
Une préparation de 3 secondes (compte à rebours « Prépare-toi ») précède la première inspiration.
Chaque morceau contient sa résonance : en les superposant, on obtient le même son que si toute
la pièce avait été rendue d'un seul bloc. On peut donc durer 3, 5, 10 minutes (ou plus) sans fichiers plus lourds.

### Synchronisation musique et image

L'image n'a pas sa propre horloge : elle lit l'horloge audio (`AudioContext.currentTime`, moins la
latence de sortie quand le navigateur la connaît) environ 60 fois par seconde, et en déduit la phase
(`temps modulo durée du cycle`, inspiration si le reste est inférieur à la durée d'inspiration).
Elle ne peut donc pas dériver par rapport à la musique. L'accord ou la note qui marque le début de
chaque inspiration et de chaque expiration tombe exactement sur ces instants.

## Régénérer la musique

```bash
pip install numpy scipy midiutil
# ffmpeg doit être installé (pour la conversion en MP3)
python outils/generer_musique.py .       # écrit musique/, midi/ et catalogue.js (environ 2 minutes)
python outils/generer_musique.py . --styles resonance   # ne régénère que certains styles
```

Les sons sont synthétisés par code, donc doux et réguliers, mais moins « vrais » qu'un
enregistrement. Les fichiers MIDI permettent de les refaire avec de meilleurs instruments.
