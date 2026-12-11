# Swantham model train cheyyaan

Ippo system official **YOLOE-26** model aanu upayogikkunnathu (training illaathe, vaakkukal vechu detect cheyyunnu). Swantham model undakkiyaal accuracy koodum, report-il kaanikkaan numbers-um kittum.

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
