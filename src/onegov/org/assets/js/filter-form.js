/*
    Filter forms render the choices of a filter as checkboxes styled like
    tags (see the filter_form and filter_tags macros).
*/
$(document).on('change', '.filter-form input[type="checkbox"]', function() {
    var checkbox = $(this);
    var form = checkbox.closest('form');
    var exclusive = checkbox.attr('data-exclusive');

    // exclusive choices behave like radio buttons, which may be unchecked
    if (this.checked && exclusive) {
        form.find('input[type="checkbox"]').filter(function() {
            return this.name === checkbox.attr('name') &&
                $(this).attr('data-exclusive') === exclusive;
        }).not(checkbox).prop('checked', false);
    }

    form.find('input[type="checkbox"]').each(function() {
        $(this).siblings('.blank-label').toggleClass('active', this.checked);
    });

    form.trigger('filter-changed');

    // forms with an ic-get-from attribute are submitted by intercooler
    if (form.attr('data-auto-submit')) {
        form.submit();
    }
});
