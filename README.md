# Détection et estimation de propagation des feux de forêt

Projet pédagogique en Python qui relie la détection visuelle du feu et de la fumée à une estimation des zones susceptibles d'être affectées. Le cas d'étude proposé est l'incendie de Landiras, en Gironde, en 2022.

> **Limite importante :** les sources publiques repérées ne fournissent pas, à ce stade, des contours de feu vérifiés toutes les 1, 3 et 6 heures. La propagation sera donc présentée comme un scénario exploratoire tant que des observations assez fréquentes n'auront pas été trouvées. Ce projet n'est ni un système d'alerte ni une prévision opérationnelle.

## Objectifs

1. Détecter feu et fumée dans des images et conserver classe, boîte, score, heure et origine de l'image.
2. Associer une observation à son contexte météo, végétation et terrain sans confondre emplacement de la caméra et position estimée du feu.
3. Produire des scénarios pour les horizons de 1, 3 et 6 heures, en documentant les hypothèses et l'incertitude.
4. Évaluer les résultats sur des données séparées de l'entraînement et rapporter les faux positifs, les omissions et les limites.

## Parcours des notebooks existants

À exécuter dans cet ordre, en choisissant **un seul** parcours de détection :

1. [`fire_detection_yolo.ipynb`](./fire_detection_yolo.ipynb) pour entraîner un détecteur YOLO avec D-Fire.
   [`Forest_Fire_Detection_YOLO11_using_roboflow.ipynb`](./Forest_Fire_Detection_YOLO11_using_roboflow.ipynb) est une alternative qui utilise Roboflow et peut demander une clé d'accès. Ne pas mélanger les jeux de données ou les classes sans les harmoniser.
2. [`05_era5_and_integration.ipynb`](./05_era5_and_integration.ipynb) pour le contexte météo et le rapport caméra-météo. Remplacer le lieu, la date et l'heure d'exemple par ceux du cas d'étude.
3. [`Roadside_Wildfire_Computer_Vision_YOLO_SAM3_4h_Colab.ipynb`](./Roadside_Wildfire_Computer_Vision_YOLO_SAM3_4h_Colab.ipynb) pour examiner le flux géospatial intégré. Son champ de propagation est une simulation pédagogique, pas un modèle probabiliste entraîné sur des historiques de périmètres.

Le notebook [`05_era5_and_integration_.ipynb`](./05_era5_and_integration_.ipynb) est une variante avec des cellules supplémentaires de démonstration ; utiliser de préférence la version sans underscore. La super-résolution ([`04_Super_Resolution_Wildfire_Monitoring_Didactic.ipynb`](./04_Super_Resolution_Wildfire_Monitoring_Didactic.ipynb)) et la végétation/LiDAR ([`vegetation_detection_sylva.ipynb`](./vegetation_detection_sylva.ipynb)) sont des extensions facultatives.

## Préparer les premières données

Avec Python et les dépendances de préparation installés :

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

Le téléchargement Copernicus/ERA5 vérifie les empreintes des archives cartographiques et la structure de la série météo. Le script D-Fire crée un échantillon YOLO local, avec validation tirée du split d'entraînement et test tiré du split officiel séparé. Il équilibre les quatre catégories d'images (aucun objet, fumée, feu, feu et fumée) : les métriques du petit échantillon ne représentent donc pas la fréquence réelle des classes. Le script de référence fusionne les polygones de surface brûlée Copernicus et écrit un GeoJSON et un CSV dans `data/processed/`. Les données brutes et les sorties locales sont ignorées par Git.

Le script d'entraînement utilise YOLO11n ; il détecte automatiquement le GPU, sinon tourne sur CPU. Les résultats et métriques du split test sont enregistrés sous `runs/fire_detection/`. Cette petite expérience vérifie le pipeline, elle ne constitue pas un modèle opérationnel. La première exécution, lancée avant la correction du chemin de sortie, se trouve sous `runs/detect/runs/fire_detection/landiras-dfire/`.

Résultat de cette première exécution : précision 40,7 %, rappel 40,0 %, mAP50 34,7 % et mAP50–95 15,5 % sur 320 images équilibrées du split test officiel D-Fire. Le rappel de la classe fumée est particulièrement faible (26,3 %). Ces scores préliminaires ne décrivent pas la performance en conditions réelles ; voir [`data/README.md`](./data/README.md) pour le détail.
Pour réévaluer le checkpoint de cette première expérience sans réentraîner : `python scripts/train_detector.py --eval-checkpoint runs/detect/runs/fire_detection/landiras-dfire/weights/best.pt --imgsz 416`.

Le script `scripts/build_landiras_scenarios.py` produit des contours à +1 h, +3 h et +6 h en extrapolant linéairement le dernier changement d'aire cartographiée, puis en appliquant un tampon isotrope. Il joint la météo comme contexte mais ne l'utilise pas dans la géométrie : ce démonstrateur n'est pas une prévision, et les intervalles quotidiens ne permettent pas de le valider aux horizons demandés.

## Sources de données envisagées

