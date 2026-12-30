// The header search is a modal which lies exactly on top of the header
$(document).ready(function() {
    var modal = document.getElementById('searchModal');
    var header = document.querySelector('.main-menu');

    if (!modal || !header) {
        return;
    }

    var root = document.documentElement;
    var isOpen = function() {
        return modal.classList.contains('show');
    };
    var close = function() {
        bootstrap.Modal.getOrCreateInstance(modal).hide();
    };

    modal.addEventListener('show.bs.modal', function() {
        var top = Math.max(header.getBoundingClientRect().top, 0);
        // the scrollbar disappears while the modal is open
        var scrollbar = window.innerWidth - root.clientWidth;

        root.style.setProperty('--header-search-top', top + 'px');
        root.style.setProperty('--header-search-scrollbar', scrollbar + 'px');
        document.body.classList.add('header-search-open');
    });

    modal.addEventListener('shown.bs.modal', function() {
        modal.querySelector('[data-typeahead-subject]').focus();
    });

    modal.addEventListener('hidden.bs.modal', function() {
        document.body.classList.remove('header-search-open');
    });

    // everything above the search stays usable, using it closes the search
    document.addEventListener('pointerdown', function(event) {
        if (isOpen() && !modal.contains(event.target)) {
            close();
        }
    });

    // the dropdowns above the search open on hover and take the focus, which
    // the modal would then move to its first element instead of the field
    $('#globals').on('focusin', function(event) {
        var previous = event.originalEvent.relatedTarget;

        if (isOpen() && modal.contains(previous)) {
            event.stopPropagation();
            previous.focus();
        }
    });

    // the menu can only be opened once the search is closed
    $(modal).find('[data-bs-toggle="offcanvas"]').on('click', function(event) {
        var menu = document.querySelector(this.getAttribute('href'));

        event.preventDefault();
        event.stopPropagation();
        close();

        if (!isOpen()) {
            modal.addEventListener('hidden.bs.modal', function() {
                bootstrap.Offcanvas.getOrCreateInstance(menu).show();
            }, {once: true});
        }
    });
});
