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

/* Return the URL to preview, or an empty string when the value is no http(s) URL. */
function previewImageUrl(value) {
    const url = value.trim();
    return /^https?:\/\/\S+$/i.test(url) ? url : '';
}

/* Show a preview of the image a URL points to.
Returns a function to call with the field's value. URLs are loaded after a delay,
so that half-typed URLs are not loaded. Hosts can block their images on other
sites, so a failed load is only shown as a hint. */
function createImagePreview(image, message, delay) {
    let timer = null;
    let lastUrl = '';

    function show(state) {
        image.classList.toggle('d-none', state !== 'loaded');
        message.classList.toggle('d-none', state !== 'failed');
    }

    image.addEventListener('load', () => show('loaded'));
    image.addEventListener('error', () => {
        if (image.getAttribute('src')) {
            show('failed');
        }
    });

    return function update(value) {
        const url = previewImageUrl(value);
        if (url === lastUrl) {
            return;
        }
        lastUrl = url;
        clearTimeout(timer);
        if (!url) {
            show('empty');
            image.removeAttribute('src');
            return;
        }
        // Browsers fire no new load event for the same URL, so keep what is shown.
        timer = setTimeout(() => {
            if (image.getAttribute('src') !== url) {
                show('empty');
                image.src = url;
            }
        }, delay);
    };
}

/* Add the image preview below the details image field. */
function setupImagePreview(field, failedText, altText) {
    const image = document.createElement('img');
    image.className = 'img-thumbnail mt-2 d-none';
    image.style.maxHeight = '200px';
    image.alt = altText;
    const message = document.createElement('div');
    message.className = 'form-text text-warning d-none';
    message.textContent = failedText;
    field.parentElement.append(image, message);

    const update = createImagePreview(image, message, 500);
    field.addEventListener('input', () => update(field.value));
    update(field.value);
}

$(document).ready(function () {
    shareFieldStyle(document.getElementById('timer-date-field'));

    const elem = document.getElementById('dataExport');
    const select2SolarSystemsUrl = elem.getAttribute('data-select2SolarSystemsUrl');
    const select2StructureTypesUrl = elem.getAttribute('data-select2StructureTypesUrl');
    setupImagePreview(
        document.getElementById('id_details_image_url'),
        elem.getAttribute('data-imagePreviewFailedText'),
        elem.getAttribute('data-imagePreviewAltText')
    );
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
