document.addEventListener("DOMContentLoaded", function () {
    preventNumberInputScroll();
    handleBulkAddCommission();
    handleAttendanceFormSync();
    handleParliamentarianCounter();
});


function preventNumberInputScroll() {
  document.addEventListener("wheel", function (event) {
    if (event.target instanceof HTMLInputElement &&
        event.target.type === "number") {
      event.preventDefault();
    }
  }, { passive: false });
}


function handleBulkAddCommission() {
    // Sync the displayed parliamentarian checkboxes with the selected
    // commission. Hides checkboxes for parliamentarians not in the
    // commission.

  const url = window.location.href;
  if (
    !url.includes('new-commission-bulk')
    && !url.includes('new-file-study-bulk')
  ) {
    return;
  }

  const commissionSelect = document.getElementById("commission_id");
  const parliamentarianList = document.getElementById("parliamentarian_id");

  // Store all parliamentarians by commission
  let commissionParliamentarians = {};
  let isInitialLoad = true;
  fetchCommissionMembers()
    .then((data) => {
      commissionParliamentarians = data;
      // Filter commission options to only show those with parliamentarians
      filterCommissionOptions();
      // Initial update based on selected commission
      if (commissionSelect.value) {
        updateParliamentarians(commissionSelect.value);
      }
      isInitialLoad = false;
    })
    .catch((error) => {
      console.error("DEBUG: Fetch error:", error);
    });

  // NOTE: The "chosen" library is a jQuery plugin. It hides the original
  // <select> element and creates a custom, styled dropdown. When we make a
  // selection, the plugin triggers a change event on the original, hidden
  // element using jQuery's internal event system. A vanilla JavaScript
  // attempt (addEventListener, event delegation) won't cut it here.
  $(commissionSelect).on("change", function () {
    updateParliamentarians(this.value);
  });

  function filterCommissionOptions() {
    // Hide commission options that have no parliamentarians
    const commissionOptions = commissionSelect.querySelectorAll('option');
    let firstValidCommission = null;

    commissionOptions.forEach((option) => {
      // Skip the empty/placeholder option
      if (!option.value) {
        return;
      }

      const commissionId = option.value;
      const parliamentarians = commissionParliamentarians[commissionId] || [];

      // Hide commissions with no parliamentarians
      if (parliamentarians.length === 0) {
        option.style.display = 'none';
        option.disabled = true;
      } else if (!firstValidCommission) {
        firstValidCommission = commissionId;
      }
    });

    // If the selected commission is not in the data, default to first valid
    if (
      commissionSelect.value
      && !(commissionParliamentarians[commissionSelect.value] || []).length
    ) {
      commissionSelect.value = firstValidCommission || '';
    }

    // Update the chosen dropdown to reflect changes
    $(commissionSelect).trigger('chosen:updated');
  }

  function updateParliamentarians(commissionId) {

    // A form re-rendered after a failed submit carries the user's selection
    const submitted = new Set(isInitialLoad ? Array.from(
      parliamentarianList.querySelectorAll('input[type="checkbox"]:checked'),
      (checkbox) => checkbox.value
    ) : []);

    // Hide all existing checkboxes first
    const allCheckboxes = parliamentarianList.querySelectorAll('li');

    allCheckboxes.forEach((li) => {
      li.style.display = 'none';
      const checkbox = li.querySelector('input[type="checkbox"]');
      if (checkbox) {
        checkbox.checked = false;
      }
    });

    if (!commissionId) {
      return;
    }

    const parliamentarians = commissionParliamentarians[commissionId] || [];

    parliamentarians.forEach((parliamentarian) => {
      // Find the existing checkbox for this parliamentarian
      const existingCheckbox = parliamentarianList.querySelector(`input[value="${parliamentarian.id}"]`);

      if (existingCheckbox) {
        const li = existingCheckbox.closest('li');
        if (li) {
          li.style.display = 'block';
          if (submitted.size) {
            existingCheckbox.checked = submitted.has(parliamentarian.id);
          } else if (url.includes('new-commission-bulk')) {
            // Only check for commission bulk forms, not file study bulk forms
            existingCheckbox.checked = true;
          }
          if (!isInitialLoad) {
            li.classList.add("animate-in");
          }
        }
      }
    });
  }
}


