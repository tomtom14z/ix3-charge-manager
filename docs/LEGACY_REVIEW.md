# Lecture de l’ancienne intégration

Source consultée : [tomtom14z/bmw-ix3-plugin](https://github.com/tomtom14z/bmw-ix3-plugin), branche `main`, le 5 décembre 2026.
Le dépôt source reste inchangé. La dernière release non brouillon vue est `v1.0.5` ; les constats ci-dessous portent sur `main`.

## Idées conservées

- Supervision commune BMW et V2C, avec sélection d’un objectif et d’un départ.
- Conservation d’un historique pour apprendre progressivement les conditions de recharge.
- Paliers intermédiaires et affichage adapté à l’iPhone.
- Préférence pour une mesure BMW plutôt qu’une prédiction, avec une sélection explicite dans la nouvelle version.

Aucun module de l’ancienne intégration n’a été copié dans le moteur actuel. Les noms d’entités d’exemple ne sont pas supposés être ceux de l’installation réelle.

## Points trouvés dans le code

| Partie | Constat dans l’ancienne version | Choix dans la nouvelle version |
|---|---|---|
| `coordinator.py`, `_update_v2c_data` | Retourne des valeurs simulées : charge active, 7,4 kW et 32 A. | Lecture des capteurs de puissance et d’énergie V2C sélectionnés dans HA. |
| `coordinator.py`, `control_v2c_charging` | Journalise le souhait de commande puis renvoie `True`, sans envoi à la borne. | Appel réel de `switch.turn_on` / `switch.turn_off`, sens configurable et contrôle de cohérence. |
| `services.py`, `_calculate_charging_start_time` | SOC fixé à 65 % et capacité fixée à 80 kWh ; `_create_charging_automation` ne fait qu’écrire dans le journal. | Pourcentage mesuré/estimé, capacité utile paramétrable et décision périodique de pause/reprise. |
| `coordinator.py`, données manquantes | Un pourcentage manquant peut être remplacé par `0.0` ; `last_update` est l’heure locale du traitement. | Inconnu reste inconnu ; ancrage sur l’heure de MESURE BMW, jamais sur une heure de réception inventée. |
| `config_flow.py` | Demande des mots de passe et ses tests de connexion sont simulés. | Sélection des intégrations existantes, sans identifiant BMW ni mot de passe V2C. |
| `charge_learning.py` | Apprend surtout les valeurs `time_remaining` fournies par BMW ; l’appel d’enregistrement n’est effectué que lorsque l’état vaut `CHARGING`, ce qui peut empêcher la finalisation prévue à l’arrêt. | Apprentissage à partir des variations de SOC mesuré alignées avec l’énergie délivrée ; les estimations ne s’auto-entraînent pas. |

Ces points expliquent des limites probables du code ; ils ne constituent pas une reproduction des incidents sur l’installation réelle.

## Migration

La nouvelle intégration utilise le domaine `ix3_charge_manager`, distinct de `bmw_ix3_plugin`.
Elle n’importe ni les identifiants ni l’ancien historique d’apprentissage, dont le sens et la qualité diffèrent.
Avant d’armer le nouveau pilotage, désactiver les anciens automatismes pouvant commander la V2C.
Les intégrations BMW CarData et V2C d’origine restent les sources de données et de commande.

## Présentation livrée en v0.2.0

La page latérale et la carte de tableau de bord gardent une barre de batterie de 0 à 100 %, avec les pourcentages au-dessus des repères 80/90/100 et les heures correspondantes décalées en escalier sous ces repères. L’illustration de l’iX3 et de la V2C est incluse ; elle est colorée uniquement pendant une charge détectée. Le tableau de bord natif d’exemple reste disponible.
