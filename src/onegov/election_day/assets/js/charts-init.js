var initBarChart = function(el) {
    var dataurl = $(el).data('dataurl');
    $.ajax({ url: dataurl }).done(function(data) {
        var chart = barChart({
            data: data,
            interactive: true
        })(el);

        var embedLink = $(el).data('embed-link');
        var embedSource = $(el).data('embed-source');
        if (embedLink && embedSource) {
            appendEmbedCode(
                el,
                '100%',
                chart.height() + 50,
                embedSource,
                embedLink
            );
        }
    });
};

var initSankeyChart = function(el) {
    var dataurl = $(el).data('dataurl');
    $.ajax({ url: dataurl }).done(function(data) {
        var inverse = $(el).data('inverse');
        var chart = sankeyChart({
            data: data,
            interactive: true,
            inverse: inverse
        })(el);

        var embedLink = $(el).data('embed-link');
        var embedSource = $(el).data('embed-source');
        if (embedLink && embedSource) {
            appendEmbedCode(
                el,
                '100%',
                chart.height() + 50,
                embedSource,
                embedLink
        );
        }
    });
};

var initGroupedChart = function(el) {
    var dataurl = $(el).data('dataurl');
    $.ajax({ url: dataurl }).done(function(data) {
        var showBack = $(el).data('show-back');
        var chart = groupedChart({
            data: data,
            interactive: true,
            showBack: showBack
        })(el);

        var embedLink = $(el).data('embed-link');
        var embedSource = $(el).data('embed-source');
        if (embedLink && embedSource) {
            appendEmbedCode(
                el,
                '100%',
                chart.height(),
                embedSource,
                embedLink
            );
        }
    });
};

var python_to_bool = function(val) {
    return (val === true || val === "true" || val === "True") ? true : false;
};

var initMap = function(el, renderMap) {
    var settings = $(el).data();
    var placeholder = el.querySelector('.vote-map-placeholder');

    function showMapError() {
        if (placeholder) {
            $(el).children('svg').remove();
            var status = placeholder.querySelector('[role="status"]');
            status.textContent = status.dataset.error;
            el.setAttribute('aria-busy', 'false');
        }
    }

    $.when($.getJSON(settings.mapurl), $.getJSON(settings.dataurl))
        .then(function(geometry, results) {
            var map = renderMap({
                mapdata: geometry[0],
                data: results[0],
                canton: settings.canton,
                interactive: true,
                thumbs: settings.thumbs,
                colorScale: settings.colorScale,
                labelLeftHand: settings.labelLeftHand,
                labelRightHand: settings.labelRightHand,
                labelExpats: settings.labelExpats,
                hidePercentages: python_to_bool(settings.hidePercentages),
                hideLegend: python_to_bool(settings.hideLegend)
            })(el);
            if (!map.height()) {
                showMapError();
                return;
            }

            $(el).data('map', map);
            if (settings.embedLink && settings.embedSource) {
                var ratio = map.width() / map.height();
                appendEmbedCode(el, 500, Math.floor(500 / ratio),
                    settings.embedSource, settings.embedLink);
            }
            if (placeholder) {
                placeholder.remove();
                el.setAttribute('aria-busy', 'false');
            }
        }).fail(showMapError);
};

(function($) {
    $(document).ready(function() {
        $('.bar-chart').each(function(ix, el) {
            initBarChart(el);
        });
        $('.grouped-bar-chart').each(function(ix, el) {
            initGroupedChart(el);
        });
        $('.sankey-chart').each(function(ix, el) {
            initSankeyChart(el);
        });
        $('.entities-map').each(function(ix, el) {
            initMap(el, entitiesMap);
        });
        $('.districts-map').each(function(ix, el) {
            initMap(el, districtsMap);
        });
        $('.map-data-select').each(function(ix, el) {
            $(el).change(function() {
                var dataurl = $(this).val();
                $('.entities-map,.districts-map').each(function(ix, el) {
                    $(el).data('dataurl', dataurl);

                    var map = $(el).data('map');
                    if (map) {
                        map.update(dataurl);
                    }
                });
            });
        });
    });
})(jQuery);
