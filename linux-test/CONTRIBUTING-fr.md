# Environnement Home Assistant local (Linux)

Ce répertoire lance une instance Home Assistant isolée dans un conteneur Linux.
Le dépôt est monté dans le conteneur : l'intégration testée est donc celle du
checkout courant, sans copie ni installation HACS. La configuration de Home
Assistant est conservée dans `linux-test/config/` (ignoré par Git).

Installez Podman (utilisé par défaut) ou Docker, puis depuis la racine du dépôt :

```bash
bash linux-test/run_dev_container.sh
```

Ouvrez <http://localhost:9124> et terminez l'assistant de premier démarrage de
Home Assistant. L'intégration **Tarif électricité FR** est préconfigurée en
option Base, 6 kVA : aucune étape *Ajouter une intégration* n'est nécessaire.
Il n'y a pas besoin de l'installer depuis HACS ; l'instance charge le code monté
depuis le checkout. Elle a besoin d'un accès Internet pour récupérer les prix
(et les couleurs RTE pour Tempo).

La configuration de démo n'active pas `default_config`, afin d'éviter de charger
le bundle d'intégrations optionnelles. HA initialise tout de même des composants
de base, dont le frontend (nécessaire à l'interface) et la découverte USB ; leurs
dépendances sont listées dans `linux-test/requirements_dev.txt`. Les intégrations
facultatives déjà ajoutées pendant l'assistant restent enregistrées dans la
configuration persistante : supprimez celles qui ne servent pas depuis
*Paramètres → Appareils et services → Intégrations* pour éviter leurs erreurs.
Une ancienne configuration contenant uniquement `default_config:` est convertie
automatiquement ; les configurations personnalisées sont préservées.

Le dépôt est monté dans `/workspace` et Home Assistant y découvre
`custom_components/tarif_electricite_fr` directement. Le script ajoute une
configuration Base 6 kVA dans `linux-test/config/configuration.yaml` si aucune
configuration Tarif n'y figure déjà. Modifiez ce bloc pour tester une autre
option ou puissance. Les modifications Python ne nécessitent pas de reconstruire
l'image ; redémarrez simplement Home Assistant pour les charger. Reconstruisez
l'image après une modification des dépendances.

Arrêtez l'instance avec `Ctrl+C`. Les changements Python sont pris en compte au
prochain démarrage ; la configuration et les données HA restent conservées.
Pour utiliser Docker au lieu de Podman :

```bash
CONTAINER_ENGINE=docker bash linux-test/run_dev_container.sh
```

Le port local par défaut est `9124`. Pour en choisir un autre :

```bash
LINUX_DEV_PORT=9125 bash linux-test/run_dev_container.sh
```

## Lancer pytest

Dans un autre terminal, depuis la racine du dépôt :

```bash
bash linux-test/run_tests.sh
```

Les tests s'exécutent dans un conteneur temporaire, créé à partir de la même image
que Home Assistant. Ils utilisent une instance séparée et peuvent donc tourner
pendant que HA reste démarré. Pour cibler un fichier ou un test :

```bash
bash linux-test/run_tests.sh tests/test_integration.py
bash linux-test/run_tests.sh tests/test_integration.py -k boolean_entity
```

`linux-test/requirements_dev.txt` installe Home Assistant et inclut
`requirements_test.txt` pour fournir un environnement de développement complet. Les deux commandes
utilisent l'image locale `tarif-electricite-fr-ha-test` ; elle est reconstruite
au lancement si nécessaire. La commande pytest ne démarre pas le serveur HA.
