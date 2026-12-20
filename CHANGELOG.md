# Carroz — LiDAR natif et export expérimental KN5

## 20 décembre — captures Practice et acquisitions mobiles

Mesure locale du chargement, de la mémoire, des mises à jour AC et du parcours. Correction des passages XYZS par tuiles recouvrantes avec contrôles indépendants. LOD des marquages et textures procédurales de chaussée et de falaise.

## Intégration Carroz du 19 décembre 2026

Glissières XYZ avec poteaux et collisions, recalage ICP local contrôlé, LOD de végétation et compression DDS optionnelle. Corrections des surfaces et du contrôle du nom de circuit après un lancement réel en Practice.

PR #10 intégrée, extraction COPC et CRAIG, facettes visuelles sur points sol, correction de raccords, marquages estimés. FBX et KN5 relus sur la variante avec décor. Voir PROJECT_STATE.md.

# Intégration du 19 décembre 2026

Fusion de la consolidation ChatGPT #1–#6 et conservation du décor BD TOPO local. Acquisition facultative du MNT LiDAR HD à 1 m. Comparaison reproductible du profil RGE ALTI à la D6 3D photogrammétrique. Variante distincte exportée en OBJ, BLEND et FBX. Audit XY strict et réimportation FBX vérifiés sur le cas réel.

# 0.5 — Terrain triangulé et orthophoto

Découpage des cellules autour des accotements, triangulation contrainte, UV géoréférencés et BD ORTHO dans les exports. Conservation des projets 0.3.

# 0.4 — Terrain IGN

Acquisition RGE ALTI depuis l’interface et la CLI, cache GeoTIFF et provenance embarquée. Tronçon réel reproductible près de Balme. Test Edge WebGL2 et repli Canvas exécutés sous Windows.

# RouteForge — journal de développement

## 0.3 — 19 décembre 2026

Reprise effective de l'archive RouteForge_v02.zip, et non réécriture indépendante.

### Ajouts
- `viewer.js` : WebGL2 natif, buffers d'indices 32 bits, éclairage, depth test ; repli Canvas.
- Démo `examples/demo_terrain.json` + `rasters/demo_terrain.tif` : données totalement synthétiques, reproductibles via `examples/make_demo_terrain.py`.
- `test_v03.py` : 10 nouveaux tests ; `dev/browser_smoke.py` : scénario navigateur facultatif.

### Corrections
- Sous-division du tracé en conservant ses sommets et altitudes d'origine, hors points quasi identiques (< 5 cm).
- Aperçu, contrôle qualité et ZIP utilisent le même terrain local. Le raster n'est plus ignoré dans l'aperçu.
- Sauvegarde du nom du GeoTIFF, projection conservée à l'inversion, correction de la division par zéro des marqueurs dans un demi-tour exact, rapport périmètre terrain insuffisant.
- Écriture atomique du cache, limites de points, protection des chemins locaux, invalidation de l'aperçu après changement des réglages.

### Recette
- 18 tests historiques réussis avant changement ; 28 tests réussis après changement, avec les dépendances raster.
- Contrôle syntaxique JS (Node) et égalité exacte scène JSON / export ZIP avec terrain.
- Chromium : tentative interrompue avant chargement par `ERR_BLOCKED_BY_ADMINISTRATOR`. Pas de validation visuelle WebGL2 ni de mesure FPS. Exécuter `dev/browser_smoke.py` sur le PC.
- Pas de vrai trajet OSRM/IGN testé sur le réseau, pas de LiDAR réel, pas de Blender/ksEditor/Assetto Corsa disponible ici.

### Prochaines étapes
1. Validation visuelle WebGL2 et export Blender/ksEditor sur Windows, puis première piste Practice.
2. Terrain IGN réel : automatisation des sources/tuiles, MNT/LiDAR HD, vérification licences, projection et altitudes.
3. Remplacer les corridors qui se chevauchent dans les épingles par un terrain maillé global/chunks avec raccords de chaussée robustes.
4. Orthophotos, bâtiments, végétation, marquages et glissières ; profil de chaussée et dévers mesurés.
5. Import LiDAR mobile (LAS/LAZ, trajectoires GNSS/IMU, fusion des passages) et automatisation KN5 uniquement après validation manuelle.

Contrôle de l’appui en Practice aux trois stations du surplomb, revue des retours LiDAR latéraux, assemblage des passages avec provenance, détection des portes et vérification des lignes de roues dans le KN5.