function handleParliamentarianCounter() {
    if (!window.location.href.includes('/new-bulk')) {
        return;
    }

    var $list = $('#parliamentarian_id');
    if (!$list.length || !$list.is('ul')) {
        return;
    }

    var $counter = $('<li><strong></strong></li>');
    $list.prepend($counter);

    function update() {
        var $boxes = $list.find("input[type='checkbox']");
        var total = $boxes.length;
        var checked = $boxes.filter(':checked').length;
        $counter.find('strong').text(checked + ' / ' + total);
    }

    update();
    $list.on('change', 'input[type="checkbox"]', update);
}



function fetchCommissionMembers() {
  const baseUrl = window.location.href.split("/").slice(0, -2).join("/");
  const url = new URL(
    `${baseUrl}/commissions/commissions-parliamentarians-json`
  );
  const runId = new URLSearchParams(window.location.search)
    .get('settlement_run_id');
  if (runId) {
    url.searchParams.set('settlement_run_id', runId);
  }
  return fetch(url).then((response) => response.json());
}


function restrictSelectOptions(select, allowedValues) {
  // Hides options not in allowedValues; null shows all options
  let cleared = false;
  const remaining = [];
  select.querySelectorAll('option').forEach((option) => {
    const allowed = !allowedValues || !option.value
      || allowedValues.includes(option.value);
    option.style.display = allowed ? '' : 'none';
    option.disabled = !allowed;
    if (!allowed && option.selected) {
      option.selected = false;
      cleared = true;
    }
    if (allowed && option.value) {
      remaining.push(option);
    }
  });
  if (cleared && !select.multiple) {
    // auto-select a lone remaining option, otherwise clear the field
    select.value = remaining.length === 1 ? remaining[0].value : '';
  }
  $(select).trigger('chosen:updated');
}


function handleAttendanceFormSync() {
    // Prevent invalid combinations in dependent dropdowns

    // Applies to *single* attendance form only.
   if (!window.location.href.includes('attendences/new')) {
        return;
    }

  const commissionSelect = document.getElementById("commission_id");
  const parliamentarianSelect = document.getElementById("parliamentarian_id");

  // Only proceed if both elements exist (not all forms have both)
  if (!commissionSelect || !parliamentarianSelect
      || parliamentarianSelect.tagName !== 'SELECT') {
    return;
  }

  // Store commission->parliamentarians and parliamentarian->commissions
  let commissionParliamentarians = {};
  let parliamentarianCommissions = {};
  let loaded = false;

  fetchCommissionMembers()
    .then((data) => {
      commissionParliamentarians = data;

      // Build reverse mapping: parliamentarian -> commissions
      Object.keys(data).forEach((commissionId) => {
        data[commissionId].forEach((parliamentarian) => {
          if (!parliamentarianCommissions[parliamentarian.id]) {
            parliamentarianCommissions[parliamentarian.id] = [];
          }
          parliamentarianCommissions[parliamentarian.id].push(commissionId);
        });
      });
      loaded = true;
      if (commissionSelect.value) {
        filterParliamentariansByCommission(commissionSelect.value);
      }
    })
    .catch((error) => {
      console.error("DEBUG: Fetch error:", error);
    });

  // Commission change -> filter parliamentarians
  $(commissionSelect).on("change", function () {
    filterParliamentariansByCommission(this.value);
  });

  // Parliamentarian change -> filter commissions
  $(parliamentarianSelect).on("change", function () {
    filterCommissionsByParliamentarian(this.value);
  });

  function filterParliamentariansByCommission(commissionId) {
    if (!loaded) {
      return;
    }
    restrictSelectOptions(
      parliamentarianSelect,
      commissionId
        ? (commissionParliamentarians[commissionId] || [])
          .map((p) => p.id.toString())
        : null
    );
  }

  function filterCommissionsByParliamentarian(parliamentarianId) {
    if (!loaded) {
      return;
    }
    restrictSelectOptions(
      commissionSelect,
      parliamentarianId
        ? parliamentarianCommissions[parliamentarianId] || []
        : null
    );
  }
}
