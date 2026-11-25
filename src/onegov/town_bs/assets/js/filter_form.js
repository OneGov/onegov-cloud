/*
    Checkbox filter forms (see the filter_form and filter_group macros).

    The listeners run in the capture phase, so the form is updated before
    htmx collects the values for the result count request.
*/
(function() {
    'use strict';

    function escapeKeyword(value) {
        return value.replace(/\+/g, '++');
    }

    function updateKeywords(form) {
        form.querySelectorAll('[data-keyword-target]').forEach(function(target) {
            var param = target.dataset.keywordTarget;
            var checked = form.querySelectorAll(
                'input[data-keyword-param="' + param + '"]:checked'
            );
            target.value = Array.prototype.map.call(checked, function(input) {
                var index = input.value.indexOf(':');
                return escapeKeyword(input.value.slice(0, index)) + ':'
                    + escapeKeyword(input.value.slice(index + 1));
            }).join('+');
            // don't submit an empty parameter
            target.disabled = !target.value;
        });
    }

    function options(group) {
        return group.querySelectorAll('.filter-options input[type="checkbox"]');
    }

    function updateGroupToggle(group) {
        var toggle = group.querySelector('[data-filter-group-toggle]');
        if (!toggle) {
            return;
        }
        var all = options(group);
        var checked = Array.prototype.filter.call(all, function(input) {
            return input.checked;
        }).length;
        toggle.checked = all.length > 0 && checked === all.length;
        toggle.indeterminate = checked > 0 && checked < all.length;
    }

    function onChange(event) {
        var input = event.target;
        var form = input.closest && input.closest('[data-filter-form]');
        if (!form) {
            return;
        }
        var group = input.closest('[data-filter-group]');

        if (group && input.hasAttribute('data-filter-group-toggle')) {
            options(group).forEach(function(option) {
                option.checked = input.checked;
            });
        } else if (group && group.hasAttribute('data-filter-single')) {
            if (input.type === 'checkbox') {
                if (input.checked) {
                    options(group).forEach(function(option) {
                        option.checked = option === input;
                    });
                    group.querySelectorAll(
                        'input:not([type="checkbox"])'
                    ).forEach(function(other) {
                        other.value = '';
                    });
                }
            } else if (input.value) {
                options(group).forEach(function(option) {
                    option.checked = false;
                });
            }
        }

        if (group) {
            updateGroupToggle(group);
        }
        updateKeywords(form);
    }

    function init() {
        document.querySelectorAll('[data-filter-form]').forEach(function(form) {
            form.querySelectorAll('[data-filter-group]').forEach(updateGroupToggle);
            updateKeywords(form);
        });
    }

    // checkboxes and date inputs fire 'input' before 'change', htmx is
    // triggered by 'input' (delayed), so both are handled
    document.addEventListener('input', onChange, true);
    document.addEventListener('change', onChange, true);

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
