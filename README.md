# GolRadar

Sito di curiosità statistica: probabilità stimata che una partita dei principali campionati europei abbia almeno un gol.

- Dati: [Football-Data.co.uk](https://www.football-data.co.uk/) e [openfootball](https://github.com/openfootball/football.json) (CC0).
- Aggiornamento: GitHub Actions ogni ora (`.github/workflows/aggiorna.yml`), pubblicazione su GitHub Pages.
- Sicurezza: `validate.py` blocca la pubblicazione se i dati non tornano; il sito resta alla versione precedente.
