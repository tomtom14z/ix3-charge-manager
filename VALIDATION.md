# Validation — 5 décembre 2026

- Python 3.13.18, Home Assistant de référence 2025.12.0 et frontend 20251203.0.
- 61 tests Python : modèle, apprentissage, horodatage tardif/rejoué, pauses, compteur réinitialisé, coupure, objectif de départ, réserve, arming et inversion du switch, erreurs de commande.
- Installation isolée par formulaire HA avec ses dépendances frontend : 17 entités créées, page latérale et module enregistrés, registre d’entités complet, renommage conservé, rechargement sans doublon et déchargement réussis.
- 15 tests JavaScript avec jsdom : enregistrement de la carte, progression, paliers et escalier, couleurs conditionnelles, valeurs inconnues, renommage, isolation d’instance, erreurs de service, arming séparé, fuseau de départ, éditeur visuel et injection de texte.
- Ruff : contrôles réussis.
- Tests du ZIP : fichiers backend/frontend et image inclus, checksum correct, construction reproductible.
- Blueprint iPhone : YAML lu et validé par le schéma de blueprint d’automatisation HA.
- Tableau de bord natif facultatif : YAML lu, 6 cartes.
- Avertissements provenant du serveur HTTP HA de référence : dépréciation et conseil de clé aiohttp.

Aucun essai matériel ni accès au Home Assistant de l’utilisateur. Le firmware Trydan Pro, les attributs BMW réellement exposés et le rendu sur iPhone restent à vérifier. Les tests DOM ne remplacent pas un essai Safari ou Companion sur téléphone. Les versions HA ultérieures à la base testée ne sont pas toutes certifiées.

Le dépôt est public et au format HACS ; la disponibilité de chaque release dépend de la réussite des workflows GitHub. L’ajout et l’installation depuis le HACS de l’utilisateur restent à effectuer.
