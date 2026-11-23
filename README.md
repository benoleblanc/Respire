# Respire

Application de **cohérence cardiaque** (respiration rythmée) accompagnée de musique.

## L'application

Une application web (HTML, CSS, JavaScript, sans dépendance) à la racine du dépôt :

- `index.html`, `style.css`, `app.js`, `catalogue.js` : l'accueil, la séance plein écran et l'écran de fin.
- **Rythme** : 6-6, 5-5 ou 4-6 (inspiration-expiration, en secondes).
- **Ambiance** : majeur ou mineur.
- **Musique** : six pièces au choix (voir plus bas).
- **Durée** : 3, 5 ou 10 minutes.
- **Image** : colline, lac ou soleil, selon l'humeur du jour.
- Pause, arrêt, temps restant. L'écran reste allumé pendant la séance quand le navigateur le permet.
- Les derniers choix de l'utilisateur sont mémorisés sur son appareil.

Pour l'essayer en local : `python3 -m http.server`, puis ouvrir `http://localhost:8000`.

## La musique

**Règle de composition : les temps forts sont le début de l'inspiration et le début de l'expiration.**
Un accord franc est frappé à chacun de ces deux instants (plus haut et plus clair pour inspirer, plus grave pour expirer),
il résonne pendant sa phase puis s'éteint juste avant le suivant. Tout le reste (arpèges, mélodie, nappe) est nettement plus doux.
`outils/verifier_temps_forts.py` mesure cela sur les fichiers produits (en simulant l'enchaînement fait par l'app).

| Nom | Instrument | Idée |
|---|---|---|
| Ruisseau | Piano | Des arpèges qui montent puis redescendent, comme l'eau qui coule. |
| Veillée | Guitare | Des arpèges de guitare acoustique, chaleureux, comme près du feu. |
| Sentier | Piano | Des accords posés au début de chaque souffle et une mélodie lente, pas à pas. |
| Éclosion | Nappe douce | Les notes d'un accord s'ajoutent une à une à l'inspiration, puis se retirent à l'expiration. |
| Brume | Nappe douce | Une nappe qui glisse doucement vers le haut, puis vers le bas. |
| Souffle | Nappe et cloches | Presque rien : une nappe qui respire et quelques notes éparses. |

Chaque pièce existe pour les 3 rythmes et les 2 ambiances (do majeur : do, sol, la mineur, fa ;
do mineur : do mineur, la bémol, mi bémol, si bémol), soit 36 fichiers dans `musique/`
(nommés `style_rythme_ambiance.mp3`). Le dossier `midi/` contient une version MIDI de 5 minutes
de chaque pièce, pour modifier le son dans un logiciel comme BandLab ou MuseScore.

### Comment les durées au choix fonctionnent

Chaque fichier MP3 est une « planche » de 5 petits morceaux d'un cycle : les 4 accords de la
progression et la fin (retour à la tonique). L'app les enchaîne avec Web Audio, chacun démarrant
exactement un cycle après le précédent, et ajoute un fondu d'entrée et un fondu de fermeture de 16 s.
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
python3 outils/generer_musique.py .       # écrit musique/, midi/ et catalogue.js (environ 2 minutes)
```

Les sons sont synthétisés par code, donc doux et réguliers, mais moins « vrais » qu'un
enregistrement. Les fichiers MIDI permettent de les refaire avec de meilleurs instruments.
