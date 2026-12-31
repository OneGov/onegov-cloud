/*
    This module will scans the page for input elements with either one of the
    following classes:

    * .image-url
    * .file-url
    * .internal-url

    It will then show a small button inside the input element which will
    allow for selection if an image url, a file url or an internal url
    respecitively.

    It's possible to use all of these classes at the same time. In this case
    a dropdown is shown when clicking the button. The user may then select if
    he wants to use an image, a file or an internal url.
*/


var BUTTON_TYPES = {
    'image-url': {label: 'Image', icon: 'image'},
    'file-url': {label: 'File', icon: 'paperclip'},
    'internal-url': {label: 'Internal Link', icon: 'link'}
};

/* also used in editor.js */
function handleUploadError(json) {
    /* eslint-disable no-undefined */
    show_confirmation(json.message, undefined, "Ok");
    /* eslint-enable no-undefined */
}

// takes the given input element and places a button at the end of the field,
// if there's more than one type the button opens a dropdown to choose from
var setup_internal_link_select = function(input) {
    input = $(input);

    var types = get_types(input);

    if (types.length === 0) {
        return;
    }

    var labels = types.map(function(type) {
        return window.locale(BUTTON_TYPES[type].label);
    });
    var icon = types.length === 1 ? BUTTON_TYPES[types[0]].icon : 'ellipsis';

    var button = $(
        '<button type="button" class="btn btn-ghost position-absolute top-0 end-0 z-3 border-0 p-md lh-1">' +
            '<i class="fs-md" data-lucide="' + icon + '" aria-hidden="true"></i>' +
        '</button>'
    ).attr({'title': labels.join(' / '), 'aria-label': labels.join(' / ')});

    // keep the text from running below the button
    input.addClass('pe-4xl').after(button);

    if (types.length === 1) {
        button.on('click', function() {
            on_internal_link_button_click(input, types[0]);
        });
    } else {
        var menu = $('<ul class="dropdown-menu dropdown-menu-end">');

        types.forEach(function(type, index) {
            $('<button type="button" class="dropdown-item">')
                .text(labels[index])
                .on('click', function() {
                    on_internal_link_button_click(input, type);
                })
                .appendTo($('<li>').appendTo(menu));
        });

        button.attr({'data-bs-toggle': 'dropdown', 'aria-expanded': 'false'}).after(menu);
    }

    lucide.createIcons({root: input.parent().get(0)});
};

var get_types = function(input) {
    var types = [];

    if ($(input).hasClass('image-url')) {
        types.push('image-url');
    }
    if ($(input).hasClass('file-url')) {
        types.push('file-url');
    }
    if ($(input).hasClass('internal-url')) {
        types.push('internal-url');
    }

    return types;
};

var on_internal_link_button_click = function(input, type) {
    var form = $(input).closest('form');

    var virtual = $('<textarea><p></p></textarea>').redactor({
        plugins: ['imagemanager', 'imagecropper', 'filemanager', 'definedlinks'],
        fileUpload: form.data('file-upload-url'),
        fileManagerJson: form.data('file-list-url'),
        imageUpload: form.data('image-upload-url'),
        imageManagerJson: form.data('image-list-url'),
        imageCropperInitialAspectRatio: $(input).data('initial-aspect-ratio') || 'free',
        imageCropperFixedAspectRatio: $(input).data('fixed-aspect-ratio') || false,
        imageCropperCircular: $(input).data('circular') || false,
        definedLinks: form.data('sitecollection-url'),
        lang: window.locale.language,
        fileUploadErrorCallback: handleUploadError,
        imageUploadErrorCallback: handleUploadError
    });

    var redactor = virtual.data('redactor');

    redactor.insert.html = jQuery.proxy(function(html) {
        var input = $(this);

        input.val(
            $(html).attr('src') || $(html).attr('href')
        );
    }, input);

    redactor.$textarea.on('insertedLinkCallback.redactor',
        jQuery.proxy(function(args) {
            var input = $(this[0]);
            var redactor = this[1];

            input.val(
                $(redactor.modal.getModal()).find('input[type="url"]').val()
            );

        }, [input, redactor])
    );

    redactor.$textarea.on('modalOpenedCallback.redactor',
        function() {
            this.$modal.addClass('input-with-button');
        }
    );

    redactor.$textarea.on('modalClosedCallback.redactor',
        function() {
            this.core.destroy();
        }
    );

    // required for IE to work >
    redactor.selection.addRange = function() {};
    redactor.selection.getCurrent = function() {
        return $(virtual).find('p');
    };
    // <

    var mapping = {
        'image-url': 'image.show',
        'file-url': 'file.show',
        'internal-url': 'link.show'
    };

    $(virtual).redactor(mapping[type]);
};

jQuery.fn.internal_link_select = function() {
    return this.each(function() {
        setup_internal_link_select(this);
    });
};

$(document).ready(function() {
    $('input').filter('.image-url, .file-url, .internal-url').internal_link_select();
});
