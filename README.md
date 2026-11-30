# Archives interactives de magazines

Le site réunit **972 numéros** de 11 revues : Tilt, Amstar, Amstrad 100%, Amstrad Magazine, Am Mag, Atari 1ST, Atari Magazine, CPC, Génération 4, Joystick et Micronews.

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
- `tools/verify_remote.py` : contrôle des 972 manifestes et des positions de pages.

Les couvertures et les scans sont chargés directement depuis [Abandonware Magazines](https://www.abandonware-magazines.org/). Le projet ne contient **aucune image ni archive ZIP locale** et occupe environ **25 Mio**. La consultation des pages demande donc une connexion et dépend de la disponibilité du site source. Les sections CD-ROM de Génération 4 et Joystick ne sont pas des numéros de magazine et ne figurent pas dans les galeries.

Les pages absentes restent à leur numéro d’origine pour conserver l’alignement des doubles pages. Les notes disponibles sur le site source apparaissent dans l’index ; celles des archives TXT de Tilt restent intégrées à ses manifestes.

Vérifier les catalogues :

```powershell
python tools/verify_remote.py
```
