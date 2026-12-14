# Tarif électricité FR

<img src=".github/flags/gb.svg" height="14" alt="GB"> [English](#english) | <img src=".github/flags/fr.svg" height="14" alt="FR"> [Français](#français)

A Home Assistant integration for the French regulated electricity prices (EDF "Tarif Bleu": Base, Heures Creuses, Tempo), with the Tempo day colours.
Une intégration Home Assistant pour les tarifs réglementés de l'électricité (« Tarif Bleu » d'EDF : Base, Heures Creuses, Tempo), avec les couleurs Tempo.

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Le-Syl21&repository=tarif_electricite_fr&category=integration)

<a name="français"></a>
## <img src=".github/flags/fr.svg" height="14" alt="FR"> Français

### Ce que ça donne

Pour une option et une puissance souscrite, l'intégration crée :

| Entité | Option | Quoi | Exemple |
|---|---|---|---|
| `sensor.prix_kwh_actuel` | toutes | Prix du kWh TTC, à brancher dans le tableau de bord Énergie | 0,1589 |
| `binary_sensor.heures_creuses` | toutes | Allumé pendant les heures creuses ; `next_change` donne la prochaine bascule si elle est calculable | Allumé, jusqu'à 06:00 |
| `sensor.periode_actuelle` | toutes | Période en cours | `rouge_hp` |
| `sensor.abonnement_mensuel` | toutes | Abonnement mensuel TTC | 15,86 € |
| `sensor.prix_en_vigueur_depuis` · `sensor.source_des_prix` | toutes | Diagnostic | 01/08/2026, CRE |
| `sensor.prix_kwh_hp` · `sensor.prix_kwh_hc` | Heures Creuses | Prix de chaque période | 0,2142 · 0,1589 |
| `sensor.prix_kwh_bleu_hc` · `sensor.prix_kwh_bleu_hp` · `sensor.prix_kwh_blanc_hc` · `sensor.prix_kwh_blanc_hp` · `sensor.prix_kwh_rouge_hc` · `sensor.prix_kwh_rouge_hp` | Tempo | Les six prix Tempo | 0,7295 |
| `sensor.couleur_du_jour` · `sensor.couleur_de_demain` | Tempo | Couleur Tempo | Bleu / Blanc / Rouge |
| `sensor.jours_bleus_restants` · `sensor.jours_blancs_restants` · `sensor.jours_rouges_restants` | Tempo | Jours restants dans la saison | 281 / 43 / 22 |
| `sensor.cout_derniere_heure` · `sensor.cout_24_heures` · `sensor.cout_7_jours` · `sensor.cout_30_jours` | toutes | Ce qu'a coûté l'électricité sur la dernière heure, les dernières 24 h, 7 et 30 jours glissants, abonnement compris (voir plus bas) | 3,42 € |
| `sensor.cout_du_jour` · `sensor.cout_de_la_veille` · `sensor.cout_de_l_avant_veille` | toutes | Ce que coûte la journée en cours depuis son début, et ce qu'ont coûté la veille et l'avant-veille entières, abonnement compris. En Tempo, l'attribut `colour` donne la couleur du jour. Une journée va de minuit à minuit, et **de 6 h à 6 h en Tempo**, comme la couleur et les prix | 1,35 € · 4,12 € |

En option Base il n'y a qu'un prix : c'est `sensor.prix_kwh_actuel`, sans capteur de période supplémentaire.

Les capteurs de coût reprennent le coût que le tableau de bord Énergie calcule pour votre raccordement au réseau, à condition que son prix soit `sensor.prix_kwh_actuel`, et y ajoutent la part d'abonnement de la période (mensuel × 12 / 365 par jour ; pour la journée en cours, la part déjà écoulée). Ils sont recalculés toutes les 5 minutes, à partir des statistiques que le recorder garde sans limite de durée : la fenêtre de 30 jours marche même si l'historique n'est gardé que 10 jours. Sans tableau de bord Énergie configuré, ils restent inconnus. Les attributs `energy_cost` et `subscription_share` donnent les deux parts séparément.

