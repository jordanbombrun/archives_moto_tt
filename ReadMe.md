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

## Mise à niveau de codex/dev

Depuis la racine, dans l’environnement virtuel, arrêter le serveur, sauvegarder
`RankingMotoApp/app/database/archivesmotott.db` puis lancer ces commandes.

```bash
python -m pip install -r requirements.txt
python RankingMotoApp/app/database/init_db.py
python -m flask --app RankingMotoApp.app account admin --admin
python -m flask --app RankingMotoApp.app account mon-organisateur
python -m flask --app RankingMotoApp.app run
```

La commande account demande un mot de passe de 12 à 256 caractères. Ne créer
chaque compte qu’une fois. Un seul administrateur est autorisé. Aucune inscription
publique. Dans Droits, attribuer ou retirer une course ou un championnat annuel.
Un droit sur une course autorise l’import si elle est vide et la saisie des temps
journaliers. Un droit sur une série permet aussi d’y créer des courses.
Les droits se cumulent. En ligne de commande, utiliser par exemple
`python -m flask --app RankingMotoApp.app grant mon-organisateur --race 4`,
ou remplacer --race par --series. Ajouter --revoke pour retirer ce droit.

Pour le VPS, définir MOTOTT_SECRET avec une valeur aléatoire persistante commune
aux processus, et MOTOTT_HTTPS=1 derrière HTTPS. Sans secret configuré les
sessions sont propres au processus et perdues au redémarrage. Utiliser un serveur
WSGI de production sans débogueur. Les journaux motott.log dans le répertoire
instance tournent à 2 Mo avec trois sauvegardes. Prévoir un seul processus pour
la rotation locale et protéger le formulaire de connexion contre les requêtes
répétées au niveau du proxy.

## Classements et identité

Pour l’enduro, saisir la date de départ, 2 à 31 jours consécutifs, au moins une
catégorie et, si souhaité, cocher le combiné. Sur la fiche course, saisir ou
modifier chaque pilote. Un passage HTML est une heure de passage. La durée
journalière et la pénalité se saisissent séparément, en secondes au millième.
Le cumul additionne les durées et pénalités par catégorie. Une journée absente
laisse le temps vide et place le pilote en fin de catégorie sans présumer un abandon.
Les ex æquo partagent le rang. Les places officielles se saisissent par pilote.
La première active le classement officiel pour toute la course. Les rangs en
attente restent vides. Effacer toutes les places et totaux pour rétablir le calcul.

Pilotes et clubs permet la consultation publique par club et année. L’admin
gère les affiliations facultatives et confirme les fusions après vérification.
Le numéro appartient à la participation. Le schéma historique conserve un nom
complet unique. Distinguer les homonymes exacts dans les sources avant import.
Une double participation à la même course ou deux clubs différents la même
année bloquent la fusion.

## Structure et API publique

La fabrique Flask enregistre les blueprints web et api. Les deux utilisent
services/catalog.py et services/standings.py. Les nouvelles requêtes utilisent
SQLAlchemy Core et SQLite. Les imports historiques restent transactionnels
via sqlite3. init_db.py applique les migrations Alembic avant les exemples.
La migration est ascendante. Restaurer la sauvegarde pour revenir en arrière.

Routes GET sous /api/v1 :
- /series, /series/1/races, /races et /races/1
- /riders?club=MC&year=2025 et /riders/1/races
- /races/1/riders/1 pour les passages ou points individuels

Dans /races/1, tables contient les classements journaliers et éventuellement
le combiné. Les valeurs ms sont exprimées en millisecondes ou null.
