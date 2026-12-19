# Reprise RouteForge — 19 décembre 2026

Branche de travail `codex/carroz-integration`. La sauvegarde du décor local est le commit `7d1809d`. La fusion `4aea516` contient la consolidation `f637217` des PR #1 à #6. Inutile de réappliquer les PR individuelles. Le projet de référence historique est `examples/carroz_balme.json`. La variante préparée pour ksEditor est `examples/carroz_d6_3d.json`.

## Diagnostic des Carroz

À la station 1 340,72 m du projet original (6,6147265° E, 46,0440265° N), la valeur sauvegardée et une nouvelle interrogation de l’API valent 746,98 m. Un GetMap numérique RGE ALTI au même point donne 746,976 m. Le MNT LiDAR HD à 1 m donne 682,459 m. Sur l’axe BD TOPO de la D6, à 1,61 m en plan, le Z 3D interpolé vaut 682,099 m. Même en réinterrogeant le service RGE ALTI sur cet axe, on obtient 738,84 m. Cette anomalie existe en entrée du moteur 3D. Le faible décalage planimétrique n’en explique qu’une partie.

Sur les 363 positions OSM, l’écart quadratique moyen au profil BD TOPO interpolé est de 13,11 m pour l’API historique et de 1,15 m pour le MNT LiDAR. Écarts absolus maximaux respectifs de 64,88 m et 10,00 m. La comparaison porte sur des produits IGN différents. La précision absolue de la chaussée nécessite des points de contrôle indépendants. La D6 longe et passe sous un surplomb. Le rôle exact de l’acquisition, de la classification ou de l’interpolation du RGE ALTI à chaque pixel reste indéterminé. [Description de la montée](https://www.lescarroz.com/equipement/montee-balme-les-carroz-les-carroz-daraches/)

## Variante pour ksEditor

L’axe provient des géométries routières 3D de la BD TOPO. Les extrémités sont projetées sur la D6 continue, les sommets intermédiaires conservés et les altitudes interpolées linéairement entre sommets. La distance entre les deux tracés est contrôlée dans les deux sens. Aucun lissage vertical. La chaussée reste modélisée à 6 m. L’accotement estimé a été réduit de 2 à 1 m car la bande de 2 m se repliait sur un segment court. Le terrain utilise le MNT dérivé LiDAR HD, à 1 m en Lambert-93. Ce projet ne contient aucun nuage brut.

| Contrôle | Original OSRM / RGE ALTI | Variante BD TOPO / LiDAR |
| --- | ---: | ---: |
| Longueur | 2 528,49 m | 2 520,78 m |
| Pente locale maximale absolue | 146,94 % | 21,03 % |
| Pente maximale absolue sur 30 m | 101,52 % | 18,33 % |
| Segments au-dessus de 20 % | 129 / 362 | 6 / 342 |
| Triangles route et terrain | 13 196 | 13 456 |
| Recouvrements XY en audit strict complet | 0 | 0 |

La variante présente encore un écart route–MNT atteignant 9,89 m. Les raccords en falaise, les discontinuités de collision, l’orientation en jeu des marqueurs et la conduite restent à vérifier. Une génération CPU de la variante avec le cache local a pris 2,76 s et atteint 100 Mio de mémoire résidente de pointe. ZIP de génération de 2 992 078 octets. Pas de mesure de FPS en jeu ni de VRAM.

## Reproduire sur Windows

Dans le dossier du dépôt, utiliser le Python de l’environnement local. Les fichiers de sortie et les caches sont exclus de Git.

```powershell
.\.venv\Scripts\python dev/carroz_reference.py
.\.venv\Scripts\python cli.py examples/carroz_d6_3d.json --mnt-lidar --ortho -o outputs/carroz_d6_3d.zip
.\.venv\Scripts\python profile_audit.py examples/carroz_d6_3d.json -o outputs/carroz_d6_profile.json
.\.venv\Scripts\python mesh_audit.py outputs/carroz_d6_3d.zip --strict
```

Le script de comparaison écrit `outputs/carroz_comparaison.csv` (363 stations) et un nouveau projet dans `outputs/`. La version de référence des sources peut évoluer côté IGN. Pour recalculer la variante sur les données du jour, exporter le JSON issu de ce script. Le projet versionné fige l’axe routier.

## Validation et prochaine étape

78 tests Python, 7 contrôles JavaScript et test navigateur Edge réussis. L’export du cas réel contient la même scène que l’aperçu WebGL. L’audit strict de la variante a examiné 103 993 paires candidates. Zéro face invalide, dégénérée ou retournée en XY. Le contrôle 2D ne teste pas les fissures 3D.

Dans une session indépendante de Blender 4.2 (bpy), BLEND et FBX ont été créés. `dev/verify_fbx.py` a réimporté le FBX et vérifié les positions, le nombre de faces, la présence d’UV, les matériaux, les chemins de textures et les positions des sept marqueurs. Le dossier local `outputs/d6_blender/carroz_d6_3d/` et le kit `outputs/carroz_d6_kseditor.zip` sont prêts pour l’éditeur.

Prochaine validation : ouvrir le FBX avec les textures dans ksEditor officiel, régler les shaders et les surfaces, exporter `carroz_d6_3d.kn5`, puis contrôler départ, chronométrage, collisions et conduite en Practice sous un identifiant distinct. Ni l’exécutable du jeu ni ksEditor n’ont été trouvés dans les bibliothèques Steam inspectées. Aucun KN5 validé. Les relevés véhicule, les LOD dynamiques et les trajectoires IA restent à développer.
