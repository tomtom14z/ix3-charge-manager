# iX3 Charge Manager v0.2.0 — expérimentale

Interface intégrée au superviseur BMW CarData + V2C : installation et mises à jour via HACS / Marketplace, sans fichiers de carte à copier.

- Page **iX3 Recharge** ajoutée automatiquement au menu latéral.
- Illustration de l’iX3 bleu nuit et de la V2C, câble vert pendant la charge réellement détectée.
- Barre 0–100 %, pourcentages 80/90/100 au-dessus des repères et heures en escalier en dessous.
- Cible, mode, départ, réserve et pilotage réglables dans la page ; carte également disponible dans l’éditeur visuel des tableaux de bord.
- Affichage des jours suivants et des données indisponibles, prise en charge des entités renommées et des instances distinctes.
- Objectif de pourcentage, planification ponctuelle du départ et apprentissage local du moteur v0.1 conservés.

Validation : 61 tests Python sur HA Core 2025.12.0 et 15 tests JavaScript. Le pilotage reste OFF après installation ou rechargement. Aucun essai sur la voiture ou la borne de l’utilisateur : vérifier les entités, l’horodatage BMW et le sens du switch en observation avant d’armer.

L’affichage dans l’application Companion est inclus. L’activité iOS sur écran verrouillé reste un blueprint facultatif distinct, à configurer et à vérifier sur l’iPhone.
