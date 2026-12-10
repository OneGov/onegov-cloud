var appendSvgDownloadLink = function(target, data, title, text) {
    if (data) {
        $(target).append(
            $('<a>')
            .attr('class', 'svg-download')
            .attr('href-lang', 'image/svg+xml')
            .attr('href', 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(data))))
            .attr('download', title + '.svg')
            .text(text)
            .prepend(
                $('<i>')
                .attr('class', 'fa fa-download')
            )
        );
    }
};

var appendEmbedCode = function(target, width, height, source, title) {
    var template = document.getElementById('embed-code-template');
    var widget = template.content.firstElementChild.cloneNode(true);
    var toggle = widget.querySelector('button');
    toggle.title = title;
    toggle.setAttribute('aria-label', title);
    toggle.dataset.embedCode = [
        '<iframe',
        '  src="' + _.escape(source) + '"',
        '  width="' + width + '"',
        '  height="' + height + '"',
        '  scrolling="no"',
        '  frameborder="0">',
        '</iframe>'
    ].join('\n');

    target.prepend(widget);
};

$(function() {
    var modal = document.getElementById('embed-modal');
    if (!modal) {
        return;
    }
    var code = modal.querySelector('textarea');
    var status = modal.querySelector('[role="status"]');
    modal.addEventListener('show.bs.modal', function(event) {
        modal.querySelector('.modal-title').textContent = event.relatedTarget.title;
        code.value = event.relatedTarget.dataset.embedCode;
        status.textContent = '';
    });

    function selectCode() {
        code.focus();
        code.select();
        status.textContent = status.dataset.selected;
    }

    modal.querySelector('#copy-embed-code').addEventListener('click', function() {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(code.value).then(function() {
                status.textContent = status.dataset.copied;
            }, selectCode);
        } else {
            selectCode();
        }
    });
});
