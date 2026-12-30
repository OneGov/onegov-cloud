function createElectionIcon(name, shape) {
    return lucide.createElement(shape, {
        class: 'lucide lucide-' + name,
        'aria-hidden': 'true'
    });
}

// D3 inserts tooltip content as HTML when the pointer enters a map region.
var mapTooltipIcons = {
    user: createElectionIcon('user', lucide.User).outerHTML,
    check: createElectionIcon('check', lucide.Check).outerHTML,
    thumbsUp: createElectionIcon('thumbs-up', lucide.ThumbsUp).outerHTML,
    thumbsDown: createElectionIcon('thumbs-down', lucide.ThumbsDown).outerHTML
};

lucide.createIcons({inTemplates: true});

document.querySelectorAll('.result-tabs').forEach(function(nav) {
    var row = nav.querySelector('.nav');
    var prev = nav.querySelector('.result-tabs-prev');
    var next = nav.querySelector('.result-tabs-next');
    var active = row.querySelector('.nav-link.active');
    var links = Array.from(row.querySelectorAll('.nav-link'));

    function updateArrows() {
        prev.hidden = row.scrollLeft < 1;
        next.hidden = row.scrollWidth - row.clientWidth - row.scrollLeft < 1;
    }

    function reveal(link) {
        if (link && row.scrollWidth > row.clientWidth) {
            var start = link.offsetLeft;
            var end = start + link.offsetWidth;
            if (start < row.scrollLeft + prev.offsetWidth) {
                row.scrollLeft = start - prev.offsetWidth;
            } else if (end > row.scrollLeft + row.clientWidth - next.offsetWidth) {
                row.scrollLeft = end - row.clientWidth + next.offsetWidth;
            }
        }
        updateArrows();
    }

    // Align the next partially hidden link, even when labels have different widths.
    function move(forward) {
        var width = row.clientWidth;
        var edge = row.scrollLeft + (forward ? width - next.offsetWidth : prev.offsetWidth);
        var link = (forward ? links : links.slice().reverse()).find(function(item) {
            return forward ? item.offsetLeft + item.offsetWidth > edge : item.offsetLeft < edge;
        });
        if (link) {
            var left = forward ?
                link.offsetLeft - next.offsetWidth :
                link.offsetLeft + link.offsetWidth - width + prev.offsetWidth;
            row.scrollTo({
                left: left,
                behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
            });
        }
    }

    prev.addEventListener('click', function() { move(false); });
    next.addEventListener('click', function() { move(true); });
    row.addEventListener('scroll', updateArrows);
    row.addEventListener('focusin', function(event) {
        if (event.target.classList.contains('nav-link')) {
            reveal(event.target);
        }
    });

    new ResizeObserver(function() {
        updateArrows();
        reveal(active);
    }).observe(row);
});

// Include edits made since the last search when switching result types.
document.querySelectorAll('.archive-search-panel').forEach(function(panel) {
    var form = panel.querySelector('form');
    var tab = panel.querySelector('.nav-link:not(.active)');
    var target = new URL(tab.href);
    var shared = form.dataset.sharedDomains.split(' ');
    var defaultEnd = target.searchParams.has('to_date') ? null : form.elements.to_date.defaultValue;

    function updateTab() {
        var data = new FormData(form);
        var params = new URLSearchParams();
        ['term', 'from_date', 'to_date'].forEach(function(name) {
            var value = data.get(name);
            if (value && (name !== 'to_date' || value !== defaultEnd)) {
                params.set(name, value);
            }
        });
        var selected = data.getAll('domains').filter(function(domain) {
            return shared.includes(domain);
        });
        if (selected.length < shared.length) {
            selected.forEach(function(domain) {
                params.append('domains', domain);
            });
        }
        target.search = params.toString();
        tab.href = target.href;
    }

    form.addEventListener('input', updateTab);
    tab.addEventListener('click', updateTab);
});

document.querySelectorAll('.citations button').forEach(function(button) {
    var citation = button.closest('.citation');
    var text = citation.querySelector('p');
    var status = citation.querySelector('[role="status"]');

    function selectCitation() {
        var selection = window.getSelection();
        var range = document.createRange();
        range.selectNodeContents(text);
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = status.dataset.selected;
    }

    button.hidden = false;
    button.addEventListener('click', function() {
        document.querySelectorAll('.citations [role="status"]').forEach(function(message) {
            message.textContent = '';
        });
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text.textContent).then(function() {
                status.textContent = status.dataset.copied;
            }, selectCitation);
        } else {
            selectCitation();
        }
    });
});