Les identifiants sont **les mêmes chez tout le monde**, quelle que soit la langue de Home Assistant : les exemples ci-dessous marchent tels quels. Les libellés affichés, eux, sont traduits. Le capteur binaire existe aussi en option Base, où il reste éteint, pour qu'une automatisation écrite pour un contrat fonctionne avec les autres.

Le prix actuel change à la minute près : à l'heure creuse que vous avez indiquée, et à 6 h / 22 h pour Tempo. Une journée Tempo va de 6 h à 6 h le lendemain : à 3 h du matin, c'est encore la couleur de la veille qui s'applique, et l'intégration en tient compte.

La couleur de demain est publiée par RTE la veille vers 11 h ; avant, le capteur « Couleur Tempo de demain » est inconnu. RTE ne publie rien plus à l'avance.

Exemple : la veille d'un jour rouge, chauffer à fond pendant les heures creuses, jusqu'à 6 h.

```yaml
automation:
  - alias: Préchauffer avant un jour rouge
    triggers:
      - trigger: state
        entity_id: binary_sensor.heures_creuses
        to: "on"
    conditions:
      - condition: state
        entity_id: sensor.couleur_de_demain
        state: rouge
    actions:
      - action: climate.set_temperature
        target:
          entity_id: climate.salon
        data:
          temperature: 23
  - alias: Fin du préchauffage
    triggers:
      - trigger: state
        entity_id: binary_sensor.heures_creuses
        to: "off"
    actions:
      - action: climate.set_temperature
        target:
          entity_id: climate.salon
        data:
          temperature: 19
```

### Mise à jour depuis la 0.2

Jusqu'à la 0.2, l'identifiant était fabriqué à partir du nom de l'appareil et du libellé traduit : il changeait donc avec le contrat, la puissance et la langue de Home Assistant.

| Avant (0.2) | Depuis la 1.0 |
|---|---|
| `sensor.tarif_bleu_tempo_9_kva_prix_actuel` | `sensor.prix_kwh_actuel` |
| `sensor.tarif_bleu_tempo_9_kva_prix_jour_rouge_heures_pleines` | `sensor.prix_kwh_rouge_hp` |
| `sensor.tarif_bleu_heures_creuses_6_kva_prix_heures_creuses` | `sensor.prix_kwh_hc` |
| `binary_sensor.tarif_bleu_heures_creuses_6_kva_heures_creuses` | `binary_sensor.heures_creuses` |

Les entités sont renommées au premier démarrage, **sans perdre l'historique**. Un identifiant déjà pris par autre chose est laissé tranquille : l'ancienne entité garde alors son nom. Les automatisations, scripts et cartes qui citent les anciens identifiants sont à corriger à la main — Home Assistant ne les suit pas.

### La carte

L'intégration ajoute sa carte au tableau de bord, sans rien installer : *Modifier le tableau de bord* → *Ajouter une carte* → *Tarif électricité*. Elle trouve seule les entités de votre contrat.

![La carte : Base, Heures Creuses, Tempo](.github/card.png)

- **Base** : le prix du kWh.
- **Heures Creuses** : les deux prix, celui en cours mis en avant, et l'heure du prochain changement.
- **Tempo** : la couleur d'aujourd'hui et de demain, les six prix (celui en cours en gras), le prochain changement et les jours restants (`show_remaining: false` pour les masquer).
- En bas, pour toutes les options : ce qu'ont coûté l'avant-veille et la veille, et ce que coûte la journée en cours, aux couleurs des jours en Tempo. Un clic ouvre un graphique de l'évolution : un point par jour, à la hauteur de ce que le jour a coûté et à sa couleur, sur 30 jours, 90 jours ou un an. Une ligne pointillée donne le coût moyen d'un jour sur la période, sans compter la journée en cours. L'abonnement des jours passés est compté au tarif actuel. Ces cases apparaissent dès que le tableau de bord Énergie a un coût pour le compteur (voir les capteurs de coût).

