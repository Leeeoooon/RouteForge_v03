# Reprise Codex — RouteForge / Carroz

## Intégration
Base : codex/carroz-integration (2f3de76be953e3be654ca73c98d8c1cdb17cde03). Cette branche chatgpt/carroz-next consolide les PR 8 et 9 et les nouveaux modules. Ne pas réintégrer 8/9 séparément. Préserver les modifications locales et master ; git fetch, inspecter le diff, intégrer une fois sur la branche de travail. Lire PROJECT_STATE.md, puis ce fichier ; consulter les handoffs spécialisés et SOURCES_TECHNIQUES.md uniquement au besoin.

## État et cible
- Base Codex déclarée : 78 tests Python, 7 JS, Edge WebGL, réimport FBX validés. KN5/Practice non validés, ksEditor non trouvé.
- D6 : axe BD TOPO + terrain LiDAR 1 m, 2520,78 m, pente maximale 21,03 %, 6/342 segments >20 %, 13456 triangles, zéro recouvrement XY. Ancien RGE ALTI : pente aberrante 146,94 %.
- Anomalie historique : lon 6.6147265, lat 46.0440265 ; RGE API 746,98 m contre LiDAR 682,459 m et BD TOPO 682,099 m. Cet écart n'est pas la hauteur du surplomb. Cause précise non établie.
- Observation utilisateur : surplomb environ 10 m, montée régulière ; approximation acceptable si données insuffisantes. Ne pas présenter cette estimation comme une mesure.
- Variante carroz_d6_approx.json : interpolation locale 1168,034–1514,330 m, 668,8–697,1 m, +28,3 m, pente moyenne 8,172 %, transitions 30 m, 42 points intérieurs, pente locale max 20,262→12,319 %, écart max BD TOPO 3,64 m. Les limites exactes d'une perte LiDAR ne sont pas prouvées. Conserver la route originale.

## Modules et ordre d'exécution
1. Préparer les dépendances nécessaires (python -m pip install -r requirements-cliff.txt si manquantes). Lancer les tests ciblés puis suite complète, avec logs dans outputs ; node dev/test_ui_consistency.js ; python dev/browser_smoke.py sur la machine. Corriger avant intégration définitive.
2. Examiner outputs/carroz_comparaison.csv local si disponible : profile_bridge.py --comparison-csv, seuil 2 m et décalage max 3 m (voir --help). Comparer profils original/approx et resserrer les bornes seulement sur preuves.
3. Catalogues IGN : python cliff_probe.py --case examples/carroz_cliff_case.json --catalog lidar -o outputs/carroz_lidar_catalog.json. Dalle calculée 0979_6556 ; confirmer URL, version, date et CRS, ne pas inventer URL.
4. Si COPC et Range disponibles : python copc_roi.py --case examples/carroz_cliff_case.json --project examples/carroz_d6_3d.json --catalog-json outputs/carroz_lidar_catalog.json -o outputs/carroz_copc.json. Vérifier options avec --help. --assume-ign69 uniquement après preuve de métadonnée. Alternative LAZ locale : cliff_probe.py. Examiner retours verticaux ; absence de points sous roche ≠ absence de roche ; MNT 2,5D incapable de représenter les deux surfaces.
5. Pour le MNT 50 cm, confirmer ressource IGN/CRAIG D74 dans SOURCES_TECHNIQUES.md ; télécharger seulement ROI/dalles requises ; mnt50_crop.py produit GeoTIFF natif sans rééchantillonnage, vérifier --help. Préparer orthophoto via ign.acquire_ortho si besoin.
6. Construire référence puis variante, d'abord avec terrain LiDAR disponible, puis MNT50 :
   python cli.py examples/carroz_d6_approx.json --mnt-lidar --ortho --conform-seams -o outputs/carroz_approx.zip
   Pour raster natif explicite, utiliser --raster chemin.tif au lieu de --mnt-lidar ; vérifier que la texture correspond à l'emprise. Les réglages du JSON sont pris en compte.
   --conform-seams est optionnel, désactivé par défaut ; subdivise les arêtes compatibles sans modifier les plans. Si refus pour hauteurs divergentes, diagnostiquer ; ne pas forcer ni déplacer la route.
7. Vérifier les exports avec export_preflight.py, mesh_audit.py --ground-only --strict, seam_qa.py (voir --help), et clearance_qa.py outputs/carroz_approx.zip --obstacle NOM_REEL --step 1 --min-gap 3 --max-gap 30 --strict après création des obstacles. L'audit XY du sol exclut explicitement les autres meshes ; les vérifier séparément en 3D. Le contrôle de hauteur est échantillonné et ignore les faces verticales ; utiliser BVH/collision physique ensuite.
8. Blender : réimport FBX, contrôler UV/textures/échelle/axes, surfaces, marqueurs. Chercher Assetto Corsa SDK via Steam Bibliothèque > Outils et installation du jeu ; sources SDK/AC Tools/Map2Lap dans SOURCES_TECHNIQUES.md. Construire KN5 et valider en Practice ; aucun résultat inventé.
9. Puis améliorer raccords, falaises, tunnels/ponts, marquages/glissières, bâtiments, végétation, LOD, performances et import LiDAR mobile. Utiliser Map2Lap comme référence ciblée, vérifier licences, éviter réécriture du moteur.

## Validation ChatGPT
29 tests Python ciblés nouveaux réussis : 8 seam, 4 COPC (backend simulé), 2 intégration seam sur copie ancienne adaptée au terrain triangulé, 7 clearance synthétiques, 6 preflight, 2 ground. 4 vérifications JS DOM simulé. Les 23 tests ciblés des contributions précédentes avaient réussi ; 3 tests orthophoto attendent l'intégration. Le ZIP de démonstration V0.3 a passé preflight. Ce n'est pas une validation complète de la branche actuelle. Aucun téléchargement réel LAZ ni build D6 réel ni KN5 réalisé dans l'environnement ChatGPT (DNS/réseau et outils manquants).

## Économie de tokens / autonomie
Ne pas relire le dépôt complet, utiliser rg, git diff et plages de lignes ; ne jamais afficher gros JSON/LAZ/GeoTIFF/maillages. Exécuter scripts et extraire stats/erreurs courtes, rediriger logs détaillés. Lire les docs au besoin, pas toutes les sources. Tests ciblés par changement, suite complète aux étapes stables. Commits fréquents, PROJECT_STATE.md compact (état, résultats, blocages, prochain geste, commits). Préserver originaux, provenance, licences. Décisions réversibles autonomes, pas de confirmations redondantes. Comptes rendus <=150 mots sauf justification technique indispensable.
