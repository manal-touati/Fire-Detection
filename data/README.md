# Données du projet

Les données téléchargées restent dans `data/raw/` et les transformations locales dans `data/processed/`. Ces dossiers sont ignorés par Git afin de ne pas publier de jeux de données ou de fichiers volumineux par accident.

## Produits Copernicus EMSR592

Les archives vectorielles sont téléchargeables depuis l'activation officielle [EMSR592](https://mapping.emergency.copernicus.eu/activations/EMSR592/). Pour l'aire AOI01 (Landiras), les produits disponibles comprennent :

| Produit | Livraison UTC | Fichier |
|---|---:|---|
| Première estimation (FEP) | 2022-07-16 19:23 | `EMSR592_AOI01_FEP_PRODUCT_r1_RTP01_v1_vector.zip` |
| Délimitation initiale | 2022-07-17 17:37 | `EMSR592_AOI01_DEL_PRODUCT_r1_RTP01_v1_vector.zip` |
| Suivi de délimitation 01 | 2022-07-18 18:11 | `EMSR592_AOI01_DEL_MONIT01_r1_RTP01_v1_vector.zip` |

Les trois archives ont été téléchargées et inspectées. Les couches `observedEventA` contiennent les polygones de surface brûlée en EPSG:4326. Les aires ci-dessous sont calculées après reprojection des géométries en EPSG:2154 ; elles concordent avec la somme de l'attribut `area`.

| Produit | Livraison UTC | Polygones brûlés | Aire géométrique approximative |
|---|---:|---:|---:|
| Première estimation (FEP) | 2022-07-16 19:23:29 | 1 | 5 788 ha |
| Délimitation initiale | 2022-07-17 17:37:44 | 9 | 6 721 ha |
| Suivi de délimitation 01 | 2022-07-18 18:11:58 | 12 | 8 098 ha |

Les dates de livraison sont celles des produits de cartographie, pas nécessairement les heures exactes auxquelles chaque pixel a brûlé. Les écarts sont d'environ 22 h puis 24 h 34 ; ils ne permettent pas de construire des labels fiables à +1 h, +3 h et +6 h. Les fichiers doivent être inspectés pour confirmer leurs attributs et leur interprétation avant tout usage analytique.

Deux polygones source ont une auto-intersection. Le script de préparation les répare avec `shapely.make_valid` avant de calculer les aires ; les géométries réparées sont conservées dans la sortie dérivée, pas réécrites dans les archives brutes.

Commande reproductible : `python scripts/build_landiras_reference.py`. Elle écrit `data/processed/landiras_progression.geojson` et `data/processed/landiras_progression_summary.csv`.
La figure de contrôle `data/processed/landiras_progression.png` est générée avec `python scripts/plot_landiras_progression.py`.

Empreintes SHA-256 des archives téléchargées :

| Fichier | SHA-256 |
|---|---|
| `EMSR592_AOI01_FEP_PRODUCT_r1_RTP01_v1_vector.zip` | `A1046EE949CD73F00298A364A1513738681937B8A70DFB7619777DB91A3CD78C` |
| `EMSR592_AOI01_DEL_PRODUCT_r1_RTP01_v1_vector.zip` | `8891A611DEE603A431B67E82AB86DC6FCD53432E0C3342F359A269CCB48537A2` |
| `EMSR592_AOI01_DEL_MONIT01_r1_RTP01_v1_vector.zip` | `1CDD9FB55163744906CE3E338A5D7C50C164D32AF8D2D13FBE0FA68DDA47A749` |

Crédit à conserver : **Copernicus Emergency Management Service (© European Union)**, avec lien vers l'activation et indication des adaptations. Vérifier les mentions de chaque produit ; la politique générale de réutilisation de l'UE est CC BY 4.0 sauf indication contraire.

## Météo horaire

Fichier local : `data/raw/weather/landiras_era5_hourly_20220716_18_utc.json`.

