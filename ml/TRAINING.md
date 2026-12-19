# Swantham model train cheyyaan

Ippo system **CLIP ViT-B/16** + train cheytha oru cheriya head (`backend/app/issue_head.json`) aanu prashnam ethaanennu parayaan upayogikkunnathu; **YOLOE-26** box kandupidikkaan maathram. Box kooduthal kruthyamaakaan, mAP numbers report-il kaanikkaan, thaazhe ullathu pole swantham YOLO model train cheyyuka.

## Ippozhathe head engane train cheythu
1,244 photos, 5 class (4 prashnam + "other"). CLIP-nte text arivil ninnu thudangi logistic regression. 5-fold cross-validation: average 94% per class (open manhole 87%, other 86%; garbage photos CLIP vechu thiranjeduthathaanu, athukondu athinte number viswasikkaruthu).

| Photos | Source | License |
|---|---|---|
| Pothole | Programmer-RD-AI/road-issues-detection-dataset (Hugging Face) | CC0 1.0 |
| Pothole, normal road | tuklu/potholes_garbage (Hugging Face) | MIT |
| Open manhole, closed manhole | manhole-4.1, shengteng (Roboflow Universe); liup93/manhole (Hugging Face) | CC BY 4.0 |
| Garbage | Shynuaa/Street-garbage (Hugging Face) | MIT |
| Waterlogging, normal road | Wikimedia Commons | Photo-yude page-il (CC / public domain) |

Report-il ee sources cite cheyyuka. Test photos (123) Wikimedia Commons-il ninnaanu; training-il illa.

| Test | Pazhaya model | Ippol |
|---|---|---|
| Pothole | 1/24 | 21/24 |
| Garbage | 6/14 | 13/14 |
| Open manhole | 2/5 | 5/5 |
| Waterlogging | 21/32 | 32/32 |
| Prashnam illa | 38/48 | 47/48 |
| **Aake** | **68/123 (55%)** | **118/123 (96%)** |

Sradhikkuka: road-issues dataset-ile "Littering Garbage", "Damaged Road" folder-ukalil thettaaya photos aanu kooduthal (vrithiyulla road, speed bump). Ava upayogikkaruthu.

## 1. Photo sekharikkuka
- 4 class: `pothole`, `garbage`, `open_manhole`, `waterlogging`
- Oro class-num kuranjathu 300–500 photo. Kooduthal aayaal nallathu.
- Public dataset-ukal (Roboflow Universe, Kaggle) thudakkamaayi edukkaam. **Oro dataset-nteyum license nokkuka, report-il cite cheyyuka.**
- Nattile photo koodi edukkuka: pakal, vaikunneram, mazha, pala doorathil ninnu.
- Prashnam illaatha nalla road photos koodi cherkkuka (box varakkaathe). Thettaaya detection kurayum.
- Aalkkaarude mukham, number plate ullathu ozhivaakkuka.

## 2. Label cheyyuka
1. roboflow.com-il free project (Object Detection).
2. Photos upload cheythu, prashnam ulla bhaagathu kruthyamaaya box varakkuka.
3. Class perukal mukalil ezhuthiyathu pole thanne (chinna aksharam, underscore).
4. Split: train 70%, valid 20%, test 10%. **Ore spot-nte photos randu split-il varaan paadilla.**
5. Export → **YOLO** format → zip. Athinte peru `dataset.zip`.

## 3. Train cheyyuka (Google Colab)
1. colab.research.google.com → Upload notebook → `train_colab.ipynb`.
2. Runtime → Change runtime type → GPU.
3. Cell-ukal order-il run cheyyuka; `dataset.zip`, `data.yaml` upload cheyyuka.
4. Training-nu kurachu manikkoor edukkaam. Tab adaykkaruthu (free GPU-kku limit undu).
5. Avasaanam `civic.pt` download aakum.

## 4. System-il vekkuka
`civic.pt` file `civic-platform/backend/models/` folder-il ittu server restart cheyyuka. Dashboard-il "AI: custom model" ennu kaanikkum. Thirichu pazhayathilekku pokaan aa file maattiyaal mathi.

## 5. Report-il kaanikkaan
Notebook-ile test cell tharunna **precision, recall, mAP50, mAP50-95**, koode `/content/runs/civic/` folder-ile confusion matrix-um result graph-um.

mAP50 kuravaanenkil: aadyam labels thettundo ennu nokkuka, pinne photo koottuka. Model valuthaakkunnathu avasaanam.
