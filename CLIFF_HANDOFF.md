# Reprise Codex — falaise de Balme / D6 (19 décembre 2026)

Base de travail : codex/carroz-integration @ 2f3de76be953e3be654ca73c98d8c1cdb17cde03. Ne pas modifier le profil routier validé à partir de la BD TOPO. Ne pas fusionner cette branche directement dans master ; intégrer dans la branche de travail après tests.

## Faits et hypothèses

- Le RGE ALTI donne 746,98 m au point [6.6147265, 46.0440265] (lon, lat), alors que le MNT LiDAR HD à 1 m donne 682,459 m et l'axe BD TOPO interpolé donne 682,099 m à 1,61 m en plan. Source : PROJECT_STATE.md. L'écart de 64,88 m entre API et axe n'est pas une hauteur de surplomb. Au droit de l'axe, la réinterrogation RGE reste anormale (738,84 m).
- L'utilisateur connaît la route et estime le surplomb à environ 10 m. Dimension précise et emplacement non mesurés. Conserver cette information comme hypothèse locale ; ne jamais écrêter le nuage à 10 m.
- Le descriptif IGN RGE ALTI V2 (septembre 2018), p. 7 et 11, signale explicitement les difficultés de représentation en surplomb et l'exactitude dégradée du radar dans les fortes pentes. Cela n'établit pas que le pixel de Balme provient du radar. Déterminer la source et la distance au point de mesure.
- Un MNT est une surface 2,5D, même avec une maille de 50 cm. Le nuage aérien peut manquer complètement le dessous de la roche et la chaussée masquée. Une altitude haute observée ne mesure pas la sous-face ; si non observée, classer clearance=unknown. Un relevé terrestre ou une photogrammétrie latérale avec échelle et contrôle indépendant peut être nécessaire. Ne pas faire d'essai de mesure dangereux depuis la chaussée.
- La ROI de 200 × 200 m autour du point aberrant correspond au carreau NW 0979_6556 (Lambert-93). La présence exacte du surplomb dans ce carré, l'identifiant de livraison et l'URL LAZ ne sont pas vérifiés. Rechercher aussi sur le reste de la D6 si nécessaire.

## Sources

- Descriptif RGE ALTI : https://data.geopf.fr/annexes/ressources/documentation/DC_RGEALTI_2-0.pdf ; p. 18–19 et annexe B pour SOURCE/DISTANCE et les codes.
- Catalogue RGE : https://www.data.gouv.fr/datasets/rge-alti-r
- IGN LiDAR HD : https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd
- Catalogue WFS, champs url_npl, url_mnt, date_debut_acquisition, capteur, procede_classement : https://lidar.pages-forge.inrae.fr/lidarHD/articles/lidarHD.html
- Alternative STAC : https://api.stac.teledetection.fr/collections/lidarhd/items?bbox=6.6134,46.0431,6.6161,46.0450&limit=10 (requête construite, non vérifiée en direct).
- MNT CRAIG / IGN Haute-Savoie 2025, 50 cm : https://www.data.gouv.fr/datasets/mnt-lidar-hd-grille-au-pas-de-50-cm-auvergne-rhone-alpes-2025-2027?resource_id=645eaaa1-5db5-4776-93f2-94cb8eeaf263 ; fichier LHD_D74_Haute-Savoie_2025_MNT_50cm_L93.cog.tif. Utiliser uniquement une URL de fichier confirmée par le catalogue, ou des dalles locales. Ne pas télécharger le département entier par défaut.
- Archive GEE RGE ALTI MNT/SRC/DST : https://developers.google.com/earth-engine/datasets/catalog/IGN_RGE_ALTI_1M_2_0 ; version historique 2009–2021, potentiellement différente du service interrogé par Codex.
- Licence Ouverte 2.0, créditer IGN/CRAIG et conserver dates de livraison, CRS, fichiers sources et empreintes SHA-256.

## Étape 1 — acquérir les preuves locales

Depuis la racine du dépôt sous Windows :

```powershell
.\.venv\Scripts\python -m pip install -r requirements-cliff.txt
.\.venv\Scripts\python -m unittest -v test_cliff_probe test_mnt50_crop test_ign_ortho_mnt50
.\.venv\Scripts\python cliff_probe.py --case examples/carroz_cliff_case.json --catalog lidar -o outputs/cliff_catalog.json
.\.venv\Scripts\python cliff_probe.py --case examples/carroz_cliff_case.json --catalog rge -o outputs/cliff_rge_source.json
```

Lire les propriétés des features, vérifier que les géométries couvrent la ROI, relever la source et la date du RGE, puis récupérer le LAZ officiel via url_npl ou STAC. Si le WFS ne fournit pas la couche, inspecter GetCapabilities/DescribeFeatureType. Ne pas fabriquer une URL de dalle. Conserver les catalogues complets, la version, les dates de vol et le nom du fichier. Pour limiter le transfert, utiliser une requête COPC spatiale avec laspy.CopcReader/PDAL si le serveur supporte les plages HTTP. Le script fourni analyse les LAS/LAZ locaux par blocs ; il ne télécharge pas le nuage complet.

Si la source RGE ne suffit pas, interroger SRC et DST dans l'archive Earth Engine (compte autorisé, pas de service payant ajouté) :

```javascript
var image = ee.Image('IGN/RGE_ALTI/1M/2_0/FXX').select(['MNT','SRC','DST']);
var p = ee.Geometry.Point([6.6147265,46.0440265]);
print(image.reduceRegion({reducer:ee.Reducer.first(), geometry:p, scale:1}));
Map.centerObject(p, 18);
Map.addLayer(image.select('SRC'), {}, 'Source historique');
```

