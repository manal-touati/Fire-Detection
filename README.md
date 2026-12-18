# Détection de feux de forêt — étude de cas de Landiras

**Projet pédagogique en Python** qui explore deux étapes complémentaires : détecter le feu et la fumée dans des images, puis représenter l'évolution d'un incendie à partir de données géographiques publiques. Le cas d'étude est l'incendie de Landiras, en Gironde, en 2022.

## Présentation en bref

Le projet assemble des données d'images, des cartes de surfaces brûlées Copernicus et de la météo historique. Un détecteur YOLO11n a été entraîné sur un échantillon de D-Fire. En parallèle, des scripts produisent une référence géographique de Landiras et des scénarios exploratoires de surface brûlée. L'objectif est de montrer un pipeline reproductible et d'en discuter les limites, pas de fournir un outil d'alerte.

## Démarche et résultats

1. **Préparer les données** : constituer un échantillon D-Fire et récupérer les données cartographiques Copernicus et météo.
2. **Détecter** : entraîner et évaluer YOLO11n sur des images de test séparées de l'entraînement.
3. **Cartographier** : comparer les contours disponibles et illustrer des scénarios d'évolution à +1 h, +3 h et +6 h.

Sur 320 images équilibrées du jeu de test D-Fire, le premier modèle obtient **40,7 % de précision**, **40,0 % de rappel**, **34,7 % de mAP50** et **15,5 % de mAP50–95**. Le rappel est de **26,3 % pour la fumée** et de **53,8 % pour le feu**.

| Classe | Précision | Rappel | mAP50 | mAP50–95 |
|---|---:|---:|---:|---:|
| Fumée | 42,4 % | 26,3 % | 24,6 % | 11,5 % |
| Feu | 39,1 % | 53,8 % | 44,8 % | 19,6 % |

Ces résultats sont préliminaires : l'échantillon est petit et équilibré, les images ne sont pas géolocalisées sur Landiras, et le modèle n'a été entraîné que cinq époques. Les contours Copernicus sont espacés d'environ une journée. Les scénarios de propagation extrapolent cette progression et appliquent un tampon isotrope ; ils ne sont **ni validés aux horizons horaires, ni des prévisions opérationnelles**. La météo est fournie comme contexte et ne pilote pas la géométrie des scénarios.

## Illustrations et résultats visuels

| Incendie actif | Forêt après incendie |
|---|---|
| ![Incendie actif près de Monserrate](docs/images/incendie-actif.jpg) | ![Forêt après incendie dans le Pilat](docs/images/foret-apres-incendie.jpg) |
| Extrait à 8 s de [Wildfire Near Monserrate](https://commons.wikimedia.org/wiki/File:Wildfire_Near_Monserrate.ogv), Peter Angritt (Mrtony77), **CC BY-SA 4.0**. | Extrait à 5 s de [Cimiers brûlés depuis le Pilat](https://commons.wikimedia.org/wiki/File:Cimiers_brules_depuis_Pilat.webm), JohnNewton8, **CC BY-SA 4.0**. |

| Exemple de détection du modèle |
|---|
| ![Prédiction du modèle sur une image vidéo : fumée détectée, feu manqué](docs/images/detection-exemple-video.jpg) |
| Sur l'image à 12,5 s de [Wildfire Near Monserrate](https://commons.wikimedia.org/wiki/File:Wildfire_Near_Monserrate.ogv), le modèle détecte « smoke » avec un score de 0,28 (seuil 0,25), mais ne détecte pas les flammes visibles. La boîte fumée est trop large : c'est un exemple des limites du détecteur, pas un résultat de test. Capture annotée à partir d'une vidéo de Peter Angritt (Mrtony77) ; adaptation partagée sous **CC BY-SA 4.0**. |

| Progression cartographiée | Scénarios exploratoires |
|---|---|
| ![Contours Copernicus et progression des surfaces brûlées à Landiras](docs/images/landiras-progression.png) | ![Comparaison du dernier contour observé avec les scénarios à plus 1, 3 et 6 heures](docs/images/landiras-scenarios.png) |
| Surfaces estimées à partir des livraisons Copernicus EMSR592 du 16 au 18 juillet 2022. Crédit : **Copernicus Emergency Management Service (© European Union)**. | Extrapolation heuristique du dernier accroissement cartographié ; illustration pédagogique, pas une prévision validée. |

Les images de vidéos sont des illustrations sous licence CC BY-SA 4.0, et non des images de l'incendie de Landiras. L'exemple d'inférence sur vidéo est distinct de l'évaluation chiffrée sur D-Fire. Les cartes montrent séparément les données observées et les scénarios exploratoires.

Les sources, licences, métriques détaillées et limites sont décrites dans [`data/README.md`](./data/README.md).

## Lancer le pipeline

Avec Python installé, depuis la racine du dépôt :

```powershell
python -m pip install -r requirements-data.txt
python scripts/download_landiras_inputs.py
python scripts/prepare_dfire.py
python scripts/build_landiras_reference.py
python scripts/plot_landiras_progression.py
python scripts/build_landiras_scenarios.py
python -m pip install -r requirements-model.txt
python scripts/train_detector.py --epochs 5 --imgsz 416
python -m unittest discover -s tests -v
```

Le téléchargement des données nécessite une connexion Internet. L'entraînement peut tourner sur CPU ou utiliser un GPU compatible. Les données téléchargées, les poids du modèle et les sorties générées sont conservés localement et ignorés par Git ; les résultats chiffrés du premier essai sont rapportés ci-dessus et détaillés dans [`data/README.md`](./data/README.md).

## Repères dans le dépôt

- [`scripts/`](./scripts/) : téléchargement, préparation, entraînement, évaluation et cartographie.
- [`tests/`](./tests/) : tests ciblés sur les scénarios et l'alignement temporel.
- [`docs/images/`](./docs/images/) : images d'illustration et figures présentées ci-dessus.
- [`data/README.md`](./data/README.md) : provenance, licences, résultats détaillés et précautions d'interprétation.
- [`fire_detection_yolo.ipynb`](./fire_detection_yolo.ipynb) : notebook d'entraînement YOLO de référence.
- [`05_era5_and_integration.ipynb`](./05_era5_and_integration.ipynb) : notebook de contexte météo et d'intégration.
- [`Wildfire_Near_Monserrate.ogv`](./Wildfire_Near_Monserrate.ogv) et [`Cimiers_brules_depuis_Pilat.webm`](./Cimiers_brules_depuis_Pilat.webm) : vidéos d'illustration ; sources et crédits dans [`data/README.md`](./data/README.md).
