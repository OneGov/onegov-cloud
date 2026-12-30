(function() {
    'use strict';

    var search = document.querySelector('[data-settings-search]');
    var dropdown = document.querySelector('[data-settings-search-results]');
    var noResults = document.querySelector('[data-settings-no-results]');

    if (!search || !dropdown || !noResults) {
        return;
    }

    var results = Array.prototype.slice.call(
        document.querySelectorAll('[data-settings-search-result]')
    );

    // wraps the parts which match the query, for elements that opt in
    var highlightMatches = function(element, query) {
        var text = element.textContent;
        var haystack = text.toLowerCase();
        var fragment = document.createDocumentFragment();
        var start = 0;
        var ix = haystack.indexOf(query);

        while (ix !== -1) {
            var match = document.createElement('span');
            match.className = 'typeahead-match';
            match.textContent = text.slice(ix, ix + query.length);
            fragment.appendChild(
                document.createTextNode(text.slice(start, ix))
            );
            fragment.appendChild(match);
            start = ix + query.length;
            ix = haystack.indexOf(query, start);
        }
        fragment.appendChild(document.createTextNode(text.slice(start)));

        element.textContent = '';
        element.appendChild(fragment);
    };

    var closeDropdown = function() {
        dropdown.hidden = true;
        search.setAttribute('aria-expanded', 'false');
    };

    var updateResults = function() {
        var query = search.value.trim().toLocaleLowerCase();
        var visibleResults = 0;

        if (query === '') {
            closeDropdown();
            return;
        }

        results.forEach(function(result) {
            var searchText = result.getAttribute(
                'data-settings-search-text'
            ).toLocaleLowerCase();
            var visible = searchText.indexOf(query) !== -1;

            result.hidden = !visible;
            visibleResults += visible ? 1 : 0;

            if (visible) {
                Array.prototype.forEach.call(
                    result.querySelectorAll('[data-settings-search-highlight]'),
                    function(element) {
                        highlightMatches(element, query);
                    }
                );
            }
        });

        noResults.hidden = visibleResults !== 0;
        dropdown.hidden = false;
        search.setAttribute('aria-expanded', 'true');
    };

    search.addEventListener('input', updateResults);
    search.addEventListener('focus', updateResults);
    search.addEventListener('keydown', function(event) {
        if (event.key === 'Escape') {
            closeDropdown();
        }
    });
    document.addEventListener('click', function(event) {
        if (!search.parentElement.contains(event.target)) {
            closeDropdown();
        }
    });
})();
