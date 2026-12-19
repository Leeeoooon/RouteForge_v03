# Sources techniques RouteForge — 19 décembre 2026

Catalogue ciblé pour éviter à Codex des recherches répétitives. Les pages et documentations ci-dessous ont été identifiées lors de la recherche publique ; les URLs des fichiers LAZ/COG du secteur doivent être confirmées dans les catalogues en direct. Aucun téléchargement massif n'a été lancé. Les licences des données et des bibliothèques doivent être vérifiées à la version utilisée.

## P0 — données des Carroz

| Source | URL | Utilisation |
| --- | --- | --- |
| IGN LiDAR HD classé | https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd | Nuage de points 3D COPC/LAZ ; conserver classification, dates et attributs de retour. |
| Catalogue IGN métadonnées | https://lidar.pages-forge.inrae.fr/lidarHD/articles/lidarHD.html | WFS IGNF_LIDAR-HD_METADONNEE:metadata, champs url_npl, url_mnt, url_mns, url_mnh, capteur, date_debut_acquisition, systeme_altimetrique, procede_classement. |
| Visualisation et diffusion IGN | https://www.ign.fr/institut/programme-lidar-hd-vers-une-nouvelle-cartographie-3d-du-territoire | Consulter la couverture, les outils de visualisation des nuages. |
| MNT natif IGN | https://www.data.gouv.fr/datasets/mnt-lidar-hd | Dalles 1 km, pas 50 cm ; modèle 2,5D, pas une surface de surplomb. |
| MNT CRAIG 50 cm | https://www.data.gouv.fr/datasets/mnt-lidar-hd-grille-au-pas-de-50-cm-auvergne-rhone-alpes-2025-2027 | Haute-Savoie 2025, dalles kilométriques ou COG départemental. Lire par fenêtres. |
| Ressource CRAIG D74 | https://www.data.gouv.fr/datasets/mnt-lidar-hd-grille-au-pas-de-50-cm-auvergne-rhone-alpes-2025-2027?resource_id=645eaaa1-5db5-4776-93f2-94cb8eeaf263 | Confirmer le lien de téléchargement de LHD_D74_Haute-Savoie_2025_MNT_50cm_L93.cog.tif. |
| RGE ALTI | https://www.data.gouv.fr/datasets/rge-alti-r | Produit historique à diagnostiquer ; masque de source et distance. |
| RGE ALTI archive GEE | https://developers.google.com/earth-engine/datasets/catalog/IGN_RGE_ALTI_1M_2_0 | MNT/SRC/DST, période 2009–2021 ; vérifier que la valeur d'altitude correspond au produit actuel avant attribution d'une cause. |
| BD TOPO | https://www.data.gouv.fr/datasets/bd-topo-r | Axe routier Z, bâtiments, largeur/voies, position par rapport au sol, attributs de méthode et précision, lorsque renseignés. |
| BD ORTHO | https://www.data.gouv.fr/datasets/bd-ortho-r | Texture géoréférencée, dates et emprise. |
| MNS LiDAR HD | https://www.data.gouv.fr/datasets/mns-lidar-hd | Surface supérieure (végétation, bâtiments) ; pas une mesure de la sous-face de la falaise. |
| MNH LiDAR HD | https://www.data.gouv.fr/datasets/mnh-lidar-hd | Hauteur relative du sursol, utile pour le décor ; croiser avec classe végétation/bâtiment. |
| Description locale | https://www.lescarroz.com/equipement/montee-balme-les-carroz-les-carroz-daraches/ | Confirme la présence d'un surplomb ; pas de cote de hauteur vérifiée. |

Requête locale : examples/carroz_cliff_case.json. Dalle calculée 0979_6556 ; confirmer URL et version via WFS ou STAC. Ne pas inventer le lien du fichier. Le point [6.6147265,46.0440265] est l'anomalie RGE, pas nécessairement le surplomb lui-même. Écart RGE/BD TOPO 64,88 m, estimation locale du surplomb ~10 m non mesurée. Les données MNT peuvent interpoler les zones sans retours sol ; une maille 50 cm ne garantit pas une précision de 50 cm.

## P0 — acquisition et calcul