### Installation

1. Dans HACS, cherchez *Tarif électricité FR* ([ou ouvrez-la directement dans votre HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Le-Syl21&repository=tarif_electricite_fr&category=integration)).
2. Installez-la, redémarrez Home Assistant.
3. *Paramètres* → *Appareils et services* → *Ajouter une intégration* → *Tarif électricité FR*.
4. Choisissez l'option, puis la puissance (en kVA, sur votre facture). Pour Heures Creuses, le calcul par horaires reste le mode par défaut : recopiez les heures de votre facture (`22:00-06:00`, `1h/7h30 & 13h/14h30` ou `HC (22H30-6H30)`). Vous pouvez également suivre une entité booléenne calculée depuis le ZLinky (voir ci-dessous).

#### Suivre une période calculée depuis le ZLinky

L'intégration attend une entité booléenne : `on` signifie heures creuses et `off` heures pleines. Pour Tempo, elle ne calcule pas la couleur : celle-ci reste fournie par RTE. Le choix « Horaires configurés » reste le défaut ; pour basculer, sélectionnez l'entité lors de l'ajout ou ensuite dans *Configurer*. Les horaires HP/HC restent enregistrés et peuvent être réutilisés en revenant au calcul horaire.

Créez les entités avec les helpers Template intégrés à Home Assistant : *Paramètres* → *Appareils et services* → *Assistants* → *Créer un assistant* → *Template* → *Capteur binaire*. Créez un helper pour chaque formule utile et choisissez manuellement l'appareil LiXee dans le champ *Appareil* du helper (ce sélecteur existe dès Home Assistant 2025.3.0). `sensor.zlinky_ptec` et les états PTEC ci-dessous sont des exemples : remplacez-les par l'ID et les états réels de votre ZLinky.

Pour un contrat HP/HC :

État :

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HC..', 'HCJB', 'HCJW', 'HCJR'] }}
```

Disponibilité :

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HC..', 'HP..', 'HCJB', 'HPJB', 'HCJW', 'HPJW', 'HCJR', 'HPJR'] }}
```

Pour Tempo (`HCJB`/`HCJW`/`HCJR` signifient HC ; leurs variantes `HP` signifient HP) :

État :

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HCJB', 'HCJW', 'HCJR'] }}
```

Disponibilité :

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HCJB', 'HPJB', 'HCJW', 'HPJW', 'HCJR', 'HPJR'] }}
```

