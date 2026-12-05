# iX3 Charge Manager — 0.1.1 expérimentale

Superviseur Home Assistant pour une BMW iX3 G08 et une V2C Trydan / Trydan Pro,
utilisant **les intégrations BMW CarData et V2C déjà installées**. Aucun compte,
jeton BMW ou accès direct à une API : uniquement les entités locales Home Assistant.

Cette version est développée et testée en environnement isolé. Elle n’a pas encore
été essayée sur la voiture et la borne de son utilisateur. Le plafond de pourcentage
est logiciel et approximatif : il dépend de Home Assistant, des données et de la
réussite de la commande de pause. Un arrêt de Home Assistant peut laisser la borne
charger. Les protections électriques et le délestage restent gérés par la V2C.

## État et installation

Dépôt de développement : **privé**, `tomtom14z/ix3-charge-manager`.
Le workflow GitHub vérifie le code et prépare l’archive de la release `v0.1.1`.
La présence effective de la release est visible dans l’onglet **Releases** du dépôt.

**HACS / Marketplace ne peut pas installer directement un dépôt privé.** Le format
est prêt pour HACS, mais l’installation HACS ne deviendra possible qu’avec un dépôt
public. La visibilité du dépôt reste inchangée.

Pour un essai à partir de l’archive privée : télécharger `ix3_charge_manager.zip`
depuis la release, puis en extraire le contenu dans
`/config/custom_components/ix3_charge_manager/`. Vérifier que `manifest.json` se
trouve directement dans ce dossier. Redémarrer HA puis ajouter l’intégration
**iX3 Charge Manager** dans Paramètres → Appareils et services. Choisir les sources
dans le formulaire et laisser le pilotage OFF pour la première charge observée.
Cette méthode d’essai n’apporte pas encore l’installation sans gestion de fichiers
souhaitée ; celle-ci est liée au choix de distribution HACS.

Après mise à disposition dans un dépôt public, la procédure HACS sera :

1. Ajouter le dépôt comme dépôt personnalisé de type **Intégration**.
2. Installer **iX3 Charge Manager** depuis HACS / Marketplace.
3. Redémarrer si demandé, puis ajouter l’intégration et sélectionner les entités.

Les commandes et capteurs sont utilisables directement depuis la fiche
**Appareil → iX3 Charge Manager**. Le tableau de bord natif fourni est facultatif.
La carte d’horaires en escalier est encore une maquette, pas encore un composant
Lovelace installé par cette version.

Base de compatibilité : HA Core **2025.12.0 ou ultérieur**, Python géré par HA.
La base 2025.12.0 est testée ; les versions ultérieures ne sont pas toutes certifiées.
Cette intégration n’est pas soumise au catalogue par défaut HACS / Marketplace.

Voir [la lecture de l’ancien plugin](docs/LEGACY_REVIEW.md) pour les points conservés
et les parties simulées identifiées dans `bmw-ix3-plugin`.

## Sources à sélectionner

| Champ | Entité attendue |
|---|---|
| Pourcentage BMW | Capteur du pourcentage **mesuré**, en 0–100. Ne pas sélectionner un pourcentage prédit par une autre intégration. |
| Puissance V2C | Puissance réellement délivrée au véhicule, unité `W` ou `kW`. |
| Énergie V2C | Compteur délivré au véhicule, unité `Wh` ou `kWh` ; de session ou cumulatif. |
| Véhicule branché | Capteur `binary_sensor` V2C : `on` = véhicule branché. |
| Pause V2C | Entité `switch` contrôlant la pause de la charge. |

**Horodatage BMW :** choisir soit un capteur dédié donnant l’heure de mesure du
pourcentage, soit l’attribut de mesure du capteur SoC. Le nom proposé `timestamp`
est une hypothèse à vérifier dans les attributs de TON intégration. Formats admis :
ISO 8601 avec fuseau, epoch secondes ou millisecondes. Le capteur dédié a priorité.
Aucun repli sur `last_updated` de HA : cela confondrait réception et mesure.
Si l’intégration BMW n’expose aucun horodatage associé au pourcentage, le pilotage
restera bloqué ; il faudra adapter la source avant de l’activer.

Vérifier manuellement le sens de l’interrupteur V2C. Par défaut : **ON = pause**.
Si ON signifie « recharge autorisée », décocher ce réglage. Ne pas choisir le
verrouillage d’accès de la borne ni la coupure de son alimentation électrique.

