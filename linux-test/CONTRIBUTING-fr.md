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
Home Assistant. Ajoutez ensuite **Tarif électricité FR** dans *Paramètres →
Appareils et services → Ajouter une intégration*. L'instance a besoin d'un accès
Internet pour récupérer les prix (et les couleurs RTE pour Tempo).

La configuration de démo n'active pas `default_config`, afin d'éviter de charger
le bundle d'intégrations optionnelles. HA initialise tout de même des composants
de base, dont le frontend (nécessaire à l'interface) et la découverte USB ; leurs
dépendances sont listées dans `requirements_dev.txt`. Une ancienne configuration
contenant uniquement `default_config:` est convertie automatiquement ; les
configurations personnalisées sont préservées.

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

`requirements_dev.txt` installe Home Assistant et inclut `requirements_test.txt`
pour fournir un environnement de développement complet. Les deux commandes
utilisent l'image locale `tarif-electricite-fr-ha-test` ; elle est reconstruite
au lancement si nécessaire. La commande pytest ne démarre pas le serveur HA.
