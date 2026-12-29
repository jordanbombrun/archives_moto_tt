import sqlite3
import requests
from flask import redirect, url_for
from RankingMotoApp.app.services.html_import import source, import_race
from RankingMotoApp.app.services.trial import results
from flask import make_response, render_template, request
from RankingMotoApp.app.services.race_service import RaceService
from RankingMotoApp.app.services.racedatas_service import RaceDatasService
from RankingMotoApp.app.services.rider_service import RiderService
from RankingMotoApp.app.utils.DBReport import DBReport
from datetime import date

race_service = RaceService()
rider_service = RiderService()
race_datas_service = RaceDatasService()

def render_form_add_race():
    series = race_service.get_all_series()
    formats = race_service.get_all_formats()
    categories = race_service.get_all_categories()
    if DBReport.GET_ERROR in (series, formats, categories):
        return make_response('Erreur pendant la récupération des options de course.', 500)
    series = [] if series == DBReport.GET_NOT_FOUND else series
    formats = [] if formats == DBReport.GET_NOT_FOUND else formats
    categories = [] if categories == DBReport.GET_NOT_FOUND else categories
    return render_template('add_race.html', active_page='add_race',series=series, formats=formats, categories=categories)
    
def render_list_all_race():
    res_get_races = race_service.get_all_races()
    if res_get_races == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération des courses', 500)
    if res_get_races == DBReport.GET_NOT_FOUND:
        res_get_races = []
    return render_template('list_race.html', active_page='list_race', races=res_get_races)

def render_list_races_for_serie(serie_id: int):
    try:
        serie_id_int = int(serie_id)
        if serie_id_int <= 0:
            return make_response('Identifiant de série invalide.', 400)
    except (ValueError, TypeError):
        return make_response('Identifiant de série invalide.', 400)

    res_get_serie = race_service.get_serie_by_id(serie_id_int)
    if res_get_serie == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération du championnat.', 500)
    if res_get_serie == DBReport.GET_NOT_FOUND:
        return make_response('Série non trouvée.', 404)
    res_get_races = race_service.get_all_race_for_serie(serie_id_int)
    if res_get_races == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération des courses pour cette série', 500)
    if res_get_races == DBReport.GET_NOT_FOUND:
        res_get_races = []
    return render_template('list_race.html', active_page='', races=res_get_races, serie=res_get_serie)

def render_race_details(race_id: int):
    try:
        race_id_int = int(race_id)
    except (ValueError, TypeError):
        return make_response('Identifiant de course invalide.', 400)

    res_get_race = race_service.get_race_by_id(race_id_int)
    if res_get_race == DBReport.GET_NOT_FOUND:
        return make_response('Course non trouvée.', 404)
    if res_get_race == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération de la course', 500)
    race_obj = res_get_race 

    # participations = dao_get_participations_by_race(race_obj.db_id)
    participations = rider_service.get_participations_by_race(race_obj.db_id)
    if participations == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération des participations.', 500)
    elif participations == DBReport.GET_NOT_FOUND:
        participations = []

    scores = results(race_id)
    if scores:
        participations.sort(key=lambda p: (p.final_position or float("inf"), scores.get(p.db_id, {}).get("total", float("inf"))))
    return render_template("race_details.html", race=race_obj, participations=participations, scores=scores)

def render_rider_details_on_race(race_id: int, rider_id: int):
    try:
        race_id_int = int(race_id)
        if race_id_int <= 0:
            return make_response('Identifiant de course invalide.', 400)
    except (ValueError, TypeError):
        return make_response('Identifiant de course invalide.', 400)

    try:
        rider_id_int = int(rider_id)
        if rider_id_int <= 0:
            return make_response('Identifiant de pilote invalide.', 400)
    except (ValueError, TypeError):
        return make_response('Identifiant de pilote invalide.', 400)

    # récupère la course
    res_get_race = race_service.get_race_by_id(race_id_int)
    if res_get_race == DBReport.GET_NOT_FOUND:
        return make_response('Course non trouvée.', 404)
    if res_get_race == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération de la course', 500)
    race_obj = res_get_race

    selected_participation = rider_service.get_participation_by_race_and_rider(race_obj, rider_id_int)

    if selected_participation == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération de la participation', 500)
    if selected_participation == DBReport.GET_NOT_FOUND:
        return make_response('Pilote non trouvé pour cette course.', 404)
    
    # récupération chronos du participant
    chronos = race_datas_service.get_chronos_by_participation(selected_participation.db_id)
    if chronos == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération des chronos', 500)
    if chronos == DBReport.GET_NOT_FOUND:
        chronos = []
    
    # Conversion des temps de minutes vers format heure (HH:MM:SS)
    for chrono in chronos:
        if chrono.get('time') is not None:
            time_minutes = chrono['time']
            # Conversion en heures, minutes, secondes
            total_minutes = int(time_minutes)
            heures = total_minutes // 60
            minutes_restantes = total_minutes % 60
            secondes = int((time_minutes - total_minutes) * 60)
            # Formatage en HH:MM:SS
            chrono['time_formatted'] = f"{heures:02d}:{minutes_restantes:02d}:{secondes:02d}"
        else:
            chrono['time_formatted'] = '-'
        
    # render a template showing rider details on the race
    return render_template('rider_details_on_race.html', race=race_obj, participation=selected_participation, chronos=chronos, score=results(race_id).get(selected_participation.db_id))


