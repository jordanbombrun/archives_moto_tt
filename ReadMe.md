## Pour installation sur linux 

### sources et environnement
git clone https://github.com/jordanbombrun/archives_moto_tt.git

git checkout with_database

cd archives_moto_tt

chmod +x setup.sh 

./setup.sh

### BDD : init schema et data
app/database/init_db.py

## Lancer Flask sous Windows avec Git Bash

Adaptez le chemin au dossier du projet, puis activez l’environnement virtuel et lancez le serveur de développement.

```bash
cd /d/dev/motott/archives_moto_tt
source PythonVirtualEnv/Scripts/activate
python -m flask --app RankingMotoApp.app run --debug
```

Ouvrez <http://127.0.0.1:5000> dans votre navigateur.

Pour arrêter Flask, appuyez sur `Ctrl + C`. Pour quitter l’environnement virtuel, exécutez `deactivate`.
