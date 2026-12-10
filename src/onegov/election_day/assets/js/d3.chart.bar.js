//
// A bar chart with horizontal bars, optionally a vertical line to indicate
// a majority and hover effects.
//
(function(root, factory) {
  if (typeof module !== 'undefined' && typeof module.exports !== 'undefined') {
    module.exports = factory;
  } else {
    root.barChart = factory(root.d3);
  }
}(this, function(d3) {
    return function(params) {
        var data = {};
        var margin = {top: 20, right: 10, bottom: 20, left: 10};
        var height = 0;
        var width = 0;
        var interactive = false;
        var options = {
            barHeight: 24,
            barMargin: 2,
            fontSize: '14px',
            fontSizeSmall: '12px',
            fontFamily: 'sans-serif',
            colorActive: '#0571b0',
            colorInactive: '#999'
        };

        if (params) {
            if ('data' in params) data = params.data;
            if ('margin' in params) margin = params.margin;
            if ('interactive' in params) interactive = params.interactive;
            if ('width' in params) width = params.width;
            if ('options' in params) options = params.options;
        }

        var updateLabels = function(line) {
            line.each(function() {
                var box_width = this.querySelector('.bar').getBBox().width;
                var label_left = this.querySelector('.label .left');
                var label_right = this.querySelector('.label .right');
                if ((box_width-10) < label_left.getBBox().width) {
                    label_left.setAttribute('visibility', 'hidden');
                    label_right.setAttribute('visibility', 'visible');
                } else {
                    label_left.setAttribute('visibility', 'visible');
                    label_right.setAttribute('visibility', 'hidden');
                }
            });
        };

        var chart = function(container) {

            var svg = d3.select(container).append('svg')
                .attr('xmlns', 'http://www.w3.org/2000/svg')
                .attr('version', '1.1');

            // Try to read a default width from the container if none is given
            if ((typeof $ !== 'undefined') && !width) {
                width = $(container).width() - margin.left - margin.right;
            }

            if (data && data.results) {

                height = options.barHeight * data.results.length;

                svg.attr('width', width + margin.left + margin.right)
                    .attr('height', height + margin.top + margin.bottom);

                var canvas = svg.append('g')
                    .attr('transform', 'translate(' + margin.left + ',' + margin.top + ')');

                // Add a container for each line, which contains ...
                var line = canvas.selectAll('g')
                    .data(data.results)
                    .enter().append('g')
                    .attr('class', 'line')
                    .attr('transform', function(d, i) {return 'translate(0,' + i * options.barHeight + ')';});

                // ... the text to the left
                var name = line.append('text')
                    .attr('y', (options.barHeight - options.barMargin) / 2)
                    .attr('dy', '4')
                    .attr('class', 'name')
                    .text(function(d) { return d.text; })
                    .style('fill', function(d) {
                        return (d.class == 'active') ? '#000' : options.colorInactive;
                    })
                    .style('font-size', options.fontSize)
                    .style('font-family', options.fontFamily)
                    .style('text-anchor', 'end');

                // Adjust the offset & scale to give the text enough space
                var offset = d3.max(name[0], function(d) {return d.getBBox().width;}) || 0;
                var maximum = d3.max(data.results, function(d) { return d.value; }) || 0;
                if (data.results.every(function(d) { return d.percentage; })) {
                    maximum = Math.max(100, maximum);
                }
                var scale = d3.scale.linear()
                    .domain([0, Math.max(data.majority || 0, maximum)])
                    .range([0, Math.max(0, width - offset - 8)]);
                name.attr('x', offset);

                var background = line.append('rect')
                    .attr('class', 'bar-background')
                    .attr('x', offset + 5)
                    .attr('width', scale.range()[1])
                    .attr('height', options.barHeight - options.barMargin)
                    .attr('fill', '#e9ecef')
                    .attr('aria-hidden', 'true');

                // ... the bar on the right (blue, if active)
                var bar = line.append('rect')
                    .attr('x', offset + 5)
                    .attr('width', function(d) { return scale(d.value); })
                    .attr('height', options.barHeight - options.barMargin)
                    .attr('class', function(d) {
                        return 'bar ' + d.class;
                    })
                    .style('fill', function(d) {
                        if (d.color) return d.color;
                        return d.class == 'active' ? options.colorActive : options.colorInactive;
                    })
                    .style('opacity', function(d) {
                        return d.color && d.class != 'active' ? 0.4 : 1;
                    });

                // ... and the label (one text inside the bar, one outside)
                var label = line.append('g')
                    .attr('transform', function(d) {
                      return 'translate(' + (offset + scale(d.value)) + ',' + ((options.barHeight - options.barMargin) / 2 + 4) + ')';
                    })
                    .attr('class', 'label');
                label.append('text')
                    .attr('dx', -3)
                    .attr('class', 'left')
                    .text(function(d) {
                        var suffix = (!d.percentage) ? '' : '%';
                        return (!d.value2) ? d.value + suffix : d.value + suffix + ' / ' + (d.value2 || 0);
                    })
                    .style('font-size', options.fontSizeSmall)
                    .style('font-family', options.fontFamily)
                    .style('text-anchor', 'end')
                    .style('fill', '#FFF');
                label.append('text')
                    .attr('dx', 8)
                    .attr('class', 'right')
                    .text(function(d) {
                        var suffix = (!d.percentage) ? '' : '%';
                        return (!d.value2) ? d.value + suffix : d.value + suffix + ' / ' + (d.value2 || 0);
                    })
                    .style('font-size', options.fontSizeSmall)
                    .style('font-family', options.fontFamily)
                    .style('fill', '#495057');

                updateLabels(line);

                // Add a line to indicate the majority
                var majority_line = null;
                if (data.majority) {
                    var majority = data.majority;
                    majority_line = canvas.append('line')
                        .attr('x1', offset + 5 + scale(majority))
                        .attr('x2', offset + 5 + scale(majority))
                        .attr('y1', 0)
                        .attr('y2', options.barHeight * data.results.length)
                        .attr('stroke-width', 2)
                        .attr('stroke', '#333')
                        .style('stroke-dasharray', ('5, 5'));
                }

                // Fade-Effect on mouseover
                if (interactive) {
                    bar.on('mouseover', function(d) {
                        name.filter(function(s) { return s != d; })
                            .transition()
                            .duration(500)
                            .style('opacity', 0.3);
                        bar.filter(function(s) { return s == d; })
                            .transition()
                            .duration(500)
                            .style('opacity', 1.0);
                        bar.filter(function(s) { return s != d; })
                            .transition()
                            .duration(500)
                            .style('opacity', 0.1);
                        label.filter(function(s) { return s != d; })
                            .transition()
                            .duration(500)
                            .style('opacity', 0.1);
                    });
                    bar.on('mouseout', function(d) {
                        name.transition()
                            .duration(500)
                            .style('opacity', 1);
                        bar.transition()
                            .duration(500)
                            .style('opacity', function(d) {
                                return d.color && d.class != 'active' ? 0.4 : 1;
                            });
                        label.transition()
                            .duration(500)
                            .style('opacity', 1);
                    });
                }

                // Relayout on resize
                if (interactive) {

                    d3.select(window).on('resize.barchart', function() {
                        if (bar && label) {
                            // Resize
                            width = ($(container).width() - margin.left - margin.right);
                            scale.range([0, Math.max(0, width - offset - 8)]);

                            svg.attr('width', width + margin.left + margin.right);
                            background.attr('width', scale.range()[1]);
                            bar.attr('width', function(d) { return scale(d.value); });
                            label.attr('transform', function(d) {
                              return 'translate(' + (offset + scale(d.value)) + ',' + ((options.barHeight - options.barMargin) / 2 + 4) + ')';
                            });
                            updateLabels(line);

                            if (majority_line) {
                                majority_line.attr('x1', offset + 5 + scale(majority));
                                majority_line.attr('x2', offset + 5 + scale(majority));
                            }
                        }
                    });
                }
            }
            return chart;
        };

        chart.width = function() {
            return width + margin.left + margin.right;
        };

        chart.height = function() {
            return height + margin.top + margin.bottom;
        };

        return chart;
    };
}));
