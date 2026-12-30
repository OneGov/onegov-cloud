const TablesawConfig = {};

switch (document.documentElement.lang) {
    case 'de-CH':
        TablesawConfig.i18n = {
            modeStack: 'Liste',
            modeToggle: 'Tabelle',
            modeSwitchColumns: 'Ansicht',
            columnToggleButton: 'Spalten'
        };
        $.tablesorter.language = {
            sortAsc: 'Aufsteigend sortiert. ',
            sortDesc: 'Absteigend sortiert. ',
            sortNone: 'Unsortiert. ',
            sortDisabled: 'Sortieren nicht möglich',
            nextAsc: 'Aufsteigend sortieren',
            nextDesc: 'Absteigend sortieren',
            nextNone: 'Sortierung aufheben'
        };
        break;

    case 'fr-CH':
        TablesawConfig.i18n = {
            modeStack: 'Liste',
            modeToggle: 'Tableau',
            modeSwitchColumns: 'Affichage',
            columnToggleButton: 'Colonnes'
        };
        $.tablesorter.language = {
            sortAsc: 'Tri croissant. ',
            sortDesc: 'Tri décroissant. ',
            sortNone: 'Sans tri. ',
            sortDisabled: 'Tri désactivé',
            nextAsc: 'Trier par ordre croissant',
            nextDesc: 'Trier par ordre décroissant',
            nextNone: 'Annuler le tri'
        };
        break;

    case 'it-CH':
        TablesawConfig.i18n = {
            modeStack: 'Elenco',
            modeToggle: 'Tabella',
            modeSwitchColumns: 'Vista',
            columnToggleButton: 'Colonne'
        };
        $.tablesorter.language = {
            sortAsc: 'Ordine crescente. ',
            sortDesc: 'Ordine decrescente. ',
            sortNone: 'Senza ordinamento. ',
            sortDisabled: 'Ordinamento disattivato',
            nextAsc: 'Ordina in modo crescente',
            nextDesc: 'Ordina in modo decrescente',
            nextNone: 'Annulla ordinamento'
        };
        break;

    case 'rm-CH':
        TablesawConfig.i18n = {
            modeStack: 'Glista',
            modeToggle: 'Tabella',
            modeSwitchColumns: 'Vista',
            columnToggleButton: 'Colonnas'
        };
        $.tablesorter.language = {
            sortAsc: 'Ordinà en successiun ascendenta. ',
            sortDesc: 'Ordinà en successiun descendenta. ',
            sortNone: 'Betg ordinà. ',
            sortDisabled: 'Ordinaziun deactivada',
            nextAsc: 'Ordinar en successiun ascendenta',
            nextDesc: 'Ordinar en successiun descendenta',
            nextNone: 'Annullar l’ordinaziun'
        };
        break;

    default:
        TablesawConfig.i18n = {
            modeStack: 'List',
            modeToggle: 'Table',
            modeSwitchColumns: 'View',
            columnToggleButton: 'Columns'
        };
}
