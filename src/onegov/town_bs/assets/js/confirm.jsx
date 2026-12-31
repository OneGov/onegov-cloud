/*
    This module will scan the page for links, buttons and forms that have
    a data-confirm attribute (*). It will then intercept all clicks/submits
    on these elements and show a bootstrap modal with the
    data-confirm text above yes/no buttons.

    * Note that currently, only links are actually implemented.

    The click will then only be bubbled up if the yes button was clicked.

    A link that wants to use the confirmation dialog must be written like this:

    <a class="confirm"
       data-confirm="Do you really want to?"
       data-confirm-yes="Yes I do"
       data-confirm-no="Cancel"
       i18n:attributes="data-confirm;data-confirm-yes;data-confirm-no">Link</a>
*/

/*
    Renders the bootstrap modal. Takes question, extra, items, yes and no as
    options. If there's no 'yes' only the 'no' button is shown (to inform the
    user why some action can't be taken).

    Long lists of items have to be scrolled to the end before the yes button
    can be clicked.
*/
var Confirmation = React.createClass({
    getInitialState: function() {
        return {mustScroll: false};
    },

    // can only be measured once the modal is visible
    checkScroll: function() {
        var list = this.refs.list;
        if (list) {
            this.setState({
                mustScroll: list.scrollHeight - list.scrollTop - list.clientHeight >= 5
            });
        }
    },

    render: function() {
        return (
            <div className="modal fade" tabIndex="-1" role="alertdialog" aria-modal="true" aria-label={this.props.question}>
                <div className="modal-dialog">
                    <div className="modal-content">
                        <div className="modal-header">
                            <h1 className="modal-title fs-lg">{this.props.question}</h1>
                        </div>
                        <div className="modal-body">
                            {this.props.extra && <p>{this.props.extra}</p>}
                            {this.props.items &&
                                <div ref="list" onScroll={this.checkScroll}
                                    className="overflow-auto border rounded p-md mb-md" style={{maxHeight: '40vh'}}>
                                    {this.props.items}
                                </div>
                            }
                            {this.state.mustScroll &&
                                <p className="text-danger fst-italic">{this.props.scrollHint}</p>
                            }
                        </div>
                        <div className="modal-footer">
                            <button type="button" className="btn btn-sm btn-outline-primary no" data-bs-dismiss="modal">
                                {this.props.no}
                            </button>
                            {this.props.yes &&
                                <button type="button" className="btn btn-sm btn-primary yes" disabled={this.state.mustScroll}>
                                    {this.props.yes}
                                </button>
                            }
                        </div>
                    </div>
                </div>
            </div>
        );
    }
});

/*
    Actually shows the confirmation and handles the clicks on it.

    When 'no' is clicked, the window closes.

    When 'yes' is clicked, the window closes and the handle_yes function
    is invoked.
*/
var show_confirmation = function(question, yes, no, extra, items, scrollHint,
    handle_yes) {
    var container = $('<div>').appendTo('body');
    var confirm = ReactDOM.render(
        <Confirmation
            question={question} yes={yes} no={no} extra={extra}
            items={items} scrollHint={scrollHint}
        />,
        container.get(0)
    );
    var confirm_el = $(ReactDOM.findDOMNode(confirm));
    var modal = new bootstrap.Modal(confirm_el.get(0));
    var stacked = $('.modal.show').length > 0;
    var opener = document.activeElement;

    confirm_el.find('.yes').click(function() {
        handle_yes();
        modal.hide();
    });
    confirm_el.on('shown.bs.modal', function() {
        confirm.checkScroll();
        confirm_el.find('.modal-footer button').last().focus();
    });
    confirm_el.on('hidden.bs.modal', function() {
        modal.dispose();
        ReactDOM.unmountComponentAtNode(container.get(0));
        container.remove();
        opener.focus();
    });

    modal.show();

    // the backdrop has to cover the modal the confirmation was opened from
    if (stacked) {
        $('.modal-backdrop').last().css('z-index', 1056);
        confirm_el.css('z-index', 1057);
    }
};

/*
    Takes an element, an event ('click', or 'submit') and a handler.

    The handler will be injected at the front of the event queue, so it
    will get called first. If the handler returns false, the rest of the
    handlers will not be called. If true, they will be invoked in their
    original order (just like the browser does it).

*/
var intercept = function(element, event, handler) {
    var el = $(element);

    if (el.data('is-intercepted')) {
        return;
    }

    var existing_events = ($._data(element, 'events') || {})[event] || [];
    var existing_handlers = _.map(existing_events, _.property('handler'));

    var new_handler = function(e) {
        var that = $(this);

        var on_confirm = function() {

            // no associated handler => follow the href
            if (existing_handlers.length === 0 && typeof el.attr('href') !== 'undefined') {
                window.location = el.attr('href');
            }

            // associated handlers -> trigger them
            _.each(existing_handlers, function(existing_handler) {
                existing_handler.call(that, e);
            });
        };
        handler.call(that, e, on_confirm);
    };

    el.unbind(event);
    el[event](new_handler);
    el.data('is-intercepted', true);
};

function renderList(nodes) {
    if (!nodes || !nodes.length) return null;
    return (
        <ul className="mb-0">
            {nodes.map((node, idx) => (
                <li key={idx}>
                    {node.title}
                    {renderList(node.children)}
                </li>
            ))}
        </ul>
    );
}


// handles the click on the link (or other elements)
var handle_confirmation = function(e, on_confirm) {
    var question = $(this).data('confirm');
    var yes = $(this).data('confirm-yes');
    var no = $(this).data('confirm-no');
    var extra = $(this).data('confirm-extra');
    var items = $(this).data('confirm-items');
    items = renderList(items);
    var scrollHint = $(this).data('scroll-hint');

    show_confirmation(question, yes, no, extra, items, scrollHint, on_confirm);

    e.preventDefault();
};

// sets up a confirmation link with the dialog
jQuery.fn.confirmation = function() {
    return this.each(function() {
        intercept(this, 'click', handle_confirmation);

        // links which send a request have no href, which means that they
        // can't be reached with the keyboard
        if (!this.hasAttribute('href') && !this.hasAttribute('tabindex')) {
            $(this).attr({role: 'button', tabindex: 0}).on('keydown', function(e) {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    this.click();
                }
            });
        }
    });
};

// hooks the targeted elements up
$(document).on('process-common-nodes', function(_e, elements) {
    $(elements).find('a.confirm').confirmation();
});

$(document).ready(function() {
    $('a.confirm').confirmation();
});

// content loaded by htmx (e.g. the form dialog) is unknown to intercooler
document.addEventListener('htmx:afterSwap', function(event) {
    $(event.detail.target).find('a.confirm').each(function() {
        Intercooler.processNodes($(this));
        setupRedirectAfter($(this));
        $(this).confirmation();
    });
});
