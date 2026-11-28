# Cockpit Cochin — Radio B

Tableau de bord du bureau (Hôpital Cochin, Radiologie B) : mes vacations, garde (senior + interne),
staffs / cours / réunions, planning des internes de la semaine et accès direct aux outils.

- Web : https://mrthomaslef.github.io/cockpit-cochin/
- Flux compact pour le compagnon ESP32 : `data/esp32.json`
- Données : `python3 build_data.py` (lit l'Agenda RI et l'Espace Internes en local) · publication : `./deploy.sh`

**Aucune donnée patient** : seuls les plannings des médecins et les événements du service sont publiés.
