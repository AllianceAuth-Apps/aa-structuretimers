/* Return true when the page has a dark background.
Not all dark AA themes set data-bs-theme, so we check the actual color. */
function isDarkTheme() {
    const rgb = getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g);
    const [red, green, blue] = rgb.map(Number);
    return 0.299 * red + 0.587 * green + 0.114 * blue < 128;
}

/* Make the look of a normal form field available to the Select2 styles.
Field colors differ between AA themes and have no common CSS variables. */
function shareFieldStyle(field) {
    const style = getComputedStyle(field);
    const root = document.documentElement.style;
    root.setProperty('--field-color', style.color);
    root.setProperty('--field-bg', style.backgroundColor);
    root.setProperty('--field-border-color', style.borderTopColor);
    root.setProperty('--field-shadow', style.boxShadow);
}

$(document).ready(function () {
    shareFieldStyle(document.getElementById('timer-date-field'));

    const elem = document.getElementById('dataExport');
    const select2SolarSystemsUrl = elem.getAttribute('data-select2SolarSystemsUrl');
    const select2StructureTypesUrl = elem.getAttribute('data-select2StructureTypesUrl');
    const myTheme = "bootstrap-5";
    const datetimepickerTheme = isDarkTheme() ? 'dark' : 'default';
    let languageCode = JSON.parse(document.getElementById('language-code-data').textContent);

    // mapping of language codes from Django to datetimepicker widget
    if (languageCode === "zh-hans") {
        languageCode = "zh";
    }

    $('.select2-solar-systems').select2({
        ajax: {
            url: select2SolarSystemsUrl,
            dataType: 'json'
        },
        theme: myTheme,
        minimumInputLength: 2,
        placeholder: "Enter name of solar system"
    });

    $('.select2-structure-types').select2({
        ajax: {
            url: select2StructureTypesUrl,
            dataType: 'json'
        },
        theme: myTheme,
        minimumInputLength: 2,
        placeholder: "Enter name of structure type"
    });

    $('.select2-render').select2({
        theme: myTheme
    });

    $.datetimepicker.setLocale(languageCode);
    $('#timer-date-field').datetimepicker({ format: 'Y-m-d H:i', theme: datetimepickerTheme });

    // Clear date field when time-remaining fields are used and vice versa
    $('.timer-time-remaining-field').change(function () {
        $('#timer-date-field').val('');
    });

    $('#timer-date-field').change(function () {
        $('.timer-time-remaining-field').val('');
    });
});
