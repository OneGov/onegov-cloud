var setup_multicheckbox = function(container) {
    $(container).find('ul').each(function(_, element) {
        var checkboxes = $(element).children('li').children('input[type="checkbox"]');
        if (checkboxes.length < 5) {
            return;
        }
        var name = checkboxes.eq(0).attr('name');
        if (!name) {
            return;
        }
        for (var i = 1; i < checkboxes.length; i++) {
            if (checkboxes.eq(i).attr('name') !== name) {
                // not a real multi checkbox field
                return;
            }
        }

        var select_label = {
            de: 'Alles auswählen',
            en: 'Select all',
            fr: 'Sélectionner tout',
            it: 'Seleziona tutto'
        };
        var deselect_label = {
            de: 'Alles abwählen',
            en: 'Deselect all',
            fr: 'Désélectionner tout',
            it: 'Deseleziona tutto'
        };
        var language = document.documentElement.getAttribute("lang").split('-')[0] || "en";
        var select_button = $('<button type="button" class="btn btn-link link-light text-decoration-none fw-bold border-0 p-0">' + select_label[language] + '</button>');
        var deselect_button = $('<button type="button" class="btn btn-link link-light text-decoration-none fw-bold border-0 p-0">' + deselect_label[language] + '</button>');
        select_button.on('click', function() {
            checkboxes.not(':checked').trigger('click');
        });
        deselect_button.on('click', function() {
            checkboxes.filter(':checked').trigger('click');
        });
        $('<div class="checkbox-actions d-flex gap-md mb-sm"></div>').append(select_button).append(deselect_button).insertBefore(element);
    });
};

$(document).ready(function() {
    setup_multicheckbox(document);
});
