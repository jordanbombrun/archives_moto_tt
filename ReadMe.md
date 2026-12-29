## Pour installation sur linux 

### sources et environnement
git clone https://github.com/jordanbombrun/archives_moto_tt.git



cd archives_moto_tt
git checkout codex/dev

chmod +x setup.sh 

./setup.sh

### BDD : init schema et data
source PythonVirtualEnv/bin/activate

python RankingMotoApp/app/database/init_db.py

## Lancer Flask sous Windows avec Git Bash

Adaptez le chemin au dossier du projet, puis activez l’environnement virtuel et lancez le serveur de développement.

```bash
cd /d/dev/motott/archives_moto_tt
source PythonVirtualEnv/Scripts/activate
python -m flask --app RankingMotoApp.app run --debug
```

Ouvrez <http://127.0.0.1:5000> dans votre navigateur.

Pour arrêter Flask, appuyez sur `Ctrl + C`. Pour quitter l’environnement virtuel, exécutez `deactivate`.

## Import HTML et trial

Depuis la racine, après initialisation de la base et activation de PythonVirtualEnv, lancer
`python -m flask --app RankingMotoApp.app run`. Dans « Ajouter une course », choisir
un fichier HTML (5 Mio maximum) ou une URL directe sur motott.fr ou www.motott.fr.
Les redirections sont refusées. Utiliser un fichier si le serveur distant est inaccessible.

Le tableau commence par Pos, No, Nom, Tour puis les contrôles (HH:MM, case vide
pour un passage absent). Pour le format Trial, remplacer les contrôles par les
pieds de chaque zone (0 à 5 inclus, 1 à 10 zones, 1 à 3 tours). Une ligne par tour,
en répétant le dossard ou en laissant les trois premières cases vides pour le même pilote.
Le classement fourni dans Pos est conservé. Choisir une seule catégorie pour
l'appliquer à tous les pilotes. Avec plusieurs catégories, elles restent liées à la course.

Exemple de tableau trial à enregistrer en HTML :

```html
<table>
<tr><th>Pos</th><th>No</th><th>Nom</th><th>Tour</th><th>Z1</th><th>Z2</th></tr>
<tr><td>1</td><td>23</td><td>Pilote A</td><td>1</td><td>0</td><td>2</td></tr>
</table>
```

L’initialisation importe aussi Alès Trêm 2025 (26 janvier, Extrême challenge) depuis le fichier local `ALESTREM2025.html`. La feuille fournit les passages sans catégorie individuelle.
L’initialisation charge les podiums TR1 de Maisse, Nemours et Marcoussis (2025).
Pour une base existante, relancer `python RankingMotoApp/app/database/init_db.py` depuis la racine. Les courses déjà présentes sont conservées.
Les [résultats de la Ligue](https://liguemoto-idf.org/4A/index.php/resultats/trial/resultats-trial-2025)
donnent des totaux par tour sans détail par zone.

Tests isolés : `python -m unittest discover -s RankingMotoApp/tests -v`.
