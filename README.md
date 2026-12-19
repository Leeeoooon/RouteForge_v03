# RouteForge — Windows

## Circuit des Carroz prêt pour Blender et ksEditor

Importer `examples/carroz_d6_3d.json`, acquérir le terrain du tracé, puis lancer le contrôle ou exporter le ZIP. Cette variante utilise l’axe 3D de la D6 et le MNT LiDAR HD à 1 m. La CLI accepte `--mnt-lidar` et `--ortho`. Le projet historique reste disponible pour la comparaison. Les diagnostics et la procédure de reproduction figurent dans [PROJECT_STATE.md](PROJECT_STATE.md).

## Version 0.5
Le terrain triangulé découpe le relief autour des accotements. L’option **Texture aérienne IGN pour l’export** enregistre une image géoréférencée par ses UV en Lambert-93. Après avoir coché l’option, acquérir le terrain puis exporter. L’aperçu WebGL affiche la géométrie en couleurs indicatives. Les projets 0.3 conservent leurs bandes latérales. La CLI accepte `--ortho` pour acquérir le terrain et l’image ensemble. L’orthophoto couvre l’emprise du MNT, avec une dimension maximale de 2 048 pixels. Le relief et l’image peuvent provenir de campagnes différentes.

## Acquisition du terrain (0.4)
Lancer `Lancer_RouteForge.bat`. Choisir le tronçon des Carroz, ajuster les coordonnées, générer la route, puis cliquer sur **Acquérir le terrain IGN du tracé** et contrôler le maillage. Le projet `examples/carroz_balme.json` permet de reprendre le tracé hors ligne. Pour recréer le raster et exporter, utiliser la commande suivante.

```powershell
.\.venv\Scripts\python cli.py examples/carroz_balme.json --terrain-ign -o carroz.zip
```

Le WMS Géoplateforme fournit des valeurs numériques du RGE ALTI en Lambert-93. RouteForge enregistre un GeoTIFF à 5 m par pixel, par fenêtres de 512 pixels au maximum. Le cache réutilise les emprises identiques dans `rasters/ign_*.tif`. La date de récupération, le service, la couche et la licence figurent dans les métadonnées et le ZIP. Les altitudes décrivent le terrain nu. Largeur, dévers, bombement et raccords de chaussée restent estimés. Voir PROJECT_STATE.md pour le bilan du cas réel.

