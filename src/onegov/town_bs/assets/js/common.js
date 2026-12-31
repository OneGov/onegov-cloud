// intercooler has the abilty to redirect depending on response headers
// we'd like for it to do the same with our own 'redirect-after' attribute
var setupRedirectAfter = function(elements) {
    elements.on('success.ic', function(_event, el) {
        var redirect_after = $(el).attr('redirect-after');
        if (!_.isUndefined(redirect_after)) {
            window.location = redirect_after;
        }

        return true;
    });
};

// qr code modals
var addModalImage = function(parent, rawData, fmt) {
    var src = 'data:image/' + fmt + ';base64,' + rawData;
    parent.append($(`<img class="qr img-fluid d-block mb-md" src="${src}">`));
};

var addModalDownload = function(parent, rawData, fmt) {
    var src = 'data:image/' + fmt + ';base64,' + rawData;
    var title = window.document.title;
    parent.append($(`<a class="qr btn btn-primary" download="qrcode_${title}.${fmt}" href="${src}">Download</a>`));
};

// sets up the given nodes with the functionality provided by common.js
// this is done at document.ready and can be repeated for out of band content
var processCommonNodes = function(elements, out_of_band) {
    var targets = $(elements);

    // intercooler integration (only done for dynamic content, and if
    // the nodes weren't already processed by intercooler)
    if (out_of_band !== false) {
        if (_.isUndefined(elements.data('ic-event-id'))) {
            Intercooler.processNodes(targets);
        }
    }

    // intercooler redirects
    setupRedirectAfter(targets.find('a'));

    // auto resize some iframes
    targets.find('iframe.resizeable').on('load', function() {
        this.height = this.contentWindow.document.body.scrollHeight + 'px';
        this.width = this.contentWindow.document.body.scrollWidth + 'px';
    });

    // back links
    targets.find('a[data-back-link], .btn[data-back-link]').on('click', function() {
        if (document.referrer) {
            window.open(document.referrer, '_self');
        } else {
            history.go(-1);
        }
        return false;
    });

    // auto-submitting select dropdowns
    targets.find('select[data-auto-submit]').on('change', function() {
        this.form.submit();
    });

    // auto-redirecting select dropdowns
    targets.find('select[data-auto-redirect]').on('change', function() {
        window.location = this.value;
    });

    // submitting a targetted form based on the specified selector
    targets.find('.btn[data-submits-form]').on('click', function() {
        $($(this).data('submits-form')).submit();
    });

    // open the browser's printing dialogue
    targets.find('[data-print-current-page]').on('click', function() {
        window.print();
    });

    // Make sure files open in another window
    targets.find('.rich-text-container a[href*="/datei/"]').attr('target', '_blank');

    // send an event to allow optional scripts to hook themselves up
    // (we only do out of band updates since it's not guaranteed that these
    // extra scripts are already set up with the event at the initial call)
    if (out_of_band !== false) {
        $(document).trigger('process-common-nodes', elements);
    }

    // send clicks from certain blocks down to the first link
    targets.find('.click-through').click(function() {
        var link = $(this).find('a:first');
        var handlers = $._data(link[0]);

        if (handlers && handlers.click && handlers.click.length > 0) {
            link[0].click();
        } else if (link.data('elementAdded.ic') === true) {
            Intercooler.triggerRequest(link);
        } else {
            window.location = link.attr('href');
        }

        return false;
    });

    // QR-Code modal links
    targets.find('.qr-code-link').each(function() {
        var el = $(this);
        var imageParentID = el.data('image-parent');
        var imageParent = $(`#${imageParentID}`);
        var payload = el.data('payload') || window.location.href;
        var endpoint = el.data('endpoint');
        var fmt = 'png';

        el.on('click', function() {
            if (imageParent.find('img.qr').length) {
                return;
            }
            $.ajax({
                type: "GET",
                contentType: "image/" + fmt,
                url: `${endpoint}?encoding=base64&image_fmt=${fmt}&border=2&box_size=8&payload=${payload}`,
                statusCode: {
                    // eslint-disable-next-line quote-props
                    200: function(resp) {
                        addModalImage(imageParent, resp, fmt);
                        addModalDownload(imageParent, resp, fmt);
                    }
                }
            }).fail(function(jqXHR) {
                // eslint-disable-next-line no-console
                console.error(jqXHR.statusMessage);
            });
        });
    });

    // Disable scroll on elements which wish it disabled
    targets.find('.disable-scroll').on('mouseover', function() {
        var el = $(this);
        var height = el.height();
        var scrollHeight = el.get(0).scrollHeight;

        $(this).on('mousewheel', function(event) {
            var block = this.scrollTop === scrollHeight - height && event.deltaY < 0 || this.scrollTop === 0 && event.deltaY > 0;
            return !block;
        });
    });

    targets.find('.disable-scroll').on('mouseout', function() {
        $(this).off('mousewheel');
    });

    // Toggle the selected state in image selection views when clicking the checkbox
    targets.find('.image-select input[type="checkbox"]').on('click', function(e) {
        var target = $(e.target);
        var checked = target.is(':checked');

        target.closest('.image-container').toggleClass('selected', checked);
    });
};

