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

// The details are reloaded after renaming, show the new name in the row too
$(document).on('process-common-nodes', function(_e, elements) {
    $(elements).find('[data-file-name]').addBack('[data-file-name]').each(function() {
        getFileRow(this.getAttribute('data-file-id'))
            .children('td').first().text(this.getAttribute('data-file-name'));
    });
});

// Confirm the rename dialog with enter
$(document).on('keydown', '[data-enter-clicks]', function(event) {
    if (event.key === 'Enter') {
        event.preventDefault();
        document.querySelector(this.getAttribute('data-enter-clicks')).click();
    }
});
