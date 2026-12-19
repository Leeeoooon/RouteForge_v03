# Reprise Codex — RouteForge V0.5

Base : f0e011ad (master au moment de la préparation). Cette branche rassemble les changements des PR #1 à #6 en un commit ; **ne pas fusionner à la fois cette branche et les six PR séparées**. Aucun changement sur master.

## Reprise
1. Préserver les modifications locales : git status, git diff, commit local si approprié. Ne jamais faire reset --hard.
2. git fetch origin ; examiner les différences entre le master actuel et origin/chatgpt/integration-v05. Intégrer dans une branche de test locale distincte ; résoudre les conflits explicitement si master a avancé.
3. Installer les dépendances existantes via Installer_Terrain.bat, lancer python -m unittest -v, puis node dev/test_ui_consistency.js, puis python dev/browser_smoke.py sur un serveur arrêté.
4. Générer examples/carroz_balme.json avec --terrain-ign --ortho. Comparer les altitudes aux MNT et aux sources indépendantes. Exécuter python profile_audit.py examples/carroz_balme.json -o profile_report.json et python mesh_audit.py <ZIP> --strict. Ne pas modifier artificiellement les altitudes.
5. Contrôler le résultat dans Blender/ksEditor puis Practice avec une installation distincte. Ne pas écraser une piste existante. Ne pas annoncer de circuit jouable avant cet essai.
6. Si tout est validé, actualiser TESTS.txt, CHANGELOG.md, PROJECT_STATE.md, ROADMAP.md, puis intégrer la branche. Fermer les PR individuelles comme remplacées seulement après vérification.

## Correctifs réunis
- #1 : audit du profil longitudinal, données originales préservées.
- #2 : vérification des réponses IGN, cohérence des altitudes, protection des sources et ZIP atomique.
- #3 : contrôle des recouvrements XY et triangles invalides, budget borné.
- #4 : profil à distance réelle, réponses asynchrones obsolètes, paramètres terrain/ortho et nom d'export.
- #5 : contrôle du cache IGN et reconstruction des entrées invalides.
- #6 : limitation à 4 départs de requêtes altimétriques/s par processus, gestion 429 et Retry-After.

## Tests réels exécutés par ChatGPT
7 tests profil, 38 tests sur copie V0.3 avec #2, 7 tests maillage, 7 contrôles UI JavaScript sur DOM simulé, 6 tests cache et 6 tests réseau. Une copie V0.3 avec #2 et #6 passe 44 tests (inclut les 38 précédents). Trois tests d'intégration cache sont ajoutés mais non exécutés ici. La suite intégrée V0.5, le navigateur réel et le réseau réel ne sont pas validés. La démo terrain V0.3 : 4320 triangles et 25883 paires candidates contrôlés, zéro recouvrement XY.

## Priorités suivantes
- Balme : 129/362 segments au-dessus de 20 % et 101,52 % sur une fenêtre de 30 m. Le profil source est anormal ; la cause exacte reste inconnue.
- Raccords terrain/route et T-junctions ; interpolation raster documentée ; ponts/tunnels ; test de collision 3D.
- Sécuriser l'exécution Blender en session dédiée ; valider KN5 et Practice.
- Ensuite : optimisation, bâtiments, végétation, import LAS/LAZ, fusion multi-passages.
- Limiter les appels aux services publics et conserver provenance/licences.

Consulter AUDIT_V05.md pour les constats historiques ; tenir compte des correctifs plus récents listés ci-dessus.