// setup common nodes
processCommonNodes($(document), false);

// show the new content placeholder when hovering over the add content dropdown
$('.show-new-content-placeholder')
    .on('mouseenter', function() {
        var placeholder = $('<li>')
            .text($(this).text())
            .addClass('new-content-placeholder');

        $('.children').append(placeholder);
        placeholder.show();
    })
    .on('mouseleave', function() {
        $('.new-content-placeholder').remove();
    });

// Make sure files open in another window
$('.rich-text-container a[href*="/datei/"]').attr('target', '_blank');

// Turn video links into clickable thumbnails
$('.rich-text-container a.has-video').videoframe();

// Turn hashtags into links (happens in the backend at times, this should).
// This could be done in the templates (and it is done for the e-mail newsletter),
// but this way we can keep the code very simple.
var tagselectors = [
    '.has-hashtag',
    '.page-lead',
    '.news-lead',
    '.list-lead',
    '.occurrence-description',
    '.search-results > li',
    '.directory-fields .field-display dd',
    '.message .text'
];

// To avoid matching URLs, we need to make sure that the hashtag is not
// preceded by a letter, number or /. This is done by including the character
// before the hashtag. The character is then added back in the replacement.
var tagexpr = new RegExp('(^|[^a-zA-Z0-9/])(#[0-9a-zA-Zöäüéèà]{3,})', 'gi');

var highlightTags = function(target) {
    $(target).find(tagselectors.join(',')).each(function() {
        this.innerHTML = this.innerHTML.replace(tagexpr, function(_fullMatch, beforeChar, hashtag) {
            // `beforeChar` captures the character before the hashtag
            // `hashtag` captures the hashtag itself

            return beforeChar + '<a class="hashtag" href="/search?q=' + encodeURIComponent(hashtag) + '">' + hashtag + '</a>';
        });
    });
};

highlightTags('#content');

$(document).on('process-common-nodes', function(_e, elements) {
    highlightTags(elements);
});

// map legacy foundation alert types to bootstrap contextual classes
var alertTypes = {
    alert: 'danger',
    error: 'danger',
    success: 'success',
    warning: 'warning',
    info: 'info',
    primary: 'primary',
    secondary: 'secondary'
};

// A generic error messages handler
function showAlertMessage(message, type, target) {
    type = alertTypes[type] || type || 'danger';
    target = target || '#alert-boxes';

    var alert = $('<div />')
        .attr('class', 'alert alert-' + type + ' alert-dismissible fade show')
        .attr('role', 'alert')
        .text(message);

    var closeButton = $('<button type="button" class="btn-close" data-bs-dismiss="alert"></button>')
        .attr('aria-label', locale('Close'));

    alert.append(closeButton);
    $(target).append(alert);
}

