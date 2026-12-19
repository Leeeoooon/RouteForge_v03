# D6 Balme — profil interpolé expérimental

Base : codex/carroz-integration @ 2f3de76be953e3be654ca73c98d8c1cdb17cde03. Indépendant de la PR #8 (nuage de points et MNT 50 cm).

L'utilisateur connaît la route : elle monte modérément au droit du surplomb, dont la hauteur est estimée à environ 10 m. Il accepte un profil approximatif pour le simulateur. Ne pas traiter 10 m comme une mesure, ni confondre l'erreur RGE de 64,88 m avec la hauteur de la roche.

## Calcul sur les données du dépôt
Les anomalies RGE par rapport à l'axe BD TOPO se concentrent notamment entre les stations historiques 1175,59 et 1510,52 m (écart > 5 m). Cela ne localise pas un manque de retours LiDAR. Les deux projets ont été comparés par projection horizontale au plus proche segment de l'axe BD TOPO. Les stations des deux projets diffèrent.

Variante explicite : examples/carroz_d6_approx.json. Bornes aux sommets 160 et 203 (indices zéro-based) du projet carroz_d6_3d.json :
- 1168,034 à 1514,330 m sur le chaînage XY BD TOPO ; longueur 346,296 m.
- 668,80 à 697,10 m, dénivelé +28,30 m, pente moyenne 8,172 %.
- Interpolation linéaire et transitions smoothstep sur 30 m à chaque extrémité ; 42 points intérieurs modifiés.
- Au point historique le plus aberrant, station projetée BD TOPO 1338,71 m : 682,748 m estimés contre 682,100 m BD TOPO et 746,98 m RGE.
- Écart maximal de la variante au profil BD TOPO : 3,640 m ; RMSE sur les sommets de l'intervalle : 1,253 m. Pente locale maximale absolue 20,262 % avant / 12,319 % après. Maximum global inchangé : 21,028 %.
- Géométrie XY, altitudes aux bornes et hors intervalle, sources historiques préservées. Le profil de référence BD TOPO reste le choix par défaut ; utiliser la variante comme essai, non comme correction mesurée.

## Reproduire et affiner avec les données locales
```powershell
.\.venv\Scripts\python -m unittest -v test_profile_bridge
.\.venv\Scripts\python profile_bridge.py --comparison-csv outputs/carroz_comparaison.csv --tolerance 2 --max-offset 3 -o outputs/carroz_lidar_intervals.json
.\.venv\Scripts\python profile_bridge.py --project examples/carroz_d6_3d.json --start-index 160 --end-index 203 --transition 30 -o outputs/carroz_d6_approx.json
.\.venv\Scripts\python cli.py examples/carroz_d6_approx.json --mnt-lidar --ortho -o outputs/carroz_d6_approx.zip
.\.venv\Scripts\python mesh_audit.py outputs/carroz_d6_approx.zip --strict
```
Le CSV local de Codex n'est pas publié. Le diagnostic CSV encadre les écarts du MNT LiDAR vs BD TOPO (>2 m par défaut), les données manquantes ou les points trop éloignés de l'axe (>3 m). Les seuils sont des hypothèses configurables. Ne pas assimiler un MNT correct à la visibilité de la chaussée par le laser. Si le CSV historique échoue sur nodata, conserver ces stations avec cellule lidar_mnt_m vide. Identifier ensuite les vrais retours de chaussée dans les LAZ (PR #8) et affiner les bornes. Ne jamais utiliser directement les indices historiques OSRM sur le projet BD TOPO. Vérifier les correspondances géographiques.

Comparer le ZIP expérimental au ZIP BD TOPO, en particulier les raccords, les écarts chaussée/MNT et la pente réelle au droit de la falaise. Éviter de niveler le terrain environnant sur toute sa largeur. Ne pas déplacer ou inventer de roche à partir de ces altitudes. Séparer sous-face de rocher et chaussée ; estimer le gabarit seulement avec des données appropriées. Tester dans Blender/ksEditor puis Practice avec identifiant distinct.

## Tests
6 tests unitaires locaux réussis (Python 3.13), code et tests identiques aux blobs GitHub. Calcul sur les deux JSON réels effectué indépendamment en JavaScript, invariants XY et altitude vérifiés. Le ZIP réel, les collisions, la hauteur du surplomb et la suite complète intégrée ne sont pas validés ici : raster/LAZ/CSV local absents. Aucune modification du projet de référence.
