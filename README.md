# Archives interactives de magazines

Le site réunit **1 509 numéros** de 20 collections : Tilt, Amiga News, Amstar, Amstrad 100%, Amstrad Magazine, Am Mag, Arcades / Arcades Hebdo, Atari 1ST, Atari Magazine, CPC, Commodore Revue, Génération 4, Hebdogiciel, Jeux & Stratégie, Joystick, Micro 7, Micro Mag, Micro Strad, Micronews et ST Magazine.

Ouvrir `index.html` dans un navigateur. Un serveur local est facultatif :

```powershell
python -m http.server 8000
```

Puis ouvrir `http://localhost:8000/`.

## Site en une page

- `index.html` : unique page HTML, avec les modèles de l’accueil, de la galerie et du lecteur.
- `data.js` : catalogue et pages des 1 509 numéros, notes de scan et liens vers les images.
- `app.js` : navigation, filtres, mode clair/sombre, favoris et lecteur.
- `home.css`, `magazine.css`, `favicon.svg` : présentation.
- `source/` : métadonnées compactes collectées auprès d’[Abandonware Magazines](https://www.abandonware-magazines.org/). Elles ne sont pas chargées par le site.

Les URL après le `#` permettent d’ouvrir directement une revue ou un numéro, même sur un hébergement statique sans configuration particulière. Exemple : `index.html#/tilt/001/p/2`.

## Partage sur les réseaux sociaux

En naviguant sur Netlify, l'URL reçoit `?mag=st-magazine` pour une galerie et `?mag=st-magazine&issue=001` pour un numéro, avant le `#`. Ces paramètres sont visibles par LinkedIn et les autres robots de partage ; une fonction Netlify ajoute à la réponse HTML le titre, le résumé et la grande couverture correspondants. Une URL sans `#`, telle que `https://nostalgie-micro.netlify.app/?mag=st-magazine`, ouvre aussi directement la galerie. Les anciens liens ne contenant que `#` continuent à fonctionner dans le navigateur, mais les robots n'en voient pas le magazine : il faut recopier l'URL après avoir ouvert la page.

Le bouton « Copier le lien » dans l'en-tête de chaque galerie copie directement son URL courte prête à partager.

Après une modification de `data.js`, régénérer les métadonnées de partage avec `python tools/build_social_data.py`. Le fichier `netlify/social-data.js` est utilisé uniquement par Netlify ; il n'est pas chargé par le navigateur.

Les flèches gauche et droite tournent les pages ; **Échap** revient du lecteur à la galerie, puis de la galerie à la liste des magazines. L’index permet d’atteindre une page et signale les scans absents. La couverture et la dernière page sont seules ; les pages intérieures sont présentées en vis-à-vis. Un clic sur une page ajoute ou retire uniquement cette page des favoris.

Huit numéros de Jeux & Stratégie sont numérisés sous forme de doubles pages. Le catalogue associe chaque moitié du scan à sa page physique : le lecteur affiche un seul scan par ouverture, avec une couverture et une quatrième de couverture séparées. Les favoris restent indépendants pour la page gauche et la page droite.

ST Magazine mélange pages isolées et doubles pages, parfois numérotées par scan plutôt que par page. Le champ `sourceScanLayout` de `source/st-magazine/inventory.json` indique le format des albums concernés ; le catalogue encode ensuite la moitié gauche ou droite de chaque image pour le lecteur. Les 128 numéros consultables sont reconstruits page par page ; les scans absents conservent leur place dans l'index. La rubrique « Nouvelle Génération » du site source n'a pas d'album page par page et ne figure pas dans le lecteur.

Micro 7 ajoute 12 numéros ordinaires et deux hors-séries Vidéo 7. Leurs doubles pages et pages isolées sont placées selon la numérotation des scans ; les quatre pages absentes dans chacun des numéros 5, 11 et 12 restent visibles dans l'index. Un commentaire sur la fiche source signale aussi des cahiers de programmation absents dans les numéros 20, 21, 28 et 29, sans préciser les pages : une note est affichée dans leur lecteur.

Micro Mag ajoute 13 numéros ordinaires et trois hors-séries. Les quatre feuillets insérés dans le n° 1 suivent la page 2. Les scans manquants des n° 8 et 9 gardent leur place ; la dernière image du n° 8, bien que nommée « 155 », est affichée seule comme quatrième de couverture. La date de publication du premier hors-série n'est pas indiquée par la source et reste inconnue dans la galerie.

Micro Strad ajoute neuf numéros ordinaires et un hors-série. Le n° 7 est listé par la source sans album et ne figure pas dans la galerie. Les 14 pages absentes du n° 2 et les 6 pages absentes du n° 9 sont visibles dans l'index. Le n° 4 mélange pages seules et doubles pages : les moitiés du scan « 54 et 57 » sont replacées à leurs numéros respectifs, autour des pages 55 et 56.

Le format est déclaré par numéro dans `source/jeux-et-strategie/inventory.json` puis reporté dans `data.js` avec `"scanLayout": "double-page"`. Dans ce mode, chaque valeur de `pages` désigne l'index d'un scan dans `files` ; la première et la dernière page utilisent les moitiés droite et gauche du scan de couverture. Les pages intérieures consécutives utilisent les deux moitiés d'un même scan. Une valeur `null` conserve la place d'une page absente. Par exemple, `"files": ["couverture.jpg", "interieur.jpg"]` et `"pages": [0, 1, 1, 0]` décrivent une revue de quatre pages.

Dans le lecteur, **Espace** ou le bouton ☆ ajoute les pages visibles aux favoris ; une seconde activation les retire. Pour marquer une seule page au clavier, placez le focus dessus avec Tab et appuyez sur Entrée ou Espace. Le bouton « Afficher les favoris » parcourt uniquement les pages enregistrées. Les favoris apparaissent aussi sur l’accueil, regroupés par revue et repliés par défaut. Chaque revue peut être dépliée séparément ; « Tout déplier » et « Tout replier » agissent sur tous les groupes. Les vignettes d’un groupe ne sont créées qu’à son ouverture. Les favoris sont conservés dans le stockage local du navigateur utilisé, sans compte ni synchronisation entre appareils.

Une page ouverte depuis « Vos favoris » active le mode favoris. Si les deux pages d’une double page sont favorites, elles restent affichées en vis-à-vis ; si une seule est favorite, elle apparaît seule. Les flèches parcourent les favoris de tous les numéros de la même revue, en passant automatiquement au numéro précédent ou suivant qui en contient. Si la page ouverte depuis l’accueil est retirée des favoris, le lecteur revient au groupe de sa revue ; si le groupe disparaît, l’accueil revient en haut.

Le choix clair/sombre de l’accueil s’applique aussi à la galerie des numéros. Le lecteur conserve son fond sombre pour mettre les scans en valeur.

Sur l’accueil, « Exporter JSON » télécharge les favoris pour les sauvegarder ou les transférer vers un autre navigateur. « Importer JSON » ajoute les pages du fichier aux favoris présents, sans supprimer les favoris existants. Un export vide est accepté ; les numéros et pages inconnus d’un fichier importé sont ignorés.

Sur l’accueil, les couvertures des revues visibles sont prioritaires. Les vignettes des pages favorites ne commencent à charger que lorsqu’elles approchent de l’écran, avec une priorité réseau basse.

Les couvertures et scans sont chargés directement depuis le site source : une connexion internet est nécessaire. Le projet ne contient aucune image ni archive ZIP locale. Les sections CD-ROM de Génération 4, Joystick et Amiga News ne figurent pas dans les galeries.

Pour contrôler le fichier consolidé :

```powershell
python tools/verify_spa.py
node tools/verify_social_preview.mjs
```
