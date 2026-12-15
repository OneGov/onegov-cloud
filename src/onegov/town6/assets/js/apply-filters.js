// The filters are applied when the dropdown (desktop) or the off-canvas
// (mobile) containing the filter form is closed, if anything was changed
$(document).on('filter-changed', '.filter-form', function() {
    var form = $(this);
    form.data('filter-changed', true);

    // update the number of active choices shown in the filter titles
    form.find('[data-filter-count]').each(function() {
        var count = $(this);
        var active = $('#' + count.attr('data-filter-count'))
            .find('input[type="checkbox"]:checked').length;

        count.text(active);
        count.closest('.dropdown-button').toggleClass('active', active > 0);
    });
});

function applyFilters(form) {
    if (form.length && form.data('filter-changed')) {
        form.data('filter-changed', false);
        form.submit();
    }
}

// Desktop: Apply filters when dropdown is closed
$('body').on('hide.zf.dropdown', function(event) {
    var target = $(event.target);

    if (target.is('.dropdown-pane') && target.closest('#filters-top').length) {
        applyFilters(target.closest('form'));
    }
});

// Mobile: Apply filters when the off-canvas is closed
$('body').on('close.zf.offCanvas', '#offCanvasFilters', function() {
    applyFilters($(this).find('form'));
});

$(function () {
    const config = { attributes: true };

    const mobileFilters = document.getElementById('offCanvasFilters');
    const callbackMF = function(mutationsList, observer) {
        for (const mutation of mutationsList) {
            $('#offCanvasFilters').foundation();
        }
    };

    if (mobileFilters) {
        const mobileFilterObserver = new MutationObserver(callbackMF);
        mobileFilterObserver.observe(mobileFilters, config);

        $(window).on('beforeAjaxSend.ic', function(event, settings, element) {
            const url = new URL(settings.url)
            const filter = $('#offCanvasFilters .accordion .is-active .accordion-content').attr('id')
            url.searchParams.set('active-filter', filter)
            settings.url = url.toString()
        });
    }
});