La case « borne dédiée » doit être confirmée pour activer le pilotage.
Cette V0.1 ne sait pas identifier une voiture invitée : utiliser la même borne pour
une autre voiture avec le superviseur armé risquerait de lui appliquer le SoC BMW.
L’e-Key / SmartLock reste un mécanisme d’accès distinct, à vérifier sur place.

## Utilisation

- **Cible** : 80 % par défaut, réglable de 10 à 100 %. Elle appartient au superviseur,
  et n’est jamais remplacée par une cible éventuellement remontée par BMW.
- **Immédiate** : autorise la recharge maintenant et demande une pause à la cible.
- **Prête au départ** : date et heure ponctuelles. Recharge immédiatement jusqu’à la
  réserve (40 % par défaut, plafonnée à la cible), puis attend le dernier créneau
  estimé compatible avec le départ, avec une marge de 20 minutes par défaut.
- **En pause** : demande une pause tant que le pilotage est activé.
- **Pilotage automatique OFF** : observe et apprend, sans envoyer de commandes.
  Désactiver ce bouton ne change pas l’état de la borne. Pour demander l’arrêt,
  sélectionner « En pause » pendant que le pilotage est ON, puis vérifier la borne.
- **Redémarrage / rechargement / modification des options** : le pilotage revient
  toujours sur OFF. La courbe, la cible et le départ restent sauvegardés.

La puissance prévue (7,4 kW par défaut) doit être adaptée à l’installation : par
exemple 3,7, 7,4 ou 11 kW. Pendant une charge, la prévision utilise une puissance
lissée. La V0.1 ne modifie ni l’intensité, ni les phases, ni le délestage.
Les programmations concurrentes BMW/V2C/evcc et les automatisations existantes
peuvent empêcher le démarrage ou relancer une charge : choisir un seul décideur.

## Première charge et horodatages

Le superviseur commence par enregistrer les points du compteur V2C. Il lui faut
ensuite **une nouvelle mesure BMW dont l’heure tombe dans la période observée**.
Une mesure antérieure à l’installation, au redémarrage ou au branchement actuel
ne suffit pas. Pendant cette attente, le mode observation n’agit pas sur la borne ;
le pilotage armé demande au contraire une pause.

Il faut donc obtenir la première ancre **en mode observation**, lors d’une recharge
gérée normalement par la borne, puis activer le pilotage lorsque le pourcentage
estimé et son horodatage ont été validés. Si BMW ne produit aucune mesure fraîche,
rester en observation : ce cas nécessite une adaptation de la source, pas un
horodatage artificiel. Un flux MQTT connecté n’est pas une preuve de mesure fraîche.

## Apprentissage

- L’énergie est interpolée à l’heure de MESURE BMW, même si le message arrive tard.
- Seuls les vrais pourcentages BMW entraînent le modèle. Les prédictions ne sont
  jamais utilisées comme vérité d’apprentissage.
- Les intervalles mesurés de 3 à 10 points renseignent les tranches de 5 % qu’ils
  traversent. Les grands sauts ne permettent pas d’inventer une courbe détaillée.
- Chaque tranche conserve au maximum 30 observations ; médiane et mélange progressif
  avec le modèle initial limitent l’effet d’une session atypique.
- Les pauses ne comptent pas dans le temps de charge active. Les compteurs remis à
  zéro ou présentant un saut incohérent invalident l’ancre, sans effacer la courbe.
- Une réduction de puissance observée au-delà de 90 % est prise en compte après
  plusieurs observations locales. Elle peut aussi refléter le délestage : ce n’est
  pas une identification certaine d’une limite interne de la batterie.
- La courbe est sauvegardée localement dans le stockage natif HA. Aucun cloud ajouté.
- La « couverture » représente les tranches suffisamment observées, **pas une précision
  garantie**. L’erreur affichée est l’écart en points entre prédiction et mesure BMW
  suivante, pas une mesure de santé de batterie.

## Limites de fraîcheur et comportements d’erreur

La télémétrie de puissance/énergie doit être valide et rapportée par l’intégration
V2C depuis moins de 180 secondes (réglable). Une intégration qui ne republie pas ses
valeurs inchangées peut nécessiter un ajustement ; vérifier le comportement réel.
Les valeurs V2C doivent être celles du véhicule, pas la consommation de la maison.

