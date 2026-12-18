# Détection de feux de forêt — étude de cas de Landiras

**Projet pédagogique en Python** autour de l'incendie de Landiras, en Gironde, en 2022. Il explore deux questions : un modèle peut-il repérer le feu et la fumée dans des images, et comment représenter l'évolution d'un incendie à partir de cartes publiques ?

> **À retenir :** ce projet démontre un pipeline et ses limites. Ce n'est ni un système d'alerte ni un outil de prévision opérationnelle.

## 1. Le problème et l'objectif

La détection visuelle et le suivi géographique reposent sur des données différentes. Le projet les réunit dans une même démarche : entraîner un détecteur feu/fumée, comparer les contours cartographiés de Landiras et illustrer des scénarios d'évolution.

## 2. Les données et la méthode

- **Images :** un échantillon du jeu D-Fire, séparé en entraînement, validation et test.
- **Cartes :** produits Copernicus EMSR592 sur les surfaces brûlées à Landiras.
- **Météo :** données historiques ERA5 utilisées comme contexte, pas comme entrée du calcul géométrique.

Le pipeline suit trois étapes :

1. Préparer les données et les contours de référence.
2. Entraîner et évaluer le détecteur YOLO11n.
3. Cartographier la progression observée et construire des scénarios exploratoires à +1 h, +3 h et +6 h.

## 3. Résultats de détection

Le premier modèle YOLO11n a été entraîné pendant cinq époques à 416 pixels, puis évalué sur **320 images équilibrées** du split test officiel D-Fire.

| Résultat global | Score |
|---|---:|
| Précision | 40,7 % |
| Rappel | 40,0 % |
| mAP50 | 34,7 % |
| mAP50–95 | 15,5 % |

| Classe | Précision | Rappel | mAP50 | mAP50–95 |
|---|---:|---:|---:|---:|
| Fumée | 42,4 % | 26,3 % | 24,6 % | 11,5 % |
| Feu | 39,1 % | 53,8 % | 44,8 % | 19,6 % |

## 4. Les exemples visuels

Les deux images ci-dessous illustrent les types de scènes disponibles. Elles sont extraites de vidéos sous licence CC BY-SA 4.0 et **ne montrent pas Landiras**.

| Incendie actif | Forêt après incendie |
|---|---|
| ![Incendie actif près de Monserrate](docs/images/incendie-actif.jpg) | ![Forêt après incendie dans le Pilat](docs/images/foret-apres-incendie.jpg) |
| Extrait à 8 s de [Wildfire Near Monserrate](https://commons.wikimedia.org/wiki/File:Wildfire_Near_Monserrate.ogv), Peter Angritt (Mrtony77), **CC BY-SA 4.0**. | Extrait à 5 s de [Cimiers brûlés depuis le Pilat](https://commons.wikimedia.org/wiki/File:Cimiers_brules_depuis_Pilat.webm), JohnNewton8, **CC BY-SA 4.0**. |

Voici une inférence du modèle sur une image de la vidéo de Monserrate : il repère la fumée, mais manque les flammes visibles.

![Prédiction du modèle : fumée détectée, feu manqué](docs/images/detection-exemple-video.jpg)

À 12,5 s, le score « smoke » est de **0,28** (seuil 0,25). La boîte de détection est trop large. C'est une démonstration sur une vidéo externe, **pas** un résultat de l'évaluation D-Fire. Capture annotée à partir de la vidéo de Peter Angritt (Mrtony77) ; adaptation partagée sous **CC BY-SA 4.0**.

## 5. Progression cartographiée et scénarios

Les surfaces cartographiées par Copernicus passent d'environ **5 788 ha** le 16 juillet à **6 721 ha** le 17 juillet, puis **8 098 ha** le 18 juillet 2022.

| Progression observée | Scénarios exploratoires |
|---|---|
| ![Contours Copernicus et progression des surfaces brûlées à Landiras](docs/images/landiras-progression.png) | ![Dernier contour observé et scénarios à plus 1, 3 et 6 heures](docs/images/landiras-scenarios.png) |
| Produits Copernicus EMSR592. Crédit : **Copernicus Emergency Management Service (© European Union)**. | Extrapolation heuristique de la dernière progression cartographiée. |

Les aires projetées sont d'environ **8 154 ha à +1 h**, **8 266 ha à +3 h** et **8 435 ha à +6 h**. Elles proviennent d'une extrapolation linéaire suivie d'un tampon isotrope ; la météo ne modifie pas la géométrie.

## 6. Limites et conclusion

- Le test est petit et équilibré ; les scores ne représentent pas la performance en conditions réelles. Le rappel de la fumée est faible.
- Sur l'exemple vidéo, le modèle manque le feu et localise mal la fumée.
- Les cartes Copernicus sont espacées d'environ une journée : elles ne permettent pas de valider des scénarios horaires.
- Les scénarios n'intègrent ni le vent, ni la pente, ni les combustibles. Ils ne sont pas des prévisions validées.

**Conclusion :** le pipeline permet d'expérimenter la détection et la cartographie, mais il faudrait des données mieux adaptées et des observations plus fréquentes pour tirer des conclusions fiables.

## 7. Explorer le dépôt

- [`scripts/`](./scripts/) : préparation des données, entraînement, évaluation et cartographie.
- [`tests/`](./tests/) : tests des scénarios et de l'alignement temporel.
- [`docs/images/`](./docs/images/) : figures et illustrations affichées dans cette présentation.
- [`data/README.md`](./data/README.md) : sources, licences, résultats détaillés et précautions d'interprétation.
- [`fire_detection_yolo.ipynb`](./fire_detection_yolo.ipynb) : notebook de détection YOLO.
- [`05_era5_and_integration.ipynb`](./05_era5_and_integration.ipynb) : notebook de contexte météo et d'intégration.

<details>
<summary>Reproduire le pipeline</summary>

Depuis la racine du dépôt, avec Python installé :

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

Le téléchargement nécessite une connexion Internet. Les données, poids du modèle et sorties générées sont conservés localement et ignorés par Git.

</details>
