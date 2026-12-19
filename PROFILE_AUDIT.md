# Audit du profil longitudinal

Depuis la racine :

`python profile_audit.py examples/carroz_balme.json -o profile_report.json`

Options : `--threshold 20 --window 30 --strict`. Le seuil est indicatif, pas une limite physique universelle. Le mode strict renvoie 2 si des segments dépassent le seuil ; aucune correction automatique.

## Cas réel V0.5 (f0e011ad)

Analyse numérique indépendante du JSON source : 2528.49 m, 129/362 segments au-delà de 20 %, 817.32 m concernés, pente brute maximale 146.94 %, pente sur fenêtres de 30 m évaluées aux sommets 101.52 %. Les anomalies ne sont donc pas uniquement des pics sur un seul segment.

Sept tests ciblés exécutés localement avec Python 3.13 : réussis. Suite complète V0.5 et intégration Windows non réexécutées. L'analyse du JSON réel ci-dessus a été reproduite indépendamment en JavaScript.

## Suite

Comparer le profil source IGN au raster puis à des relevés indépendants, vérifier CRS et ordre des coordonnées/réponses, résolution et provenance, ponts et tunnels. Ne pas lisser ou écrêter silencieusement les mesures. Le module autonome ne change ni le moteur ni les exports existants. Intégrer le rapport à quality.json après validation avec Codex.