// collapse tables whising to be collapsible
$('.collapsible.collapsed tbody tr:not(.sticky-row):not(.more)').hide();
$('.collapsible.collapsed tfoot tr:not(.more)').hide();
$('.collapsible .more, .collapsible .less').click(function() {
    $(this).parents('table').toggleClass('collapsed');
    $(this).parents('table').children('tbody').children('tr:not(.sticky-row)').toggle();
    $(this).parents('table').children('tfoot').children('tr.less').toggle();
    $(this).parents('table').children('tfoot').children('tr.more').toggle();
});

// sort tables wishing to be sorted
$('table.sortable').tablesorter({widgets: ['staticRow']});

function setupColumnMenu(columns, tablesaw) {
    var popup = columns.querySelector('.tablesaw-columntoggle-popup');
    if (!popup.querySelector('input')) {
        columns.remove();
        return;
    }

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn table-columns';
    button.dataset.bsToggle = 'dropdown';
    button.dataset.bsAutoClose = 'outside';
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-controls', popup.id);
    // A resize or a previously hidden tab may have changed the columns.
    button.addEventListener('show.bs.dropdown', function() {
        tablesaw.$table.trigger('tablesawrefresh', [tablesaw]);
    });
    button.append(
        createElectionIcon('columns-3', lucide.Columns3),
        Tablesaw.i18n.columnToggleButton,
        createElectionIcon('chevron-down', lucide.ChevronDown)
    );
    popup.className = 'dropdown-menu dropdown-menu-end';
    popup.querySelectorAll('input').forEach(function(input) {
        input.classList.add('form-check-input');
        // Remember explicit choices across view changes. Leave the remaining
        // columns responsive to the available width.
        var header = $(input).data('tablesaw-header');
        input.addEventListener('change', function() {
            header.dataset.columnVisible = String(input.checked);
        });
        if (header.dataset.columnVisible) {
            input.checked = header.dataset.columnVisible === 'true';
            $(input).trigger('change');
        }
    });
    columns.className = 'dropdown tablesaw-advance';
    columns.replaceChildren(button, popup);
    tablesaw.$table.one('tablesawdestroy', function() {
        var dropdown = bootstrap.Dropdown.getInstance(button);
        if (dropdown) {
            dropdown.dispose();
        }
    });
}

// Tablesaw rebuilds its controls when the reader changes the mobile view.
// Keep the original select and checkboxes, including their column bindings.
$(document).on('tablesawcreate', function(_event, tablesaw) {
    if (!tablesaw.$table.is('table.results[data-tablesaw-mode-switch]')) {
        return;
    }

    var bar = tablesaw.$toolbar[0];
    bar.classList.add('result-table-tools', 'd-print-none');
    if (!tablesaw.$table.parent().hasClass('tablesaw-overflow')) {
        tablesaw.$table.wrap('<div class="tablesaw-overflow"></div>');
    }

    var mode = bar.querySelector('.tablesaw-modeswitch');
    var select = mode.querySelector('select');
    select.className = 'form-select';
    select.setAttribute('aria-label', Tablesaw.i18n.modeSwitchColumns);
    mode.className = 'tablesaw-modeswitch';
    mode.replaceChildren(select);
    select.addEventListener('change', function() {
        bar.querySelector('.tablesaw-modeswitch select').focus();
    });

    var columns = bar.querySelector('.tablesaw-columntoggle-btnwrap');
    if (columns) {
        setupColumnMenu(columns, tablesaw);
    }

    var embed = bar.querySelector('.embedded-widget') || bar.previousElementSibling;
    if (embed && embed.classList.contains('embedded-widget')) {
        bar.append(embed);
    }
});

// mark table cells containing backend dropdown actions
$('ul.actions').closest('td').addClass('row-actions');

// initialize bootstrap tooltips
document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function(element) {
    bootstrap.Tooltip.getOrCreateInstance(element);
});

// redirect dropdowns
$('select.redirect-dropdown option[data-redirect]').on("click", function() {
    location.href = this.dataset.redirect;
});
$('select.redirect-dropdown').on("change", function() {
    this.options[this.selectedIndex].click();
});