$(document).on('show-alert', function(_, data) {
    showAlertMessage(data.message, data.type, data.target);
});

// handle intercooler errors generically
$(document).ajaxError(function(_e, xhr, _settings, error) {
    if (xhr.status === 502) {
        showAlertMessage(locale(
            "The server could not be reached. Please try again."
        ));
    } else if (xhr.status === 503) {
        showAlertMessage(locale(
            "This site is currently undergoing scheduled maintenance, " +
            "please try again later."
        ));
    } else if (xhr.status === 500) {
        showAlertMessage(locale(
            "The server responded with an error. We have been informed " +
            "and will investigate the problem."
        ));
    } else if (xhr.status === 403) {
        showAlertMessage(locale(
            "Access denied. Please log in before continuing."
        ));
    } else if (500 <= xhr.status && xhr.status <= 599) {
        // a generic error messages is better than nothing
        showAlertMessage(error || xhr.statusText);
    }
});

// support some extraordinary styling
$(document).ready(function() {
    $('.requires-children').each(function() {
        var el = $(this);

        if ($(el.data('required-unless')).length === 0) {
            var children = el.find(el.data('required-children'));
            var required = parseInt(el.data('required-count'), 10);

            if (children.length < required) {
                el.hide();
            }
        }
    });
});

// automatically setup redirect after / confirmation dialogs for
// things loaded by intercooler
Intercooler.ready(function(element) {
    var el = $(element);

    // the ready event is fired on the body as well -> no action required there
    if (el.is('body')) {
        return;
    }

    processCommonNodes(el, true);
});

// search reset buttons reset everything
$(document).ready(function() {
    $('.searchbox .reset-button').click(function(e) {
        var $inputs = $(this).closest('form').find('input');

        $inputs.val('');
        $inputs.filter(':visible:first').focus();

        e.preventDefault();
    });
});

// Customize the sidebar. We need click events to browse to links with children
$(document).ready(function() {
    $('[data-click-target]').each(function() {
        var el = $(this);
        el.on('click', function() {
            var parent = el.parent();
            parent.off('click');
            window.location = el.data('click-target');
        });
    });
});

var page_refs = new ClipboardJS('.pageref, .audit-copy');
page_refs.on('success', function(e) {
    var trigger = $(e.trigger);
    if (trigger.hasClass('audit-copy')) {
        var successLabel = trigger.data('copy-success-label');
        trigger.addClass('is-copied');
        trigger.attr('aria-label', successLabel);
        trigger.attr('title', successLabel);
        trigger.find('i')
            .removeClass('far fa-copy')
            .addClass('fa fa-check');
        e.clearSelection();
        return;
    }

    // var success_msg = e.trigger.getAttribute('data-on-success');
    var msgContainer = $('#clipboard-copy');
    msgContainer.toggleClass('d-none');
    setTimeout(
        function() { msgContainer.toggleClass('d-none'); },
        1500
    );
    e.clearSelection();
});

// Allow custom modal widths
$('.modal[data-modal-width]').on('show.bs.modal', function() {
    var dialog = this.querySelector('.modal-dialog');
    if (dialog) {
        dialog.style.maxWidth = this.dataset.modalWidth;
    }
});

// Page edit form style adjustments
[...document.getElementsByClassName('indent-form-field')].forEach((formField) => {
    if (formField instanceof HTMLInputElement && formField.type === 'text') {
        formField.style.width = '90%';
    }
    var divWrapper = formField.parentElement.parentElement;
    divWrapper.classList.add('ms-lg');
});

// Height of header images
var w = window.matchMedia("(max-width: 700px)");
var header_height = $('#header').height();