| Source | Usage prévu | Couverture et résolution | Licence / précautions |
|---|---|---|---|
| [D-Fire](https://github.com/gaia-solutions-on-demand/DFireDataset) | Entraînement initial de la détection feu/fumée ; annotations YOLO et divisions de données fournies. | Plus de 21 000 images ; pas de géolocalisation ni d'horodatage uniforme documenté pour relier chaque image à Landiras. | Le dépôt publie une licence CC0 pour sa collection, mais précise que des images proviennent de tiers et restent soumises aux conditions de leurs sources. Vérifier les fichiers utilisés et citer les fournisseurs. |
| [Copernicus EMSR592 — Gironde/Landes, juillet 2022](https://data.jrc.ec.europa.eu/dataset/1b5c13aa-fe09-46aa-8627-1bc381b0b187) | Cartes de première estimation, délimitations et produits vectoriels géoréférencés pour le cas d'étude. | Événement commencé le 12 juillet 2022 ; plusieurs produits cartographiques, mais pas une série garantie à 1, 3 et 6 heures. | Réutilisation des contenus UE généralement sous CC BY 4.0 sauf avis contraire ; relever la licence et l'attribution de chaque produit téléchargé. |
| [Copernicus EMSR619 — Gironde/Landes, août 2022](https://data.jrc.ec.europa.eu/dataset/cc42ee0d-6cd5-4d84-afa0-debe2d69f8cd) | Complément éventuel pour documenter la reprise de l'incendie. | Produits de délimitation datés autour du 10 août 2022 ; fréquence trop faible pour valider seule des prévisions horaires. | Même précaution de licence et d'attribution que pour EMSR592. |
| [Contour de Landiras sur PIGMA](https://www.pigma.org/geonetwork/BORDEAUX_METROPOLE_DIR_INFO_GEO/api/records/c7097a06-6d31-4f8c-801a-717116dfec44) | Contour final à comparer visuellement aux produits Copernicus. | Périmètre final annoncé à 12 552 ha, détecté à partir d'images SPOT ; ce n'est pas une chronologie de progression. | Les restrictions d'accès indiquent « autres restrictions » ; ne pas redistribuer avant d'avoir confirmé les conditions applicables. |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) | Détections satellitaires de points chauds et repères temporels complémentaires. | Détections MODIS/VIIRS aux passages des satellites ; ce ne sont ni des contours continus ni une vérité terrain horaire. | Conserver les métadonnées et les limites du produit utilisé ; distinguer détection de point chaud et périmètre brûlé. |
| [ERA5 horaire, Copernicus Climate Data Store](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries?tab=download) | Température, humidité, précipitations et vent historiques autour de l'événement. | Réanalyse horaire, maille globale d'environ 0,25° ; trop grossière pour représenter précisément les conditions locales d'une caméra ou d'un front. | Licence CC BY selon la fiche du jeu de données ; respecter l'attribution et documenter la maille. L'API du CDS peut nécessiter un compte. |
| [Wildfire Near Monserrate](https://commons.wikimedia.org/wiki/File:Wildfire_Near_Monserrate.ogv) | Clip candidat pour tester le traitement de vidéo feu/fumée. | 54 s, 1 280 × 720, Colombie, 2015 ; pas géolocalisé sur le cas de Landiras et sans annotations. Téléchargé à la racine sous `Wildfire_Near_Monserrate.ogv`. | CC BY-SA 4.0 ; auteur Peter Angritt (Mrtony77), attribution et partage à l'identique des adaptations. |

Pour les médias de Commons, la licence est propre à chaque fichier. Pour les vidéos de surveillance D-Fire, contrôler les droits de la source originale avant de les inclure ou de les redistribuer.

## Protocole d'évaluation

### Détection

- Conserver les splits fournis par D-Fire et ne pas entraîner sur le split de test.
- Rapporter précision, rappel, mAP50 et mAP50–95, ainsi que des exemples de faux positifs et de feux/fumées manqués.
- Consigner le nom et la version du modèle, la classe, le score, l'image source et son horodatage quand il est connu.
- Ne pas interpréter le score de confiance YOLO comme une probabilité calibrée.

### Propagation

- Définir les cellules spatiales, les variables disponibles à l'instant initial et les cibles observées à +1 h, +3 h et +6 h.
- Séparer les incendies d'entraînement et d'évaluation par événement, pas par cellule tirée au hasard.
- Tant que les contours historiques assez fréquents manquent, présenter les sorties comme un **scénario heuristique**, comparer seulement les dates réellement observées et ne pas publier de probabilités de propagation validées.
- Garder séparés la détection, la géolocalisation estimée, le périmètre de référence et le champ simulé.

## État actuel et travaux restants

Les trois archives vectorielles Landiras de Copernicus EMSR592, une série météo horaire, un échantillon local de 1 320 images D-Fire et les sorties géospatiales sont disponibles sous `data/` ; leur inventaire, leurs empreintes et leurs limites sont dans [`data/README.md`](./data/README.md). Un premier modèle YOLO11n a été entraîné cinq époques sur CPU et évalué sur le sous-ensemble de test ; ses poids, graphiques et métriques restent en local sous `runs/` (ignoré par Git). Les deux vidéos Commons sont à la racine du projet ; OpenCV a ouvert chaque fichier et décodé une première image. Les notebooks ne sont pas tous exécutés de bout en bout.

1. Examiner les prédictions et erreurs du détecteur sur des images variées ; améliorer l'évaluation avant toute conclusion sur sa qualité.
2. Remplacer ou calibrer le scénario isotrope à partir de contours plus fréquents, de plusieurs incendies indépendants et de paramètres de végétation/topographie documentés.
3. Chercher des observations permettant une évaluation indépendante aux horizons de +1 h, +3 h et +6 h ; les produits actuellement disponibles ne suffisent pas.
4. Exécuter les notebooks de bout en bout et vérifier les faux positifs et omissions du détecteur.

Ne pas ajouter au dépôt des clés API, des données volumineuses ou des médias dont les droits ne sont pas établis. Conserver les fichiers de données hors Git et documenter leur emplacement et leur empreinte si nécessaire.