def race_added():
    url = request.form.get("race_url", "").strip()
    upload = request.files.get("race_file")
    if url or upload:
        try:
            race_id = import_race(request.form, source(url, upload))
        except requests.RequestException:
            return "Source MotoTT inaccessible", 502
        except (ValueError, OverflowError, sqlite3.IntegrityError):
            return "Source, résultats ou course invalides (doublon possible).", 400
        return redirect(url_for("web.render_race_details", race_id=race_id), 303)
    name = request.form.get('race_name')
    date = request.form.get('race_date')
    location = request.form.get('race_location') 
    serie_id = request.form.get('race_serie_id')
    format_id = request.form.get('race_format_id')
    categories_ids = request.form.getlist('race_category_id');

    if (race_service.add_race(name, date, location, serie_id, format_id, categories_ids)):
        return make_response('la course a été ajoutée avec succès !')
    else:
        return make_response('la course n\'a pas pu être ajoutée !')           

def race_added2():
    # todo : enlever ces infos en dur
    name = 'race_name1'
    race_date = date(2025, 1, 26)
    location = 'race_location'
    serie_id = 1
    format_id = 4
    categories_ids = ['1','2','3','4','5']; 
    url = '../templates/ALESTREM2025.html'
    # /todo

    res_add_race = race_service.add_race2(name, race_date, location, serie_id, format_id, categories_ids, url)
    if res_add_race == DBReport.CREATE_OK:
        return make_response('la course a été ajoutée avec succès !')
    else:
        return make_response('la course n\'a pas pu être ajoutée !')  

def add_serie():
    name = request.form.get('new_serie_name')
    year = request.form.get('new_serie_year')
    if (race_service.add_serie(name, year) == DBReport.CREATE_OK):
        return make_response('la série a été ajoutée avec succès !')
    else:
        return make_response('la série n\'a pas pu être ajoutée !')

def render_list_all_serie():
    res_get_series = race_service.get_all_series()
    if res_get_series == DBReport.GET_ERROR:
        return make_response('Erreur pendant la récupération des championnats.', 500)
    if res_get_series == DBReport.GET_NOT_FOUND:
        res_get_series = []
    return render_template('list_serie.html', active_page='list_serie', series=res_get_series)

# def add_race_from_url():
#     datas_list = []
#     datas_to_print = ''
#     race_url = request.form['race_url']

#     # filtre si url ou document
#     # appel service
#     if (race_url.startswith('http')):
#         if(RaceService.add_race_from_web_url(race_url, datas_list)):
#             # récup datas OK
#             return make_response(datas_list)
#             # return classement sous forme de tableau ?
#         else:
#             for item in datas_list:
#                 datas_to_print += item + " / "
#             # récup KO 
#             return make_response(datas_to_print)
#     else: # autre source ?
#         return make_response('URL non http non implémenté.')


def render_rider_races(rider_id):
    from RankingMotoApp.app.database.database_connection import DatabaseConnection

    with DatabaseConnection.get_db_cursor() as cursor:
        rider = cursor.execute("SELECT name FROM rider WHERE id=?", (rider_id,)).fetchone()
        if not rider:
            return "Pilote introuvable", 404
        ids = cursor.execute("SELECT race_id FROM participation WHERE rider_id=? ORDER BY race_id DESC",
                             (rider_id,)).fetchall()
    races = [race_service.get_race_by_id(row[0]) for row in ids]
    from RankingMotoApp.app.dao.race_dao import dao_get_categories_for_race
    for race in races:
        if race not in (DBReport.GET_ERROR, DBReport.GET_NOT_FOUND):
            categories = dao_get_categories_for_race(race.db_id)
            race.race_categories = categories if isinstance(categories, list) else []
    if DBReport.GET_ERROR in races:
        return "Erreur de lecture", 500
    return render_template("list_race.html", races=races, rider_name=rider[0])