if ($('.header-image .page-image').length) {
    var page_image = $('.header-image .page-image');
    var new_height;
    if (w.matches) {
        new_height = '60vw';
    } else {
        new_height = 'calc(80vh - ' + header_height + 'px)';
    }
    page_image.css('padding-bottom', new_height);
}

// if there are headings in the content and if there is a .sidebar-wrapper, add a div with the class "side-panel" to the sidebar and add the headings to it
var level = $('.side-panel.content-panel').data('toc-level');

if (level !== 'none' && $('.sidebar-wrapper').length) {
    // Create heading selector based on level
    var headingSelector;
    switch (level) {
        case 'h5':
            headingSelector = 'h1, h2, h3, h4, h5';
            break;
        case 'h4':
            headingSelector = 'h1, h2, h3, h4';
            break;
        case 'h3':
            headingSelector = 'h1, h2, h3';
            break;
        case 'h2':
            headingSelector = 'h1, h2';
            break;
        default:
            headingSelector = 'h1, h2, h3, h4, h5'; // fallback
    }

    var mainContent = $('.page-main-content');
    var headings = mainContent.find(headingSelector);

    if (headings.length > 2) {
        var sidePanel = $('.side-panel.content-panel');
        var list = $('<ul class="more-list"></ul>');

        headings.each(function() {
            if (this.textContent === '') {
                return; // skip empty headings
            }
            var id = this.textContent;
            id = id.trim().toLowerCase();
            // replace ä, ö, ü with ae, oe, ue
            id = id.replace(/ä/g, 'ae');
            id = id.replace(/ö/g, 'oe');
            id = id.replace(/ü/g, 'ue');
            id = id.replace(/[^a-z0-9]+/g, '-');

            if (id) {
                var link = $('<a class="anchor-link" href="#' + id + '"><i class="fa fa-link"></i></a>');
                $(this).append(link);
                var anchor = $('<a class="category-anchor"></a>');
                anchor.attr('id', id);
                $(this).prepend(anchor);
                $(this).addClass('anchor-link-heading');
                var headingLevel = parseInt(this.tagName.charAt(1), 10);
                var listItem = $('<li><a class="list-link level-' + headingLevel + '" href="#' + id + '">' + this.textContent + '</a></li>');
                list.append(listItem);
            }
        });
        sidePanel.append(list);
        sidePanel.show();
    }
}

$('.page-main-content table').each(function() {
    if ($(this).width() > $('.page-main-content').width()) {
        const $table = $(this);
        const $container = $('<div class="table-container"></div>');
        const $gradient = $('<div class="scroll-gradient"></div>');

        $table.wrap($container);
        $table.addClass('scroll');
        $table.parent().append($gradient);
    }
});

function setupScrollGradient() {
    $('.scroll').each(function() {
        const $table = $(this);
        const $gradient = $table.siblings('.scroll-gradient');

        if ($gradient.length === 0) {
            return;
        }

        function updateGradient() {
            const scrollWidth = $table[0].scrollWidth;
            const clientWidth = $table[0].clientWidth;
            const scrollLeft = $table[0].scrollLeft;

            const hasMoreContent = scrollLeft + clientWidth < scrollWidth - 5; // 5px tolerance

            if (hasMoreContent) {
                $gradient.addClass('show');
            } else {
                $gradient.removeClass('show');
            }
        }

        updateGradient();
        $table.on('scroll', updateGradient);
        $(window).on('resize', updateGradient);
    });
}

setupScrollGradient();

// chosen hides the actual select, so its label has to be passed on to the
// field which is focused instead
$(document).on('chosen:ready', 'select', function(_e, params) {
    var label = $(this.labels || []).find('.label-text').first().text().trim();
    if (label) {
        params.chosen.search_field.attr('aria-label', label);
    }
});

// Add a 'framed' class to the body if a document is shown inside an iframe
$('body').each(function() {
    var params = new URLSearchParams(window.location.search);
    if (window !== window.parent || params.get('framed') === 'true') {
        this.className += " framed";
    }
});