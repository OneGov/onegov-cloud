// Delegated handler, because lucide replaces the <i> element with an <svg>
// after this script has run.
$(document).on('click', '#edit-ticket-email', function(e) {
    var edit = $(e.currentTarget);
    var container = edit.closest('[data-edit]');
    var email = edit.prevAll('a').first();
    var icon = email.prev();

    email.hide();
    icon.hide();
    edit.hide();

    var field = $(`<input type="text" value="${email.text()}">`);
    field.css({
        fontSize: '.875rem !important',
        lineHeight: '1.2',
        width: 'calc(100% - 2em)',
        margin: '0 .5em .5em 0',
        display: 'inline-block'
    });

    email.after(field);
    field.after(
        $('<i id="confirm-ticket-email" class="text-primary icon-first-line"data-lucide="circle-check" aria-hidden="true"></i>')
    );
    lucide.createIcons({root: container[0]});

    var submit = container.find('#confirm-ticket-email');
    submit.css({cursor: 'pointer'});
    submit.on('click', function() {
        var new_email = field.val().trim();
        $.ajax({
            type: "POST",
            url: container.attr('data-edit'),
            data: {email: new_email}
        }).done(function(data) {
            email.text(data.email);
            email.attr('href', `mailto:${data.email}`);
            email.toggleClass('flash');
        }).always(function() {
            submit.remove();
            field.remove();
            email.show();
            icon.show();
            edit.show();
        });
    });
});
