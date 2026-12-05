# Validation — 5 décembre 2026

- Python : 3.13.18. Home Assistant de référence : 2025.12.0.
- 61 tests réussis : calcul physique, apprentissage, horodatage tardif/rejoué, pauses, compteur réinitialisé, coupure, objectif de départ, réserve, arming et inversion du switch, erreurs de commande.
- Installation isolée par formulaire HA : 17 entités créées, rechargement et déchargement réussis.
- Ruff : contrôles réussis.
- Blueprint iPhone : YAML lu et validé par le schéma de blueprint d’automatisation HA.
- Tableau de bord : YAML lu, 6 cartes natives.
- Un avertissement de dépréciation provenant du serveur HTTP HA de référence.

Aucun essai matériel ni accès au Home Assistant de l’utilisateur. Le firmware Trydan Pro, les attributs BMW réellement exposés et le rendu sur iPhone restent à vérifier. Paquet au format HACS préparé ; dépôt de développement privé. La disponibilité d’une release dépend de la réussite des workflows GitHub.
- Deux tests supplémentaires vérifient le contenu, le checksum et la reproductibilité du ZIP HACS.
- L’acceptation du dépôt par HACS en ligne ne pourra être vérifiée qu’après publication.
