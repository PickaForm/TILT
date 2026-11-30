# Archives interactives de magazines

Le site réunit **1 089 numéros** de 12 revues : Tilt, Amiga News, Amstar, Amstrad 100%, Amstrad Magazine, Am Mag, Atari 1ST, Atari Magazine, CPC, Génération 4, Joystick et Micronews.

Ouvrir [index.html](index.html) dans un navigateur. Pour servir le projet localement :

```powershell
python -m http.server 8000
```

Puis ouvrir `http://localhost:8000/`.

Choisir une revue, puis une couverture. Les flèches gauche et droite tournent les pages ; **Échap** revient à la galerie. L’index permet d’atteindre directement une page et signale les scans absents. La couverture et la dernière page sont seules ; les pages intérieures sont présentées en vis-à-vis. Un clic agrandit une page.

## Organisation

- `index.html` : sélection des revues.
- `<magazine>/src/index.html` : galerie de la revue.
- `<magazine>/<numéro>/index.html` et `data.js` : lecteur et index de pages du numéro.
- `source/` et `tilt/source/` : inventaires, notes et listes compactées des liens d’origine.
- `tools/verify_remote.py` : contrôle des 1 089 manifestes et des positions de pages.

Les couvertures et les scans sont chargés directement depuis [Abandonware Magazines](https://www.abandonware-magazines.org/). Le projet ne contient **aucune image ni archive ZIP locale**. La consultation des pages demande donc une connexion et dépend de la disponibilité du site source. Les sections CD-ROM de Génération 4, Joystick et Amiga News ne sont pas des numéros de magazine et ne figurent pas dans les galeries.

Les pages absentes restent à leur numéro d’origine pour conserver l’alignement des doubles pages. Les notes disponibles sur le site source apparaissent dans l’index ; celles des archives TXT de Tilt restent intégrées à ses manifestes.

Les introductions des galeries s’appuient sur les [présentations historiques](https://www.abandonware-magazines.org/) du site source ; les textes et leurs liens se trouvent dans `source/editorial.json`.

Vérifier les catalogues :

```powershell
python tools/verify_remote.py
```
