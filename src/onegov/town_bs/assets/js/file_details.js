/*
    Behaviour of the file details, which are loaded into the row below a file.
*/

function getFileRow(fileId) {
    return $(document.getElementById('button-' + fileId)).closest('tr');
}

// A file consists of two rows, remove both once it has been deleted
document.addEventListener('htmx:afterRequest', function(event) {
    var fileId = event.detail.elt.getAttribute('data-delete-file');
    if (fileId && event.detail.successful) {
        getFileRow(fileId).next('tr').addBack().remove();
    }
});

// Uploading an existing file lists it again, only keep the newest entry.
// Otherwise the buttons in the details would update the wrong one.
$(document).on('process-common-nodes', function() {
    var newest = $('.upload-filelist .file-info').last().find('.collapse-toggle');
    if (newest.length) {
        $('[id="' + newest.attr('id') + '"]').not(newest).closest('tr').each(function() {
            $(this).next('tr').addBack().remove();
        });
    }
});

// The publication dates are saved on change, which reloads the details. Wait
// until the date is complete, otherwise the entered values would be lost:
// - while typing a year, the browser reports dates like 0002-12-31
// - an end time can't be saved without an end date
document.addEventListener('change', function(event) {
    var field = event.target;
    if (!field.closest('.publication-settings')) {
        return;
    }

    var incomplete = field.type === 'date' && field.value.charAt(0) === '0';
    if (field.name === 'end-hour') {
        incomplete = !field.form.elements['end-date'].value;
    }
    if (incomplete) {
        event.stopPropagation();
    }
}, true);

// The details are reloaded after renaming, show the new name in the row too
$(document).on('process-common-nodes', function(_e, elements) {
    $(elements).find('[data-file-name]').addBack('[data-file-name]').each(function() {
        getFileRow(this.getAttribute('data-file-id'))
            .find('.file-name').text(this.getAttribute('data-file-name'));
    });
});

// Confirm the rename dialog with enter
$(document).on('keydown', '[data-enter-clicks]', function(event) {
    if (event.key === 'Enter') {
        event.preventDefault();
        document.querySelector(this.getAttribute('data-enter-clicks')).click();
    }
});
