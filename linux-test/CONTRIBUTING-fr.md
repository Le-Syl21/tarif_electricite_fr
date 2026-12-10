# Environnement Home Assistant local (Linux)

Ce répertoire lance une instance Home Assistant isolée dans un conteneur Linux.
Le dépôt est monté dans le conteneur : l'intégration testée est donc celle du
checkout courant, sans copie ni installation HACS. La configuration de Home
Assistant est conservée dans `linux-test/config/` (ignoré par Git).

Installez Podman (utilisé par défaut) ou Docker, puis depuis la racine du dépôt :

```bash
bash linux-test/run_dev_container.sh
```

Ouvrez <http://localhost:9123> et terminez l'assistant de premier démarrage de
Home Assistant. Ajoutez ensuite **Tarif électricité FR** dans *Paramètres →
Appareils et services → Ajouter une intégration*. L'instance a besoin d'un accès
Internet pour récupérer les prix (et les couleurs RTE pour Tempo).

Arrêtez l'instance avec `Ctrl+C`. Les changements Python sont pris en compte au
prochain démarrage ; la configuration et les données HA restent conservées.
Pour utiliser Docker au lieu de Podman :

```bash
CONTAINER_ENGINE=docker bash linux-test/run_dev_container.sh
```

Le port local par défaut est `9123`. Pour en choisir un autre :

```bash
LINUX_DEV_PORT=9124 bash linux-test/run_dev_container.sh
```

## Lancer pytest

Dans un autre terminal, depuis la racine du dépôt :

```bash
bash linux-test/run_tests.sh
```

Les tests s'exécutent dans un conteneur temporaire et l'instance Home Assistant
peut rester démarrée. Pour cibler un fichier ou un test :

```bash
bash linux-test/run_tests.sh tests/test_integration.py
bash linux-test/run_tests.sh tests/test_integration.py -k boolean_entity
```

`requirements_dev.txt` installe Home Assistant et inclut `requirements_test.txt`
pour fournir un environnement de développement complet. L'image pytest installe
uniquement `requirements_test.txt` : pytest et son harness Home Assistant
fonctionnent sans lancer de serveur HA. Les deux images utilisent Python 3.14 et
sont reconstruites par leur script de lancement.
