# iX3 Charge Manager v0.1.1 — expérimentale

Première version du superviseur utilisant les entités BMW CarData et V2C déjà installées dans Home Assistant.

- Objectif de pourcentage et réserve immédiate.
- Départ ponctuel planifié avec marge.
- Estimation à partir du compteur V2C, recalée sur les mesures BMW horodatées.
- Apprentissage local par tranches et projections 70/80/90/100 %.
- 17 entités HA, formulaire de configuration et exemples de tableau de bord / Live Activity.
- Pilotage désactivé au démarrage et après rechargement.

61 tests passent sur Python 3.13 et HA Core 2025.12.0. Aucun essai sur la voiture ou la borne de l’utilisateur : vérifier les entités, l’horodatage BMW et la polarité du switch en observation avant d’armer le pilotage.

La carte avec horaires en escalier est encore une maquette et n’est pas incluse comme carte Lovelace dans cette version.

Le dépôt et cette release sont privés. HACS standard ne peut pas installer un dépôt privé ; la publication de cette archive ne modifie pas la visibilité du dépôt.
