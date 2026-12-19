# Audit topologique XY

`python mesh_audit.py outputs/track.zip --strict > mesh_report.json`

Accepte le ZIP généré ou scene.json. Dépend de Shapely (déjà dans requirements-terrain.txt). Signale les indices invalides, faces dégénérées/retournées et intersections de surfaces triangulées d'aire > 1e-6 m², y compris entre deux maillages. Ne signale pas une arête commune seule.

Le calcul ne modifie aucun fichier source. Code de sortie 2 en mode strict avec anomalie, 3 si budget de paires épuisé. Le rapport indique explicitement complete=false dans ce dernier cas. Maximum 100 000 faces, 500 000 paires candidates et 100 Mo de JSON.

## Validation

7 tests locaux réussis avec Python 3.13 et Shapely 2.1.2. Démo terrain V0.3 exportée : 4 320 faces, 25 883 paires candidates examinées, aucun recouvrement XY, aucune face invalide/retournée/dégénérée, audit complet.

Les exports réels V0.5 ne sont pas disponibles ici : exécuter ce contrôle sur le ZIP Balme après génération locale. Le test ne valide ni les collisions 3D (un pont peut légitimement surplomber une autre route), ni les T-junctions/fissures, ni la précision altimétrique. Réservé aux maillages de surfaces routières et terrain, pas aux futures façades verticales.

Le module reste autonome pour ne pas modifier le moteur ou alourdir chaque aperçu. Suite complète V0.5 et fusion à vérifier avec Codex.
