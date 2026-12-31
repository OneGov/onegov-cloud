/*
    Provides forms with the ability to show lists of fields so the user can
    add zero, one or many things at once without leaving the form.

    The type is taken from the class of the input, e.g. "many many-links". The
    input itself is hidden and holds the values as JSON.
*/

var MANY_TYPES = {
    'dates': [
        {name: 'date', type: 'date', required: true}
    ],
    'datetime-ranges': [
        {name: 'start', type: 'datetime-local', required: true},
        {name: 'end', type: 'datetime-local', required: true}
    ],
    'links': [
        {name: 'text', placeholder: 'Linktext'},
        {name: 'link', required: true, placeholder: 'https://www.example.ch'}
    ],
    'firebasetopics': [
        {name: 'text', required: true, suggestions: 'textOptions'},
        {name: 'link', required: true, suggestions: 'linkOptions'}
    ],
    'meeting-items': [
        {name: 'number'},
        {name: 'title'},
        {name: 'agenda_item', options: 'agenda_items'}
    ],
    'interest-ties': [
        {name: 'interest_tie', required: true},
        {name: 'category', required: true, options: 'categories'}
    ]
};

var ManyField = React.createClass({
    componentWillMount: function() {
        this.id = _.uniqueId('many-field-');
    },
    renderSelect: function(choices) {
        return (
            <select
                id={this.id}
                className="form-select"
                defaultValue={this.props.value}
                onChange={this.props.onChange}
            >
                <option value="">...</option>
                {
                    _.map(choices, function(label, value) {
                        return <option key={value} value={value}>{label}</option>;
                    })
                }
            </select>
        );
    },
    renderInput: function(suggestions) {
        var field = this.props.field;
        var placeholders = this.props.data.placeholders || {};

        return (
            <input
                id={this.id}
                type={field.type || 'text'}
                className="form-control"
                defaultValue={this.props.value}
                onChange={this.props.onChange}
                // the floating label needs a placeholder, even an empty one
                placeholder={placeholders[field.name] || field.placeholder || ' '}
                list={suggestions.length ? this.id + '-list' : null}
            />
        );
    },
    render: function() {
        var field = this.props.field;
        var data = this.props.data;
        var suggestions = field.suggestions && data[field.suggestions] || [];

        return (
            <div className="form-floating">
                {
                    field.options
                        ? this.renderSelect(data[field.options])
                        : this.renderInput(suggestions)
                }
                <label htmlFor={this.id}>
                    <span className="label-text">{data.labels[field.name]}</span>
                    {field.required && <span className="label-required"> *</span>}
                </label>
                {
                    suggestions.length > 0 &&
                        <datalist id={this.id + '-list'}>
                            {
                                suggestions.map(function(option) {
                                    return <option key={option} value={option} />;
                                })
                            }
                        </datalist>
                }
            </div>
        );
    }
});

var ManyFields = React.createClass({
    getInitialState: function() {
        var values = this.props.data.values || [];

        return {
            rows: (values.length ? values : [{}]).map(this.createRow)
        };
    },
    componentDidMount: function() {
        this.createIcons();
    },
    componentDidUpdate: function() {
        this.createIcons();
        this.props.onChange(_.pluck(this.state.rows, 'value').filter(this.isFilled));
    },
    createIcons: function() {
        lucide.createIcons({root: ReactDOM.findDOMNode(this)});
    },
    createRow: function(value) {
        var empty = _.object(this.props.fields.map(function(field) {
            return [field.name, ''];
        }));

        // the key keeps the inputs with their row if another one is removed
        return {key: _.uniqueId('row-'), value: _.extend(empty, value)};
    },
    isFilled: function(value) {
        return this.props.fields.some(function(field) {
            return value[field.name];
        });
    },
    handleAdd: function() {
        this.setState({rows: this.state.rows.concat(this.createRow({}))});
    },
    handleRemove: function(key) {
        this.setState({
            rows: this.state.rows.filter(function(row) {
                return row.key !== key;
            })
        });
    },
    handleChange: function(key, name, e) {
        var change = _.object([[name, e.target.value]]);

        this.setState({
            rows: this.state.rows.map(function(row) {
                return row.key === key
                    ? {key: key, value: _.extend({}, row.value, change)}
                    : row;
            })
        });
    },
    renderRow: function(row) {
        var self = this;
        var data = this.props.data;

        return (
            <div key={row.key} className="mb-sm">
                <div className="d-flex align-items-center gap-sm">
                    <div className="row g-sm flex-grow-1">
                        {
                            this.props.fields.map(function(field) {
                                return (
                                    <div key={field.name} className="col-12 col-md">
                                        <ManyField
                                            field={field}
                                            data={data}
                                            value={row.value[field.name]}
                                            onChange={self.handleChange.bind(self, row.key, field.name)}
                                        />
                                    </div>
                                );
                            })
                        }
                    </div>
                    {
                        this.state.rows.length > 1 &&
                            <button
                                type="button"
                                className="btn btn-ghost p-sm lh-1"
                                title={data.labels.remove}
                                aria-label={data.labels.remove}
                                onClick={this.handleRemove.bind(this, row.key)}
                            >
                                <i data-lucide="trash-2" aria-hidden="true" />
                            </button>
                    }
                </div>
                {row.value.error && <small className="error">{row.value.error}</small>}
            </div>
        );
    },
    render: function() {
        return (
            <div className="many-fields">
                {this.state.rows.map(this.renderRow)}
                <button
                    type="button"
                    className="btn btn-sm btn-outline-primary d-inline-flex align-items-center gap-xs"
                    onClick={this.handleAdd}
                >
                    <i data-lucide="plus" aria-hidden="true" />
                    <span>{this.props.data.labels.add}</span>
                </button>
            </div>
        );
    }
});

jQuery.fn.many = function() {
    return this.each(function() {
        var target = $(this);
        var type = _.find(_.keys(MANY_TYPES), function(name) {
            return target.hasClass('many-' + name);
        });

        if (!type || !target.val()) {
            return;
        }

        var data = JSON.parse(target.val());
        var wrapper = $('<div class="many-wrapper">').insertAfter(target);

        // form_dependencies.js must not show the input again
        target.attr('data-always-hidden', '').hide();
        target.siblings('label').addClass('d-none');

        ReactDOM.render(
            <ManyFields
                fields={MANY_TYPES[type]}
                data={data}
                onChange={function(values) {
                    target.val(JSON.stringify(_.extend({}, data, {values: values})));
                }}
            />,
            wrapper.get(0)
        );
    });
};

$(document).ready(function() {
    $('.many').many();
});
