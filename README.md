# Respire

Application de **cohérence cardiaque** (respiration rythmée) accompagnée de musique.

## L'application

Une application web (HTML, CSS, JavaScript, sans dépendance) à la racine du dépôt :

- `index.html`, `style.css`, `app.js`, `catalogue.js` : l'accueil, la séance plein écran et l'écran de fin.
- **Rythme** : 6-6, 5-5 ou 4-6 (inspiration-expiration, en secondes).
- **Musique** : trois pièces au choix (voir plus bas).
- **Durée** : 3, 5 ou 10 minutes.
- **Image** : colline, lac ou soleil, selon l'humeur du jour.
- Pause, arrêt, temps restant. L'écran reste allumé pendant la séance quand le navigateur le permet.
- Les derniers choix de l'utilisateur sont mémorisés sur son appareil.

Pour l'essayer en local : `python3 -m http.server`, puis ouvrir `http://localhost:8000`.

## La musique

**Règle de composition : les temps forts sont le début de l'inspiration et le début de l'expiration.**
Un accord franc est frappé à chacun de ces deux instants (plus haut et plus clair pour inspirer, plus grave pour expirer),
il résonne pendant sa phase puis s'éteint juste avant le suivant. Tout le reste (arpèges, mélodie, sons tenus) est nettement plus doux.
`outils/verifier_temps_forts.py` mesure cela sur les fichiers produits (en simulant l'enchaînement fait par l'app).

| Nom | Instrument | Idée |
|---|---|---|
| Sentier | Piano | Des accords posés au début de chaque souffle et une mélodie lente, pas à pas. |
| Éclosion | Sons tenus | Les notes d'un accord s'ajoutent une à une à l'inspiration, puis se retirent à l'expiration. |
| Résonance | Cloches douces | Une note claire à chaque inspiration, une note plus grave à chaque expiration, qui s'éteignent lentement. |
| Voix | Voix | Une voix douce qui dit « Inspire » au début de chaque inspiration et « Expire » au début de chaque expiration. |

Chaque pièce existe pour les 3 rythmes, uniquement en do majeur (do, sol, la mineur, fa), soit 12 fichiers dans `musique/`
(nommés `style_rythme_majeur.mp3`). Le dossier `midi/` contient une version MIDI de 5 minutes
de chaque pièce musicale, pour modifier le son dans un logiciel comme BandLab ou MuseScore
(pas pour Voix, qui n'est pas faite de notes).

La pièce **Voix** utilise deux enregistrements, `sources_voix/inspire.mp3` et `sources_voix/expire.mp3` (sans réverbération).
Le générateur les place de façon que le début du mot tombe pile sur le début de l'inspiration ou de l'expiration.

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