Collez séparément la première formule dans le champ *État* et la seconde dans *Disponibilité* du helper. Pour Tempo, créez un helper distinct avec les deux formules Tempo. Si votre ZLinky expose LTARF plutôt que PTEC, remplacez les exemples `HC..`, `HP..`, `HCJB`, etc. par les libellés exacts observés dans l'entité (ils dépendent du fournisseur). Un état inattendu rend ainsi le helper indisponible au lieu de le traiter à tort comme HP. Sélectionnez ensuite le helper binaire dans *Reconfigurer* (menu « … » de l'intégration) ; la roue crantée ouvre les réglages de la source active. Voir la [documentation LiXee du ZLinky](https://github.com/fairecasoimeme/Zlinky_TIC#subscription-optarif-values) et celle des [helpers Template](https://www.home-assistant.io/integrations/template/).

L'abonnement n'apparaît pas dans le coût du tableau de bord Énergie : Home Assistant ne sait pas encore y ajouter un coût fixe. Les capteurs de coût de l'intégration, eux, l'incluent (attribut `subscription_share`).

### D'où viennent les prix

Aucun compte ni clé n'est nécessaire.

1. **La CRE** (Commission de régulation de l'énergie) publie l'historique des tarifs réglementés en [données ouvertes](https://www.cre.fr/documents/open-data/historique-des-tarifs-reglementes-de-vente-delectricite-pour-les-consommateurs-residentiels.html). L'intégration prend la ligne en vigueur *à la date du jour* : un changement de prix au 1er février ou au 1er août est appliqué ce jour-là, pas avant.
2. **La grille tarifaire d'EDF** ([PDF](https://particulier.edf.fr/content/dam/2-Actifs/Documents/Offres/Grille_prix_Tarif_Bleu.pdf)) prend le relais quand la CRE n'a pas encore publié un nouveau prix, et pour l'option Base de 18 à 36 kVA, que la CRE ne publie pas. Elle fournit aussi l'abonnement mensuel, tel qu'EDF le facture. Si EDF change la mise en page de sa grille, l'intégration l'ignore plutôt que de lire des prix faux.
3. **Les derniers prix connus** sont conservés : si les deux sources sont injoignables, rien ne tombe à « indisponible ».

Couleurs Tempo : l'API publique de **RTE**, avec [api-couleur-tempo.fr](https://www.api-couleur-tempo.fr) en secours.

### Qui décide quoi

- **Les prix** du Tarif Bleu, Tempo compris, sont proposés par la CRE et fixés par l'État (décision publiée au Journal officiel). Ils sont les mêmes partout en France métropolitaine continentale.
- **La couleur de chaque jour Tempo** est choisie par RTE, le gestionnaire du réseau de transport, la veille vers 11 h, dans la limite de 43 jours blancs et 22 jours rouges par saison (du 1er septembre au 31 août).
- **Vos heures creuses** (option Heures Creuses) sont fixées par votre gestionnaire de réseau de distribution, Enedis ou votre entreprise locale, compteur par compteur, dans le cadre défini par la CRE. Elles figurent sur votre facture. Vous pouvez conserver le calcul par horaires ou suivre un helper booléen Template calculé depuis le ZLinky. Avec la réforme d'Enedis déployée de décembre 2026 à octobre 2027, beaucoup de contrats ont des heures creuses différentes en été (du 1er avril au 31 octobre) et en hiver : renseignez alors celles d'hiver dans le premier champ et celles d'été dans le second, l'intégration bascule seule à chaque saison. Votre fournisseur vous prévient un mois avant le changement : saisissez dès ce moment la date et les nouvelles heures, l'intégration change le jour dit. Les heures creuses Tempo, elles, sont les mêmes pour tous : 22 h - 6 h.

### Vous n'êtes pas client EDF ?

Les tarifs réglementés ne sont pas vendus que par EDF. Dans plus de 2 300 communes, c'est l'une des quelque cent **entreprises locales de distribution** (ELD) qui les vend : SICAE, régies, sociétés d'économie mixte. La [carte de l'Agence ORE](https://dataviz.agenceore.fr/distributeurs-energie-france/) indique le distributeur de chaque commune. Ce sont les héritières des distributeurs qui existaient avant la création d'EDF en 1946 et ont été maintenues à côté d'elle. Par exemple : [SICAE ELY](https://www.sicae-ely.fr/) (45 communes d'Eure-et-Loir et des Yvelines), Strasbourg Électricité Réseaux, GEG à Grenoble, SRD dans la Vienne, Gérédis dans les Deux-Sèvres.

Leurs prix du Tarif Bleu sont **les mêmes que ceux d'EDF**, puisqu'ils sont fixés par l'État : la grille de SICAE ELY au 1er août 2026 reprend au centime près les prix hors taxes de la CRE. Cette intégration convient donc aussi à leurs clients. L'appareil s'appelle « EDF » par commodité, c'est bien le tarif réglementé qui est suivi. Si votre entreprise locale gère aussi le réseau, c'est elle qui fixe vos heures creuses.

Les **offres de marché** des fournisseurs alternatifs (prix libres) ne sont pas couvertes.

### Limites

- **France métropolitaine continentale.** En Corse et outre-mer, les prix hors taxes sont les mêmes mais les prix TTC diffèrent.
- **Option EJP** : en extinction, sans source ouverte, non gérée.
- Les majorations ne sont pas incluses dans l'abonnement : absence de compteur Linky, absence de relève, autoproducteurs avec injection.
- Les prix TTC supposent la contribution d'acheminement (CTA) « de la majorité des clients » retenue par EDF et la CRE.

### Pourquoi une nouvelle intégration

[delphiki/hass-tarif-edf](https://github.com/delphiki/hass-tarif-edf) a longtemps rendu ce service. Elle prenait la dernière ligne du fichier plutôt que celle en vigueur, n'avait pas de source de secours, et n'est plus maintenue. Tarif électricité FR est écrite de zéro, sans reprendre son code.

### 💬 Communauté & support

Des questions, un bug à signaler ou juste envie d'en discuter ? Rejoignez le Discord, section *Home Assistant* :

[![Discord](https://img.shields.io/badge/Discord-Le--Syl21%20Tools-5865F2?logo=discord&logoColor=white)](https://discord.gg/T37DYHmt2j)

<a name="english"></a>
## <img src=".github/flags/gb.svg" height="14" alt="GB"> English

### What you get

For one pricing option and one subscribed power, the integration creates:

| Entity | Option | What | Example |
|---|---|---|---|
| `sensor.prix_kwh_actuel` | all | Price of the kWh incl. taxes, for the Energy dashboard | 0.1589 |
| `binary_sensor.heures_creuses` | all | On during off-peak hours; `next_change` gives the next switch when it can be calculated | On, until 06:00 |
| `sensor.periode_actuelle` | all | Period in force | `rouge_hp` |
| `sensor.abonnement_mensuel` | all | Monthly subscription incl. taxes | €15.86 |
| `sensor.prix_en_vigueur_depuis` · `sensor.source_des_prix` | all | Diagnostic | 2026-08-01, CRE |
| `sensor.prix_kwh_hp` · `sensor.prix_kwh_hc` | Heures Creuses | Price of each period | 0.2142 · 0.1589 |
| `sensor.prix_kwh_bleu_hc` · `sensor.prix_kwh_bleu_hp` · `sensor.prix_kwh_blanc_hc` · `sensor.prix_kwh_blanc_hp` · `sensor.prix_kwh_rouge_hc` · `sensor.prix_kwh_rouge_hp` | Tempo | The six Tempo prices | 0.7295 |
| `sensor.couleur_du_jour` · `sensor.couleur_de_demain` | Tempo | Tempo colour | Blue / White / Red |
| `sensor.jours_bleus_restants` · `sensor.jours_blancs_restants` · `sensor.jours_rouges_restants` | Tempo | Days left in the season | 281 / 43 / 22 |
| `sensor.cout_derniere_heure` · `sensor.cout_24_heures` · `sensor.cout_7_jours` · `sensor.cout_30_jours` | all | What electricity cost over the last hour, 24 hours, 7 and 30 sliding days, subscription included (see below) | €3.42 |
| `sensor.cout_du_jour` · `sensor.cout_de_la_veille` · `sensor.cout_de_l_avant_veille` | all | What the current day costs so far, and what the whole previous day and the one before cost, subscription included. With Tempo, the `colour` attribute is the colour of the day. A day runs from midnight to midnight, and **from 06:00 to 06:00 with Tempo**, like the colour and the prices | €1.35 · €4.12 |

The Base option has a single price: that is `sensor.prix_kwh_actuel`, with no extra per-period sensor.

The cost sensors take the cost the energy dashboard computes for your grid connection, as long as its price is `sensor.prix_kwh_actuel`, and add the subscription's share of the period (monthly × 12 / 365 per day; for the current day, the part already gone). They are recomputed every 5 minutes from the statistics the recorder keeps with no time limit, so the 30-day window works even if the history is only kept 10 days. Without an energy dashboard set up, they stay unknown. The `energy_cost` and `subscription_share` attributes give both parts separately.

The ids are French on every install, on purpose: this integration only ever follows the French regulated tariff, so an example copied from this page or from a forum works as it is.

Entity ids are **the same on every install**, whatever the language of Home Assistant, so the examples below work as they are; the labels shown in the interface are translated. The binary sensor is created for the Base option too, where it stays off, so an automation written for one contract works with the others.

The price changes on the minute: at your off-peak hours, and at 06:00 / 22:00 for Tempo. A Tempo day runs from 06:00 to 06:00 the next day: at 03:00 the previous day's colour still applies, and the integration accounts for it.

RTE publishes tomorrow's colour the day before around 11:00; until then the "Tempo colour tomorrow" sensor is unknown. RTE publishes nothing further ahead.

Example: the day before a red day, heat at full power during off-peak hours, until 06:00: trigger on the *Off-peak hours* binary sensor turning on, with the condition *Tempo colour tomorrow* = `rouge`; set the temperature back when it turns off. The French section above has the full YAML.

### Upgrading from 0.2

Up to 0.2 the id was built from the device name and the translated label, so it changed with the contract, the power and the language of Home Assistant.

| Before (0.2) | Since 1.0 |
|---|---|
| `sensor.tarif_bleu_tempo_9_kva_prix_actuel` | `sensor.prix_kwh_actuel` |
| `sensor.tarif_bleu_tempo_9_kva_prix_jour_rouge_heures_pleines` | `sensor.prix_kwh_rouge_hp` |
| `sensor.tarif_bleu_heures_creuses_6_kva_prix_heures_creuses` | `sensor.prix_kwh_hc` |
| `binary_sensor.tarif_bleu_heures_creuses_6_kva_heures_creuses` | `binary_sensor.heures_creuses` |

Entities are renamed on the first start, **keeping their history**. An id already taken by something else is left alone, and that entity keeps its old name. Automations, scripts and cards naming the old ids have to be updated by hand: Home Assistant does not follow them.

### The card

The integration adds its own card to the dashboard, nothing to install: *Edit dashboard* → *Add card* → *Electricity tariff*. It finds the entities of your contract by itself.

![The card: Base, Heures Creuses, Tempo](.github/card.png)

- **Base**: the price of the kWh.
- **Heures Creuses**: both prices, the current one highlighted, and when the next change comes.
- **Tempo**: today's and tomorrow's colours, the six prices (the current one in bold), the next change and the days left (`show_remaining: false` hides them).
- At the bottom, for every option: what the last two days cost and what today costs so far, in the colours of the days with Tempo. A click opens a graph of how it evolves: one point per day, at the height of what the day cost and in its colour, over 30 days, 90 days or a year. A dashed line gives the average cost of a day over the period, leaving out the current day. Past days count the subscription at its current price. These tiles appear once the energy dashboard has a cost for the meter (see the cost sensors).

### Installation

1. In HACS, search for *Tarif électricité FR* ([or open it straight in your HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Le-Syl21&repository=tarif_electricite_fr&category=integration)).
2. Install it, restart Home Assistant.
3. *Settings* → *Devices & services* → *Add integration* → *Tarif électricité FR*.
4. Pick the option, then the power (in kVA, on your bill). For Heures Creuses, the configured timetable remains the default: enter the off-peak hours from your bill (`22:00-06:00`, `1h/7h30 & 13h/14h30` or `HC (22H30-6H30)`). You can also follow a Boolean entity calculated from ZLinky (see below).

#### Follow a period calculated from ZLinky

The integration expects a Boolean entity: `on` means off-peak and `off` means peak. For Tempo, it does not calculate the colour; RTE remains the source. “Configured timetable” stays the default; select the calculated entity during setup or later under *Reconfigure* in the integration's “…” menu. The gear opens settings for the currently selected source. Your HP/HC hours remain saved and can be reused by switching back to timetable calculation.

Create the entities with Home Assistant's built-in Template helpers: *Settings* → *Devices & services* → *Helpers* → *Create helper* → *Template* → *Binary sensor*. Create one helper for each formula you need and manually select the LiXee device in the helper's *Device* field (this selector is available from Home Assistant 2025.3.0). `sensor.zlinky_ptec` and the PTEC values below are examples; replace them with your ZLinky entity ID and actual states.

For an HP/HC contract:

State:

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HC..', 'HCJB', 'HCJW', 'HCJR'] }}
```

Availability:

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HC..', 'HP..', 'HCJB', 'HPJB', 'HCJW', 'HPJW', 'HCJR', 'HPJR'] }}
```

For Tempo (`HCJB`/`HCJW`/`HCJR` mean off-peak; their `HP` variants mean peak):

State:

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HCJB', 'HCJW', 'HCJR'] }}
```

Availability:

```jinja
{% set ptec = states('sensor.zlinky_ptec') | upper %}
{{ ptec in ['HCJB', 'HPJB', 'HCJW', 'HPJW', 'HCJR', 'HPJR'] }}
```

Paste the first formula into the helper's *State* field and the second into *Availability*. For Tempo, create a separate helper with the two Tempo formulas. If your ZLinky exposes LTARF instead of PTEC, replace examples such as `HC..`, `HP..` and `HCJB` with the exact labels shown by your entity (they depend on the supplier). An unexpected value then makes the helper unavailable instead of incorrectly treating it as peak. Select the binary helper in *Configure*. See the [LiXee ZLinky documentation](https://github.com/fairecasoimeme/Zlinky_TIC#subscription-optarif-values) and Home Assistant's [Template helper documentation](https://www.home-assistant.io/integrations/template/).

The subscription does not show in the energy dashboard's cost: Home Assistant cannot add a fixed cost there yet. The integration's cost sensors include it (`subscription_share` attribute).

### Where the prices come from

No account or key is needed.

1. **The CRE** (the French energy regulator) publishes the history of regulated prices as [open data](https://www.cre.fr/documents/open-data/historique-des-tarifs-reglementes-de-vente-delectricite-pour-les-consommateurs-residentiels.html). The integration uses the row in force *on the current date*: a price change on 1 February or 1 August applies that day, not before.
2. **EDF's price grid** ([PDF](https://particulier.edf.fr/content/dam/2-Actifs/Documents/Offres/Grille_prix_Tarif_Bleu.pdf)) takes over when the CRE has not published a new price yet, and for Base 18 to 36 kVA, which the CRE does not publish. It also gives the monthly subscription as EDF bills it. If EDF changes the layout of its grid, the integration ignores it rather than read wrong prices.
3. **The last known prices** are kept: if both sources are unreachable, nothing turns "unavailable".

Tempo colours: **RTE**'s public API, with [api-couleur-tempo.fr](https://www.api-couleur-tempo.fr) as fallback.

### Who decides what

- **The prices** of Tarif Bleu, Tempo included, are proposed by the CRE and set by the government. They are the same everywhere in mainland France.
- **The colour of each Tempo day** is chosen by RTE, the transmission system operator, around 11:00 the day before, within 43 white and 22 red days per season (1 September to 31 August).
- **Your off-peak hours** (Heures Creuses option) are set meter by meter by your distribution system operator, Enedis or your local company, under rules set by the CRE. They are on your bill and may change. Use the configured timetable or follow a Boolean Template helper calculated from ZLinky. With the Enedis reform rolled out from December 2026 to October 2027, many contracts have different off-peak hours in summer (1 April to 31 October) and in winter: enter the winter ones in the first field and the summer ones in the second, and the integration switches by itself each season. Your supplier tells you a month before the change: enter the date and the new hours right away, and the integration switches on that day. Tempo off-peak hours are the same for everyone: 22:00 - 06:00.

### Not an EDF customer?

EDF is not the only seller of regulated prices. In more than 2,300 towns, one of about a hundred **local distribution companies** (ELD) sells them: SICAE, municipal utilities, semi-public companies. [Agence ORE's map](https://dataviz.agenceore.fr/distributeurs-energie-france/) shows the distributor of each town. They descend from the distributors that existed before EDF was created in 1946 and were kept alongside it. For example: [SICAE ELY](https://www.sicae-ely.fr/) (45 towns in Eure-et-Loir and Yvelines), Strasbourg Électricité Réseaux, GEG in Grenoble, SRD in Vienne, Gérédis in Deux-Sèvres.

Their Tarif Bleu prices are **the same as EDF's**, since the government sets them: SICAE ELY's grid of 1 August 2026 matches the CRE's pre-tax prices to the cent. This integration therefore suits their customers too; the device is named "EDF" for convenience, what it follows is the regulated tariff. If your local company also runs the network, it sets your off-peak hours.

**Market offers** from alternative suppliers (free prices) are not covered.

### Limits

- **Mainland France.** In Corsica and overseas, pre-tax prices are the same but prices including taxes differ.
- **EJP option**: being phased out, no open source, not supported.
- Surcharges are not included in the subscription: no Linky meter, no meter reading, self-producers with grid injection.
- Prices including taxes assume the transmission contribution (CTA) "of most customers" used by EDF and the CRE.

### Why a new integration

[delphiki/hass-tarif-edf](https://github.com/delphiki/hass-tarif-edf) did this job for a long time. It took the last row of the file rather than the one in force, had no fallback source, and is no longer maintained. Tarif électricité FR is written from scratch and reuses none of its code.

### 💬 Community & support

Questions, bug reports, or just want to chat? Join the Discord, *Home Assistant* section:

[![Discord](https://img.shields.io/badge/Discord-Le--Syl21%20Tools-5865F2?logo=discord&logoColor=white)](https://discord.gg/T37DYHmt2j)

## Development / Développement

### Local Home Assistant / Home Assistant local (Linux)

The Linux container mounts this checkout directly, so Home Assistant loads the integration under development without HACS. Install Podman (default) or Docker, then run from the repository root:

```sh
bash linux-test/run_dev_container.sh
```

Open <http://localhost:9124> and finish Home Assistant's first-run setup. **Tarif électricité FR** is preconfigured as Base, 6 kVA; no Add integration step is needed. Other integrations offered during onboarding, including Google Translate, are left as configured by Home Assistant. Tarif's YAML settings are in `linux-test/config/configuration.yaml` (ignored by Git), where you can change the demo option and power. Restart Home Assistant after Python code changes; the checkout is mounted, so the image does not need rebuilding. See [`linux-test/CONTRIBUTING-fr.md`](linux-test/CONTRIBUTING-fr.md) for Docker and port options.

Le conteneur Linux monte directement ce checkout : Home Assistant charge l'intégration en cours de développement sans HACS. Installez Podman (par défaut) ou Docker, puis lancez la commande ci-dessus depuis la racine du dépôt. Ouvrez <http://localhost:9124> et terminez le premier démarrage ; **Tarif électricité FR** est préconfigurée en Base, 6 kVA, sans étape d'ajout dans l'interface. Les autres intégrations proposées par l'assistant, dont Google Translate, restent telles que configurées par Home Assistant. Ses réglages YAML se trouvent dans `linux-test/config/configuration.yaml` (ignoré par Git). Après une modification Python, redémarrez Home Assistant ; l'image n'a pas besoin d'être reconstruite.

### Pytest in a Linux container / Pytest dans un conteneur Linux

Run the tests in a temporary container (the Home Assistant container can remain running):

```sh
bash linux-test/run_tests.sh
bash linux-test/run_tests.sh tests/test_integration.py -k boolean_entity
```

Lancez pytest dans un conteneur temporaire (l'instance Home Assistant peut rester démarrée) :

```sh
bash linux-test/run_tests.sh
```

Home Assistant and pytest share one image built from `linux-test/requirements_dev.txt` (which includes `requirements_test.txt`). They run as separate containers, so pytest can run while the HA instance remains up; pytest uses its in-process HA test harness, not the running server. Local virtual-environment alternative / Alternative dans un environnement virtuel local :

```sh
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

## License / Licence

MIT. See [LICENSE](LICENSE).
