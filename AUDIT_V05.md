# Audit technique RouteForge V0.5 — 19 décembre 2026

Périmètre : lecture du commit f0e011ad (moteur, acquisition, import, interface, CLI, export Blender, tests et projet Balme). Les changements de cette branche sont indépendants de la PR #1 (audit longitudinal). Ne pas fusionner sans exécuter la suite complète sur le dernier master.

## P0 — Bloqueurs de qualité / fiabilité

- **Profil Balme, confirmé sur le JSON** : 146,94 % au pire segment, 101,52 % sur fenêtres de 30 m, 817,32 m au-dessus de 20 %. Dénivelé cumulé +341,94 / -146,56 m pour un gain net de 195,38 m. Coordonnées locales cohérentes avec la projection déclarée à moins de 0,7 mm (recalcul numérique), altitudes absolues/relatives cohérentes à l'arrondi près. Ces anomalies sont déjà dans le profil fourni ; elles ne sont pas introduites par la triangulation. La cause exacte (source MNT, tracé, ordre des réponses, ouvrages, autres) reste à établir par comparaison des mêmes points avec une source indépendante. Aucun relevé routier de référence disponible.
- **Réponse IGN non vérifiée (corrigé sur cette branche)** : app.elevations utilisait uniquement la liste z et sa longueur. Désormais contrôle lon/lat/z et ordre de chaque réponse étendue, y compris au-delà du premier lot de 100. Tolérance 1e-6 degré ; altitudes finies entre -500 et 10000 m. Contrat : https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/ . L'API réelle n'a pas pu être réinterrogée ici. Une réponse invalide en cache peut nécessiter un nettoyage du cache.
- **Divergence entre altitude affichée et XYZ exporté (corrigé)** : engine.validate rejette une incohérence relative supérieure à 2 cm. Tolérance pour les arrondis, aucune correction silencieuse.
- **Perte de données CLI (corrigé)** : cli.main écrivait directement le ZIP au chemin demandé, même celui du JSON d'entrée ou du raster utilisé. Protection de ces deux fichiers et remplacement atomique de l'export.
- **Assetto Corsa (non validé)** : FBX généré selon PROJECT_STATE.md ; aucun test ksEditor/KN5/Practice. Vérifier axes, échelle, collisions, shaders et marqueurs avant de considérer le circuit jouable.

## P1 — Défauts ou lacunes à traiter ensuite

| Composant | Constat statique | Vérification/correction recommandée |
| --- | --- | --- |
| engine.geometry | Les triangles retournés déclenchent un avertissement mais n'empêchent pas l'export. Le signe XY ne détecte pas les superpositions globales. | Ajouter test d'intersections des bandes non adjacentes, mode strict et rapport localisé ; conserver mode prototype explicite. |
| terrain_grid.mesh | Les nœuds de raccord découpés à l'intérieur d'arêtes routières créent potentiellement des T-junctions ; hauteur interpolée mais maillage non soudé. | Vérifier incidence des arêtes et fissures après export ; subdiviser les deux côtés avec les mêmes sommets. |
| inputs.RasterSampler | Echantillonnage au pixel le plus proche ; terrain de 5 m et relief raide peuvent créer des marches. GeoTIFF tourné/non nord-haut incompatible avec les UV par simple bbox. | Tester interpolation bilinéaire avec nodata strict, CRS, transformation affine ; conserver le MNT original et ses limites. |
| engine.geometry | terrain_grid=true sans sampler et sans ortho retombe sur une chaussée sans terrain ; l'UI coche cette option par défaut. | Clarifier sélection du mode, message explicite et réinitialisation des options au changement de projet. |
| ign.acquire / acquire_ortho | Le cache GeoTIFF vérifie un tag mais pas toutes les dimensions/CRS/transform ; un raster corrompu peut bloquer la reprise. Le cache ortho vérifie taille et couche, pas l'emprise. | Vérifier intégrité, emprise et provenance, reconstruire uniquement les fichiers invalides, tests de reprise. |
| app.fetch / elevations | Cache JSON générique et appels par lots sans limite de cadence partagée. | Limiter le débit à 5 requêtes/s selon IGN, gérer 429/Retry-After, invalider proprement les réponses incohérentes, limiter taille et concurrence. |
| index.html: profile | Axe x basé sur l'indice des points, pas la distance réelle alors que la subdivision conserve les sommets irréguliers. | Tracer à partir des distances cumulées ; indiquer brut / lissé et afficher anomalies. |
| index.html: generate/import | La génération asynchrone peut remplacer une route modifiée pendant la requête ; les réglages raster/ortho peuvent rester d'un ancien projet. | Capturer le projet et sa révision, annuler/ignorer les réponses obsolètes, tests navigateur. |
| viewer.js | WebGL ne charge ni UV ni orthophoto ; aperçu exact géométriquement mais pas photoréaliste. | Ajouter échantillonnage de texture, test de parité avec export et gestion des limites GPU. |
| build_blender.py | read_factory_settings réinitialise la session Blender ; avertissement README, mais risque de perdre un travail ouvert. | Exiger session dédiée en CLI ou confirmation explicite ; tester export en mode batch. |
| build_blender.py / AC | FBX et textures ne suffisent pas à prouver compatibilité ksEditor, orientations, marqueurs, timing et collisions. | Recette bout-en-bout réelle sur piste de test, installation non destructive. |
| Performance | Terrain quadrillé sur bbox entière, limite 120 000 cellules mais pas de budget final global triangles/VRAM ; nombreuses requêtes raster ponctuelles. | Mesurer ressources sur cas long, sampler par blocs, découpage en tuiles, annulation et cache. |
| Documentation | README / TESTS.txt contiennent des états historiques V0.3 encore présents après V0.5. | Distinguer résultats datés et état actuel, actualiser la sortie de tests. |

P2 : LiDAR LAS/LAZ, fusion multi-passages, bâtiments, végétation, marquages et dévers mesurés sont des fonctions manquantes, pas des régressions confirmées. Ne pas les prioriser avant la validation géométrique et un premier essai jouable.

## Tests exécutés

Sur une copie locale de la V0.3 disposant des dépendances raster, application des mêmes correctifs aux fonctions communes : **38 tests réussis**, dont 10 nouveaux tests (6 intégrité et 4 sécurité CLI). La suite V0.5 du dépôt distant n'a pas été exécutée dans son intégralité ici ; vérifier les 35 tests historiques V0.5 + 10 nouveaux, puis la PR #1 séparément. Pas de test réseau IGN réel réussi ni de validation Windows/Blender/Assetto Corsa dans cette session.