[Capacités du service IGN](https://data.geopf.fr/wms-r/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities) · [Données ouvertes IGN](https://www.ign.fr/institut/des-donnees-et-logiciels-ouverts-au-service-de-la-nation) · [Fenêtres Rasterio](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)

## Manuel historique V0.3
# RouteForge 0.3 — développement local Windows

Générateur indépendant de routes 3D inspiré du principe Road2Sim. Il ne contient pas de code Road2Sim, Map2Lap ou d'Assetto Corsa. Aucun abonnement ni clé API obligatoire pour le prototype.

## Nouveautés 0.3 (19 décembre 2026)
- Prévisualisation WebGL2 native (triangles indexés, tampon de profondeur, éclairage, rotation/zoom/recentrage). Pas de dépendance Three.js ou CDN pour le moteur 3D. L'aperçu simplifié Canvas reste disponible sans serveur ; repli Canvas si WebGL2 est indisponible. Le test visuel Chromium n'a pas pu démarrer dans l'environnement de développement (`ERR_BLOCKED_BY_ADMINISTRATOR`), à exécuter sur Windows.
- `/api/preview`, `/api/quality` et `/api/export` utilisent désormais exactement le même moteur et le même raster local. Un GeoTIFF absent ou invalide bloque les trois actions. Tests d'identité du JSON de scène réussis.
- Rééchantillonnage segment par segment : les sommets de virage et altitudes GPX sont conservés, sauf doublons horizontaux à moins de 5 cm ; le pas choisi est un maximum. Les anciennes sauvegardes restent importables, sans recalcul automatique de leurs anciens tracés.
- Référence de projection conservée lors de l'inversion du sens, sauvegarde du nom du raster dans le JSON, cache réseau écrit atomiquement, garde-fou de 5 000 points par opération IGN, rejet explicite de l'antiméridien et des traces trop denses.
- Démo GeoTIFF **entièrement synthétique** fournie (aucun vrai scan ou données IGN). Voir `CHANGELOG.md`, `TESTS.txt` et `AGENTS.md`.

## Démarrage
1. Décompresser l'archive. Installer Python 3.11+ depuis https://www.python.org/downloads/windows/ (cocher Add Python to PATH).
2. Double-cliquer sur `Lancer_RouteForge.bat`. Navigateur : http://127.0.0.1:8765/ . Ctrl+C arrête le serveur. Le serveur écoute uniquement en local.
3. Démo synthétique chargée par défaut. Cliquer sur « Contrôler et afficher le maillage exact », puis « Exporter projet Blender / AC (ZIP) ».
4. Pour une route réelle, choisir 2–8 points sur la carte, puis générer. OSRM peut emprunter un itinéraire différent du souhait : ajouter des points intermédiaires et contrôler visuellement. Importer GPX/GeoJSON pour un tracé imposé. Si le GPX contient toutes les altitudes, aucune requête IGN n'est nécessaire.
5. Enregistrer et réimporter le projet JSON pour conserver le tracé et les réglages. Les données cartographiques et le serveur ne sont pas requis pour ouvrir le mode démo de index.html, mais les fonctions avancées d'export nécessitent le serveur.

## Terrain réel (optionnel)
- Exécuter `Installer_Terrain.bat` pour installer rasterio et pyproj dans le Python local (ou dans un environnement virtuel de votre choix).
- Télécharger un MNT GeoTIFF géoréférencé, p. ex. IGN RGE ALTI ou MNT LiDAR HD depuis https://geoservices.ign.fr/lidarhd et https://geoservices.ign.fr/rgealti . Utiliser un raster d'altitudes en mètres, et non une image aérienne, couvrant toute la route et les abords. Si plusieurs tuiles, les assembler au préalable (QGIS/GDAL). Vérifier CRS et référentiel vertical compatible avec les altitudes du tracé.
- Placer le fichier dans `rasters/`, saisir son nom dans l'interface et régler la largeur / le pas. Le ZIP contient le corridor latéral échantillonné dans le raster. La chaussée reste construite à partir du profil central et de paramètres ; raccord aux accotements synthétique. Le terrain apparaît dans le maillage de contrôle WebGL2, comme dans le ZIP. Les couleurs de prévisualisation sont indicatives (pas les textures finales).
- En cas de manque de données, l'export échoue explicitement, plutôt que d'inventer une altitude. Pour un premier essai, route de 1–3 km, demi-largeur 50 m et pas 10 m. Un raster local n'est jamais téléversé à un service externe par RouteForge. Le logiciel n'inclut ni téléchargement automatisé des tuiles, ni traitement du nuage LAZ, ni photogrammétrie.

### Démo terrain sans Internet
1. Installer les dépendances facultatives via `Installer_Terrain.bat`.
2. Démarrer `Lancer_RouteForge.bat`, importer `examples/demo_terrain.json` dans l'interface (le nom du raster se remplit automatiquement).
3. Cliquer sur « Contrôler et afficher le maillage exact ». La démo utilise un GeoTIFF fictif de 2 m par pixel environ, sur un repère géographique arbitraire. Ne pas interpréter la carte ou les altitudes comme des données réelles.
4. Exporter le ZIP. En CLI, `python cli.py examples/demo_terrain.json -o demo_terrain.zip` produit le même type de modèle. Résultat vérifié : 776,19 m, 3 077 sommets, 4 320 triangles ; pente supérieure à 20 % signalée.
5. Le nom du raster est mémorisé mais le GeoTIFF source n'est pas inclus dans le ZIP de circuit. Pour réexporter depuis le projet JSON, fournir le même raster dans `rasters/` ou utiliser `--raster` en CLI.

## Blender puis Assetto Corsa
1. Installer Blender 4.x : https://www.blender.org/download/ et disposer du SDK/ksEditor Assetto Corsa officiel.
2. Décompresser le ZIP de circuit exporté dans un dossier distinct. Le script `build_blender.py` recrée la scène depuis `scene.json`, avec matériaux, UV et marqueurs. **Utiliser une nouvelle session Blender**, le script réinitialise la scène actuelle sans sauvegarde. Ligne de commande : `"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" -b --python "C:\chemin\demo_alpine\build_blender.py"` (adapter le chemin). Ou ouvrir le fichier script dans Scripting et Run Script. Le script crée `track.blend` et `track.fbx` à côté de lui.
3. Vérifier visuellement les faces, matériaux, raccords et orientations des marqueurs. Ouvrir le FBX dans ksEditor, assigner shaders/textures et vérifier les propriétés physiques. Exporter le KN5 sous le nom indiqué dans `ac_template/models.ini`.
4. Copier **après validation seulement** `ac_template` avec le KN5 dans un nouveau dossier `assettocorsa/content/tracks/<identifiant>`. Ne pas écraser un circuit existant. Vérifier le mode Practice. Le départ/stand/timing point-à-point, les conventions d'axe et l'export des empties vers ksEditor demandent encore validation réelle.
5. Si le jeu ne charge pas, consulter `Documents/Assetto Corsa/logs`. Pas de KN5 inclus, pas d'AI spline, ni grille multijoueur, ni garantie de circuit jouable en l'état. Le script Blender n'a pas été exécuté ici.

## CLI (sans navigateur)
`python cli.py examples/demo.json -o demo.zip`
`python cli.py ma_route.gpx -o route.zip --step 10 --width 6`
`python cli.py projet.json -o route.zip --raster rasters/mnt.tif`

## Architecture
- `app.py` : serveur local, routage OSRM, IGN, cache 7 jours, API JSON.
- `inputs.py` : GPX/GeoJSON, projection locale, raster GeoTIFF facultatif.
- `engine.py` : validation, chaînage, lissage vertical, sections, dévers heuristique, maillage triangulé, UV, matériaux, textures, marqueurs, diagnostics, exports.
- `index.html` : interface Leaflet, aperçu Canvas, pilotage de WebGL2 et profil source. Aucun CDN requis pour la démo ; Leaflet et tuiles OSM requièrent Internet.
- `viewer.js` : moteur 3D WebGL2 local, maillage exact, repli Canvas dans `index.html`.
- `test_v03.py` : tests de non-régression, parité API/ZIP et terrain.
- `dev/browser_smoke.py` : test navigateur facultatif (Playwright), à exécuter sur Windows.
- `build_blender.py` : script Blender → BLEND/FBX, à valider.
- `cli.py` : pipeline reproductible.
- `test_app.py`, `test_engine.py` : tests reproductibles `python -m unittest -v`.

## Limites importantes
- 20 km par route importée/générée, 20 000 points au maximum après subdivision et 5 000 points au maximum par opération IGN (garde-fou API publique), 100 km max pour un projet XYZ importé avec jusqu'à 20 000 points. Préférer des tronçons courts.
- Les nouveaux tracés conservent les sommets de la source, mais pas de reconstruction de courbe ni de correction des imprécisions GPS ; intersections, ponts, tunnels, hauteur de chaussée, dévers réel, largeur variable, auto-intersections globales, bâtiments, végétation, marquages et ortho non résolus. Dévers calculé approximativement, non mesuré. Les diagnostics ne constituent pas une preuve d'absence de défauts.
- Le GeoTIFF est échantillonné au pixel le plus proche, en corridor, pas un vrai terrain global triangulé. Des triangles peuvent se recouvrir dans les virages serrés si le corridor est trop large ; réduire la demi-largeur et lire le rapport qualité. Le calcul signale les faces retournées mais ne répare pas les recouvrements. Les textures sont procédurales simples. La démo n'est pas une vraie route. Aucun scan réel des Carroz fourni.
- Le service OSRM public n'a pas de SLA ; utilisation interactive modérée. Les coordonnées de routes réelles sont envoyées à OSRM/IGN, la carte charge des tuiles publiques. Ne pas lancer de traitements massifs. Le cache local `cache/` peut être supprimé.

## Tests
`python -m unittest -v` : 28 tests réussis dans l'environnement Linux de développement, rasterio/pyproj installés. Sans ces dépendances, les tests raster sont ignorés. Le test navigateur facultatif exige `pip install playwright`, puis `playwright install chromium` et `python dev/browser_smoke.py` (port 8765 libre, serveur arrêté). Sur la machine de développement, Chromium a été bloqué par une politique locale avant le chargement de la page : WebGL2 non validé visuellement. Tests OSRM/IGN en réseau simulés ; aucun KN5 ni essai Assetto Corsa.

## Sources et licences à respecter
- OpenStreetMap : https://www.openstreetmap.org/copyright ; OSRM https://project-osrm.org/ ; tuiles https://operations.osmfoundation.org/policies/tiles/ .
- IGN API : https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/ . Conserver l'attribution et la licence de chaque MNT.
- Leaflet : https://leafletjs.com/ .
- AC Tools (référence, pas intégré) : https://extensions.blender.org/add-ons/ac-tools/ . Map2Lap (référence, pas intégré) : https://github.com/zabooz/map2lap . Vérifier licences par composant avant toute réutilisation.