Comparer l'altitude MNT archive à 746,98 m avant d'attribuer le code SRC à l'erreur actuelle. Échantillonner une coupe perpendiculaire à la route et lire la couche DISTANCE. Vérifier si l'erreur suit le versant, une rupture entre sources, un remplissage ou un décalage. Le masque seul n'établit pas la cause physique.

## Étape 2 — analyser le nuage 3D

```powershell
.\.venv\Scripts\python cliff_probe.py --case examples/carroz_cliff_case.json --project examples/carroz_d6_3d.json --cloud "CHEMIN_LAZ_VERIFIE" -o outputs/cliff_layers.json
```

Si le CRS vertical manque dans l'en-tête mais que le catalogue confirme NGF-IGN69, ajouter --assume-ign69 (le rapport journalise l'hypothèse). Ne pas confondre hauteur ellipsoïdale GNSS et altitude normale IGN69.

Le module compare les retours à l'axe BD TOPO : maille horizontale de 1 m, bande centrale ±2 m, support minimal de trois retours du sol/tablier proches de la route, groupes verticaux séparés. Il écarte végétation, artefacts et points virtuels, ainsi que retours synthetic/withheld lors de la lecture LAS. Les points non classés et sursol pérenne sont seulement des candidats ; pas une classification certaine de roche. Les écarts ne sont ni plafonnés à 10 m, ni interprétés comme gabarit. En cas de manque de support, rapport insufficient_evidence. Revoir visuellement les points, examiner les angles de scan, vérifier les superpositions de passages et les lacets voisins. Mesurer des coupes perpendiculaires et l'altitude de la sous-face seulement si observée. Le code détecte des couches de retours, pas la continuité d'un surplomb.

## Étape 3 — build terrain 50 cm

```powershell
.\.venv\Scripts\python mnt50_crop.py --project examples/carroz_d6_3d.json --source "CHEMIN_OU_URL_COG_CONFIRME" -o rasters/carroz_mnt50.tif
.\.venv\Scripts\python -c "import ign; ign.acquire_ortho('rasters/carroz_mnt50.tif')"
.\.venv\Scripts\python cli.py examples/carroz_d6_3d.json --raster rasters/carroz_mnt50.tif -o outputs/carroz_mnt50.zip
.\.venv\Scripts\python mesh_audit.py outputs/carroz_mnt50.zip --strict
```

Le crop lit la grille native sans rééchantillonnage, contrôle résolution/CRS/nodata/emprise, refuse les écrasements et le téléchargement distant sans réponse HTTP 206. Sur un système de fichiers sans support des liens physiques, utiliser un dossier NTFS local. Le patch ign.py autorise ce produit identifié pour les orthophotos. L'export CLI utilise le raster fourni ; ne pas passer --ortho ou --mnt-lidar en plus de --raster. Le projet BD TOPO contient déjà terrain_grid=true et ortho=true. Ne pas prétendre que le maillage est à 50 cm : terrain_step reste distinct de la résolution du raster. Conserver les sources ; produire une variante distincte. Ne pas réutiliser l'identifiant de piste d'une installation existante.

## Étape 4 — reconstruction et QA à implémenter après acquisition

1. Générer séparément chaussée, terrain 2,5D, rocher 3D (points réels) et collisions. Pour les falaises/ouvrages, conserver les couches verticales : aucune fusion par XY qui détruirait le dessous. Utiliser un repère local métrique avec conversion explicite du Lambert-93 vers le repère RouteForge. Conserver les points originaux et la provenance.
2. Segmenter la paroi et reconstruire uniquement les surfaces soutenues par les observations. Ne pas appliquer une reconstruction Poisson fermée globalement sans inspecter les trous : elle peut fermer artificiellement le passage. Si la sous-face n'est pas observable, garder la zone marquée inconnue et demander une mesure latérale ; une maquette visuelle estimée doit rester distincte et désactivée pour une validation de précision.
3. Vérifier les raccords chaussée-accotement-terrain par comparaison 3D des arêtes, tolérance documentée (par ex. 2 cm numérique, pas précision terrain), T-junctions et fissures. L'audit XY existant n'est pas adapté aux faces verticales et au recouvrement légitime d'un surplomb. Ne pas le désactiver globalement : appliquer au sol/route, ajouter un contrôle 3D séparé pour le rocher.
4. Sur une grille le long de la chaussée, mesurer la première intersection au-dessus de la surface et contrôler une enveloppe véhicule de simulation, avec tests sur un surplomb synthétique de 10 m et sur une paroi qui obstrue la chaussée. Rapporter la couverture et les zones inconnues ; aucun contrôle de sécurité routière réelle.
5. Exporter le rocher avec matériaux et collision séparés ; inspecter dans Blender puis ksEditor, vérifier échelle, axes, textures, points de départ et collisions. Valider KN5/Practice sous un identifiant unique. Ne pas annoncer une piste jouable avant le test en jeu.
6. Mesurer RAM/VRAM, temps et triangles. Raffinement ciblé près de la falaise et LOD du terrain distant ; éviter une grille de 50 cm sur toute la vallée. Mettre à jour PROJECT_STATE.md, CHANGELOG.md et les tests.

## Validation réelle de cette contribution

17 tests locaux réussis (12 cliff_probe, 5 mnt50_crop), sur points/raster synthétiques ; les 4 fichiers Python de ces tests ont été vérifiés identiques aux blobs GitHub. Trois nouveaux tests d'intégration orthophoto sont ajoutés pour Codex mais non exécutés ici. LAS/LAZ réel, accès distant COG, catalogues WFS et STAC, build réel et géométrie du surplomb restent non validés : le réseau/DNS de cet environnement ne donne pas accès aux données. Aucun nuage réel ou KN5 n'est joint. Ne pas présenter l'estimation de 10 m comme une hauteur mesurée.
