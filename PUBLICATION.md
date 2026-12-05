# Distribution

Dépôt public : [tomtom14z/ix3-charge-manager](https://github.com/tomtom14z/ix3-charge-manager).
Le dépôt historique `tomtom14z/bmw-ix3-plugin` n’est pas modifié.

La release `v0.2.0` contient l’archive complète `ix3_charge_manager.zip` et sa somme `SHA256SUMS`.
La carte et l’illustration sont incluses dans l’archive ; aucune installation de ressource frontend supplémentaire.

Le workflow **Tests and package** vérifie Python, JavaScript et le paquet puis crée la release lors du premier envoi de cette version sur `main`.
Le workflow **HACS release asset** peut joindre ces mêmes fichiers lorsqu’une release est publiée depuis l’interface GitHub.
Une version déjà publiée n’est pas remplacée : augmenter le numéro pour publier des corrections.

Le dépôt peut être ajouté comme dépôt personnalisé de type Intégration dans HACS / Marketplace ; il n’est pas soumis au catalogue par défaut.
Les workflows ne changent pas la visibilité du dépôt.

Les workflows utilisent exclusivement le jeton éphémère `github.token` du dépôt ; aucun jeton personnel n’est intégré au code.
Les identifiants BMW et V2C ne sont pas nécessaires à cette intégration. Le stockage d’apprentissage reste local au Home Assistant.
