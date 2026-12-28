// Submits the activity filter forms when their dropdown (desktop) or
// off-canvas panel (mobile) is closed, as long as the selection changed.
$(function() {
    function submitIfChanged(form) {
        if (form && $(form).serialize() !== $(form).data('initial-filters')) {
            form.submit();
        }
    }

    $('form.activity-filters').each(function() {
        $(this).data('initial-filters', $(this).serialize());
    });

    // Mobile: Apply filters when off-canvas is closed
    $('#offCanvasFilters').on('close.zf.offCanvas', function() {
        submitIfChanged($(this).find('form.activity-filters').get(0));
    });

    // Desktop: Apply filters when dropdown is closed
    $('body').on('hide.zf.dropdown', function(event) {
        const target = event.target;
        const filtersTop = document.getElementById('filters-top');

        if (filtersTop && filtersTop.contains(
            target) && target.matches('.dropdown-pane')) {
            submitIfChanged(filtersTop);
        }
    });
});