- laspy COPC : https://laspy.readthedocs.io/en/latest/api/laspy.copc.html ; https://laspy.readthedocs.io/en/latest/examples.html . Utiliser Bounds 2D et toutes les couches Z, lazrs + requests, deux threads HTTP. Nouveau copc_roi.py. Vérifier 206 HTTP Range, CRS et taille. Le plafond de retours est contrôlé après requête, donc limiter la ROI et utiliser un délai externe.
- PDAL COPC : https://pdal.org/en/stable/stages/readers.copc.html ; crop : https://pdal.org/en/latest/stages/filters.crop.html . Alternative si laspy échoue ; sélectionner la ROI, exporter LAS/LAZ avec classification, ne pas convertir en simple grille.
- Rasterio : https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html . Préférer les fenêtres du COG aux téléchargements départementaux.
- pyproj : https://pyproj4.github.io/pyproj/stable/api/transformer.html . always_xy=True, errcheck=True ; séparer EPSG:2154 horizontal, EPSG:5720 vertical (NGF-IGN69), hauteur ellipsoïdale GNSS. Conserver transformation vers repère local.
- Géoplateforme altitude : https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/ ; limites : https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/limites-d-usage/ . 5 req/s/IP pour altitude ; limite différente de l'API téléchargement (https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/telechargement/). Conserver le rate limiter et le cache.
- Shapely STRtree : https://shapely.readthedocs.io/en/stable/strtree.html . Index spatial, dwithin, éviter comparaison quadratique. seam_qa.py utilise les arêtes proches sans recoller les hauteurs incohérentes.
- Open3D : https://www.open3d.org/docs/release/tutorial/geometry/surface_reconstruction.html ; https://www.open3d.org/docs/latest/python_api/open3d.t.geometry.RaycastingScene.html . Ball pivoting/alpha shapes/Poisson : comparer support des points, limiter l'extrapolation, ne pas fermer artificiellement le surplomb. Raycasting pour collisions en 3D après le contrôle vertical.
- Blender BVH : https://docs.blender.org/api/current/mathutils.bvhtree.html . Alternative déjà disponible dans l'environnement Blender pour les intersections et rayons. Vérifier les obstacles verticaux et les volumes balayés que clearance_qa ne couvre pas.

## P1 — Assetto Corsa et références de projets

- Assetto Corsa SDK Steam Tool App 302530 : https://steamdb.info/app/302530/config/ (inventaire tiers, pas page officielle). Dans Steam Bibliothèque > Outils, chercher Assetto Corsa SDK ; vérifier aussi le dossier sdk de l'installation existante et le chemin ksEditor. Ne pas télécharger d'exécutable inconnu ni désactiver la sécurité Windows.
- Blender FBX : https://docs.blender.org/manual/en/latest/addons/import_export/scene_fbx.html . Axes -Z avant/Y haut à vérifier par réimportation FBX et dans ksEditor. Conserver export du projet indépendant de la session de travail.
- AC Tools : https://extensions.blender.org/add-ons/ac-tools/ . Vérification des objets AC, noms physiques, timings et export FBX ; add-on tiers, vérifier licence et version avant réutilisation.
- Map2Lap : https://github.com/zabooz/map2lap ; https://github.com/zabooz/map2lap/blob/main/docs/ac-reports.md . Référence particulièrement pertinente : routes réelles, ponts/tunnels, glissières, terrain, génération et debug in-game. README annonce MIT pour son code et pour BeamNG.Earth embarqué, mais d'autres composants/données ont leurs propres licences. Dépend de CSP pour ses pistes actuelles. Examiner uniquement les outils ciblés : tools/measure.py, tools/heights.py, tools/check_drive.py, tools/portal.py et code du pipeline routier. Ne pas cloner toutes les données, ne pas remplacer RouteForge ni reprendre des assets/code sans vérifier licence et attribution. Les fichiers docs/ac-reports.md ont été repérés par la recherche ; inspecter leur état actuel sur PC.
- OSM licence : https://www.openstreetmap.org/copyright/fr ; width : https://wiki.openstreetmap.org/wiki/Key:width . Ne pas confondre width (chaussée) et maxwidth (restriction). Attributs de largeur, voies, bridge/tunnel, surface et barrières seulement si disponibles ; estimer explicitement sinon. Éviter les requêtes massives aux instances publiques.
- ambientCG : https://ambientcg.com/view?id=Asphalt010 . Matériaux CC0, asphalt/rock/grass, vérifier les assets spécifiques. Ne pas télécharger toutes les variantes 8K ; commencer en 1–2K, UV métriques, mips et LOD. Orthophotos pour le sol hors route, textures PBR locales pour chaussée et falaise.
- MNH/MNS + BD TOPO pour arbre/hauteur de bâtiment ; ne pas assimiler chaque point de végétation à un arbre.

## P2 — LiDAR embarqué et optimisation

- Open3D multiway : https://www.open3d.org/docs/release/tutorial/pipelines/multiway_registration.html ; ICP multiscale : https://www.open3d.org/docs/release/tutorial/t_pipelines/t_icp_registration.html . Initialisation GNSS/IMU, recalage local point-to-plane, boucle et vérification sur points indépendants.
- CloudCompare ICP : https://www.cloudcompare.org/doc/wiki/index.php/ICP . Contrôle manuel indépendant des acquisitions, recouvrement, résidus et décalage global.
- Blender décimation : https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/decimate.html . LOD de décor loin de route, préserver UV/raccords/collision ; mesurer erreur géométrique. Ne jamais décimer la chaussée de collision sans validation.
- Windows cible : Ryzen 7 5800X3D, 32 Go RAM, RTX 2080 Super 8 Go d'après configuration antérieure ; vérifier le GPU actuel. Garder pipeline CPU, tuiles, caches et mesures de RAM/VRAM/temps.

## Stratégie d'efficacité
Lire les documentations uniquement au moment d'utiliser une API. Conserver versions, URL, date d'acquisition, licence, SHA-256 et résultats dans un manifeste local. Exporter résumés JSON/CSV et logs, ne pas afficher les nuages ou maillages entiers au modèle. Aucune source ci-dessus n'a servi à mesurer la sous-face réelle dans cette session.
