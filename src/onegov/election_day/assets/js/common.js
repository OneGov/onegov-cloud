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