Le budget d’extrapolation par défaut est **120 minutes de charge active** depuis
la dernière mesure BMW, réglable jusqu’à 240 minutes. Les pauses nocturnes ne le
consomment pas ; une limite absolue de 36 heures s’applique malgré tout.
Si BMW reste silencieux plus longtemps, le pilotage demande une pause. Il ne garantit
pas de terminer une longue charge sans aucune mise à jour BMW.

Une erreur de données, une interruption de télémétrie ou un compteur réinitialisé
impose une nouvelle ancre BMW. Une commande échouée est retentée au plus toutes les
30 secondes. Si le switch annonce la pause mais que la puissance reste supérieure
à 200 W pendant plus de 90 secondes, l’état signale une commande non confirmée.
Le programme ne peut pas forcer une borne inaccessible à s’arrêter.

Le statut « charge autorisée » signifie qu’une reprise a été demandée. La voiture,
SmartLock, une programmation interne ou une panne peuvent encore empêcher la charge.

## Interface et iPhone

Le tableau de bord utilise les cartes natives HA, sans dépendance de carte externe.
Les identifiants initiaux sont fixes (`sensor.ix3_charge_estimated_soc`, etc.) ; adapter
le YAML si tu renommes les entités ou installes plusieurs instances.

Les heures des paliers 70/80/90/100 % sont des projections de charge continue à la
puissance estimée, à partir du démarrage planifié lorsqu’il existe. Les paliers
au-dessus de la cible sont conditionnels : le superviseur ne poursuit pas jusqu’à eux.
La V0.1 n’affiche pas encore d’intervalle de confiance calibré. Une estimation seule
ne certifie jamais 100 % : la fin complète attend une vraie mesure BMW à 100 %. Les fins à 100 % non
apprises sont provisoires. Une pause manuelle invalide le calendrier affiché en tant
que promesse : ce sont des scénarios de reprise.

Pour la Live Activity facultative, copier `examples/live_activity_blueprint.yaml`
dans `/config/blueprints/automation/ix3_charge_manager/live_activity.yaml`, recharger
les automatisations puis créer une automatisation depuis ce blueprint.
Choisir l’action `notify.mobile_app_...` de ton iPhone et le capteur V2C de branchement.
Les autres valeurs correspondent à la première instance de l’intégration.

Nécessite HA Core **2026.7+**, une application Companion compatible, les activités
en direct autorisées et la liaison distante opérationnelle. Mise à jour toutes les
5 minutes et lors des changements d’état. L’écran verrouillé montre une valeur
**estimée**, avec une barre sur 100 %. iOS peut retarder les mises à jour et limite
la durée d’une activité à 8 heures. Le blueprint suit la documentation Companion,
mais n’a pas été vérifié sur l’iPhone de l’utilisateur.

## Vérification progressive sur place

1. Installer et observer une charge sans activer le pilotage.
2. Vérifier les unités, l’horodatage BMW, l’énergie de session et le sens de la pause.
3. Valider une pause/reprise via l’intégration V2C existante, voiture présente.
4. Armer à proximité d’une cible facile à contrôler ; vérifier le pourcentage réel
   et la puissance après l’arrêt. Garder la première session sous observation.
5. Tester une attente suivie d’une reprise, puis un départ planifié avec de la marge.

## Développement et tests

Python 3.13, Home Assistant 2025.12.0, pytest, pytest-asyncio et ruff :

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
```

Les tests couvrent le modèle déterministe, les commandes via le vrai runtime HA,
ainsi que l’installation par formulaire, la création des 17 entités, le rechargement
et le déchargement dans une configuration HA temporaire. Ils ne valident pas le
matériel, le firmware Trydan Pro ou les mises à jour BMW de cette voiture.

Évolutions prévues : association exacte à tes entités, historique de sessions et
validation des erreurs d’heure, intervalles de confiance, départs récurrents,
paramètres de température/chauffage, puis publication GitHub/HACS après essais.

## Références techniques

- https://www.home-assistant.io/integrations/v2c/
- https://github.com/kvanbiesen/bmw-cardata-ha
- https://github.com/JustChr/BavarianData
- https://companion.home-assistant.io/docs/notifications/live-activities/
- https://contributors.home-assistant.io/core/integrations/config-flow/

Projet communautaire indépendant, sans affiliation à BMW ou V2C. Licence MIT.