- Source : [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), modèle ERA5.
- Point demandé : latitude 44.526, longitude -0.507 (centre approximatif de l'emprise Landiras), en WGS 84. La grille ERA5 retournée par l'API est à 44.5, -0.5 (altitude indiquée : 69 m).
- Période : du 16 au 18 juillet 2022, 72 valeurs horaires avec horodatages Unix en UTC ; convertir en heure locale avec le fuseau IANA `Europe/Paris`.
- Variables : température à 2 m, humidité relative à 2 m, vitesse et direction du vent à 10 m, précipitations.
- Licence de l'API : CC BY 4.0 ; créditer Open-Meteo et ERA5/Copernicus.
- SHA-256 : `3299B39918CECBD4726C4AF771E09CF7FC6440E65D75D89DA3B3F5643B97EFF7`.

Cette série est un contexte régional et ne remplace pas des mesures de station près du front de feu. L'API encode par défaut les temps ISO avec un décalage UTC fixe et ignore les changements d'heure d'été sur la période ; le téléchargement utilise donc `timeformat=unixtime`, puis convertit les époques UTC avec `Europe/Paris` pour les aligner sur les livraisons Copernicus en UTC.

## Vidéos repérées

- [Wildfire Near Monserrate](https://commons.wikimedia.org/wiki/File:Wildfire_Near_Monserrate.ogv) : vidéo de 54 s montrant un incendie actif près de Monserrate, en Colombie (31 octobre 2015), 1 280 × 720, 6,08 MB. Licence **CC BY-SA 4.0** ; auteur Peter Angritt (Mrtony77). Le fichier `Wildfire_Near_Monserrate.ogv` est téléchargé à la racine du projet (6 378 494 octets, SHA-256 `73C6D39E6A648343C215A5D3C5C4789C0D439BF868A8320E3C8E00B50BA1DDF2`). OpenCV 4.13.0 a ouvert le fichier et décodé une première image (25 images/s, 1 344 images annoncées). Le clip n'est pas géolocalisé sur Landiras et n'a pas d'annotations de boîtes.
- [Cimiers brûlés depuis le Pilat](https://commons.wikimedia.org/wiki/File:Cimiers_brules_depuis_Pilat.webm) : forêt après l'incendie, pas de flammes ; CC BY-SA 4.0, auteur JohnNewton8. Le fichier `Cimiers_brules_depuis_Pilat.webm` est téléchargé à la racine du projet (2 457 728 octets, SHA-256 `8E96B6035725B5E23BE7FB438B2F9123519D5E203728AF58139A17C74923BA65`). OpenCV 4.13.0 a ouvert le fichier et décodé une première image (30 images/s, 293 images annoncées).

Les deux vidéos sont présentes à la racine du projet. Lors de leur réutilisation, conserver l'attribution, le lien de licence et le partage à l'identique des adaptations CC BY-SA.

## D-Fire

Le notebook [`fire_detection_yolo.ipynb`](../fire_detection_yolo.ipynb) télécharge un sous-ensemble Parquet du miroir Hugging Face [badsaarow/d-fire](https://huggingface.co/datasets/badsaarow/d-fire), issu du jeu [D-Fire](https://github.com/gaia-solutions-on-demand/DFireDataset). Consulter la licence du dépôt et les conditions des sources originales avant réutilisation ou redistribution des images. Les images du dataset ne fournissent pas, à elles seules, l'heure et la position nécessaires au cas de Landiras.

Le script `scripts/prepare_dfire.py` a préparé `data/raw/dfire_yolo/` : 848 images train, 152 validation et 320 test. Train/validation proviennent du split d'entraînement ; test provient séparément du split test officiel. Chaque split est équilibré par type de contenu : 212/38/80 images respectivement dans chacune des catégories « aucun objet », « fumée », « feu », « fumée et feu ». Le test équilibré est un échantillon de démonstration et ne reflète pas la fréquence des classes en conditions réelles. Les 1 320 images ont été vérifiées comme décodables ; `manifest.json` conserve les groupes source, le seed et les répartitions.

Pour le reconstruire : `python scripts/prepare_dfire.py`. Le téléchargement requiert `huggingface_hub` et `pyarrow` (voir `requirements-data.txt`).

## Première expérience YOLO

YOLO11n a été entraîné pendant cinq époques, à une résolution de 416 pixels, sur CPU. L'évaluation a été faite sur les 320 images équilibrées préparées depuis le split test officiel D-Fire, avec 515 boîtes annotées (171 fumées et 344 feux) ; ce sous-échantillon est distinct des données d'entraînement et de validation.

| Métrique globale | Résultat |
|---|---:|
| Précision (boîtes) | 40,7 % |
| Rappel (boîtes) | 40,0 % |
| mAP50 | 34,7 % |
| mAP50–95 | 15,5 % |

| Classe | Précision | Rappel | mAP50 | mAP50–95 |
|---|---:|---:|---:|---:|
| Fumée | 42,4 % | 26,3 % | 24,6 % | 11,5 % |
| Feu | 39,1 % | 53,8 % | 44,8 % | 19,6 % |

Une première inspection des mosaïques de prédictions révèle un faux positif notable : `WEB10390.jpg`, image de ciel et d'arc-en-ciel sans annotation, reçoit une boîte « smoke » d'environ 0,4. Le rappel fumée est également faible. Ces constats confirment que ce résultat est un contrôle initial du pipeline, pas une mesure représentative d'un déploiement : l'échantillon est petit et équilibré, les images ne sont pas des vues géolocalisées de Landiras, et le modèle n'a été entraîné que cinq époques.

Le rapport JSON, les courbes et le checkpoint sont dans `runs/detect/runs/fire_detection/landiras-dfire/` pour cette première exécution. Le script `scripts/train_detector.py` a depuis été corrigé pour écrire les exécutions suivantes directement sous `runs/fire_detection/`.
Le rapport contient les métriques globales et par classe ; il peut être régénéré sans réentraîner le modèle avec `python scripts/train_detector.py --eval-checkpoint chemin/vers/weights/best.pt --imgsz 416`.

## Scénarios de propagation exploratoires

Commande reproductible : `python scripts/build_landiras_scenarios.py`. Elle écrit `landiras_scenarios.geojson`, `landiras_scenarios_summary.csv` et `landiras_scenarios.png` dans `data/processed/`.

La méthode prend le dernier accroissement d'aire cartographiée entre les livraisons Copernicus du 17 et du 18 juillet 2022 (56,07 ha/h), l'extrapole linéairement, puis tamponne isotropiquement le dernier contour pour atteindre l'aire projetée. Les sorties sont d'environ 8 154 ha (+1 h), 8 266 ha (+3 h) et 8 435 ha (+6 h). La météo ERA5 la plus proche de l'heure initiale (20:00, heure de Paris) est jointe au rapport, mais n'influence pas la géométrie.

Ces polygones sont des scénarios pédagogiques non validés : les heures de livraison ne sont pas les heures exactes de combustion, les intervalles sont quotidiens, et la méthode n'intègre ni vent, ni combustible, ni pente. Les scénarios ne doivent pas être présentés comme une prévision opérationnelle ou une estimation probabiliste. Quatre tests unitaires vérifient le calcul de tampon, le rejet d'une aire cible non croissante et l'alignement des heures avec/sans horodatages Unix.
