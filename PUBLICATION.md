# Distribution

Dépôt de développement : `tomtom14z/ix3-charge-manager`, **privé**.
Le dépôt historique `tomtom14z/bmw-ix3-plugin` n’est pas modifié.

La release `v0.1.1` contient une archive complète d’intégration `ix3_charge_manager.zip` et sa somme `SHA256SUMS`.
Le workflow `Tests and package` vérifie le code puis crée la release privée lors du premier envoi de cette version sur `main`.
Le workflow `HACS release asset` peut joindre ces mêmes fichiers lorsqu’une release est publiée depuis l’interface GitHub.

La structure du code et le format du paquet sont préparés pour HACS. **HACS standard ne lit pas les dépôts privés**, même si leur propriétaire est connecté à HACS.
Toute distribution par HACS nécessitera un dépôt public, à décider séparément. Aucun réglage de visibilité n’est modifié par les workflows.

Les workflows utilisent exclusivement le jeton éphémère `github.token` du dépôt ; aucun jeton personnel n’est intégré au code.
Les identifiants BMW et V2C ne sont pas nécessaires à cette intégration. Le stockage d’apprentissage reste local au Home Assistant.
