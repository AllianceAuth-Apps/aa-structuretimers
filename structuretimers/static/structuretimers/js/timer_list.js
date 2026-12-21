const MS_PER_MINUTE = 60 * 1000;

/* return duration as countdown string */
function durationToCountdownStr(duration) {
    let out = "";
    if (duration.years()) {
        out += duration.years() + "y ";
    }
    if (duration.months()) {
        out += duration.months() + "mo ";
    }
    if (duration.days()) {
        out += duration.days() + "d ";
    }
    return out + duration.hours() + "h " + duration.minutes() + "m";
}

/* eve clock and timer countdown feature.
The clock is only written when its text changes. */
function updateClock() {
    const clock = document.getElementById("current-time");
    const text = moment().utc().format("HH:mm");
    if (clock.innerHTML !== text) {
        clock.innerHTML = text;
    }
}

/* return countdown to given date as string.
Minutes are rounded up, so the countdown never shows 0m before it elapses. */
function dateToCountdownStr(date) {
    const remainingMs = moment(date).utc() - moment();
    if (remainingMs <= 0) {
        return "ELAPSED";
    }
    const roundedMs = Math.ceil(remainingMs / MS_PER_MINUTE) * MS_PER_MINUTE;
    return durationToCountdownStr(moment.duration(roundedMs, "milliseconds"));
}

/* return local time and countdown string to given date as HTML*/
function localTimeOutputHtml(date) {
    return moment(date).format("ddd @ LT") + "<br>" + dateToCountdownStr(date);
}

/* render the local time column.
Sorting uses the date, because the shown text starts with the weekday. */
function renderLocalTime(data, type) {
    if (type === "sort") {
        return data;
    }
    return localTimeOutputHtml(data);
}

/* mark the table row of a passed or important timer */
function markTimerRow(row, data) {
    if (data["is_passed"]) {
        row.classList.add("timer-passed");
    } else if (data["is_important"]) {
        row.classList.add("timer-important");
    }
}

function createVisibleColumDef(idxStart) {
    return {
        visible: false,
        targets: [
            idxStart,
            idxStart + 1,
            idxStart + 2,
            idxStart + 3,
            idxStart + 4,
            idxStart + 5,
            idxStart + 6,
            idxStart + 7,
        ],
    };
}

function createFilterDropDown(
    idxStart,
    hasPermOPSEC,
    titleSolarSystem,
    titleRegion,
    titleStructureType,
    titleTimerType,
    titleObjective,
    titleVisibility,
    titleOwner
) {
    var obj = {
        columns: [
            {
                idx: idxStart,
                title: titleSolarSystem,
            },
            {
                idx: idxStart + 1,
                title: titleRegion,
            },
            {
                idx: idxStart + 2,
                title: titleStructureType,
            },
            {
                idx: idxStart + 3,
                title: titleTimerType,
            },
            {
                idx: idxStart + 4,
                title: titleObjective,
            },
            {
                idx: idxStart + 5,
                title: titleVisibility,
            },
            {
                idx: idxStart + 6,
                title: titleOwner,
                maxWidth: "12em",
            },
        ],
        bootstrap: true,
        bootstrap_version: 5,
        autoSize: false,
    };
    if (hasPermOPSEC) {
        obj.columns.push({
            idx: idxStart + 7,
            title: "OPSEC",
        });
    }
    return obj;
}

/* load the details of the timer of the clicked button into the details modal */
function handleTimerDetailsModal(getTimerDataUrl) {
    $("#modalTimerDetails").on("show.bs.modal", function (event) {
        const timer_pk = $(event.relatedTarget).data("timerpk");

        $("#modalLoadError").html("");
        $("#modalContent").hide();
        $("#modal_div_spinner").show();
        $("#modalContent").load(
            getTimerDataUrl.replace("pk_dummy", timer_pk),
            function (responseText, textStatus, req) {
                $("#modal_div_spinner").hide();
                $("#modalContent").show();
                if (textStatus == "error") {
                    console.log(req);
                    $("#modalLoadError").html(
                        '<p class="text-danger">An unexpected error occured: ' +
                            req.status +
                            " " +
                            req.statusText +
                            '</p><p class="text-danger">' +
                            "Please close this window and try again.</p>"
                    );
                }
            }
        );
    });
}

const LOCAL_TIME_COLUMN_IDX = 1;

/* last countdown shown for the data of a row */
const shownCountdowns = new WeakMap();

/* redraw the countdowns of all timers in the table, which have not passed.
Only the countdown cell is updated, because rebuilding a whole row
makes the browser reload its images.
A cell is only written when its countdown changes, which is once a minute. */
function updateTimers(table) {
    table.rows().every(function () {
        const d = this.data();
        if (d["is_passed"]) {
            return;
        }
        const countdown = dateToCountdownStr(d["date"]);
        if (shownCountdowns.get(d) === countdown) {
            return;
        }
        shownCountdowns.set(d, countdown);
        table.cell(this.index(), LOCAL_TIME_COLUMN_IDX).data(d["date"]);
        if (countdown === "ELAPSED") {
            markRowAsPassed(table.row(this.index()).node(), d);
        }
    });
}

/* mark the row of a timer which elapsed while the page is open,
like the server does on the next reload */
function markRowAsPassed(row, data) {
    data["is_passed"] = true;
    row.classList.remove("timer-important");
    markTimerRow(row, data);
}

/* show the timer of the clicked menu entry in the delete modal */
function handleDeleteTimerModal() {
    $("#modalDeleteTimer").on("show.bs.modal", function (event) {
        const button = $(event.relatedTarget);
        $("#formDeleteTimer").attr("action", button.data("url"));
        $("#deleteTimerName").text(button.data("name"));
    });
}

$(document).ready(function () {
    /* retrieve generated data from HTML page */
    const elem = document.getElementById("dataExport");
    const listDataCurrentUrl = elem.getAttribute("data-listDataCurrentUrl");
    const listDataPastUrl = elem.getAttribute("data-listDataPastUrl");
    const listDataTargetUrl = elem.getAttribute("data-listDataTargetUrl");
    const getTimerDataUrl = elem.getAttribute("data-getTimerDataUrl");
    const titleSolarSystem = elem.getAttribute("data-titleSolarSystem");
    const titleRegion = elem.getAttribute("data-titleRegion");
    const titleStructureType = elem.getAttribute("data-titleStructureType");
    const titleTimerType = elem.getAttribute("data-titleTimerType");
    const titleObjective = elem.getAttribute("data-titleObjective");
    const titleOwner = elem.getAttribute("data-titleOwner");
    const titleVisibility = elem.getAttribute("data-titleVisibility");
    const hasPermOPSEC = elem.getAttribute("data-hasPermOPSEC") == "True";
    const dataTablesPageLength = Number(
        elem.getAttribute("data-dataTablesPageLength")
    );
    const dataTablesPaging =
        elem.getAttribute("data-dataTablesPaging") == "True";
    const tabId = elem.getAttribute("data-tabId");

    /* activate selected tab */
    $('button[data-bs-target="#' + tabId + '"]').tab("show");

    handleTimerDetailsModal(getTimerDataUrl);
    handleDeleteTimerModal();

    /* build dataTables */
    let columns = [
        {
            data: "date",
            render: function (data, type, row) {
                return moment(data).utc().format("YYYY-MM-DD HH:mm");
            },
        },
        {
            data: "local_time",
            render: renderLocalTime,
        },
        { data: "location" },
        {
            data: "distance",
            render: {
                _: "display",
                sort: "sort",
            },
        },
        { data: "structure_details" },
        { data: "owner" },
        { data: "name_objective" },
        { data: "actions" },

        /* hidden columns */
        { data: "system_name" },
        { data: "region_name" },
        { data: "structure_type_name" },
        { data: "timer_type_name" },
        { data: "objective_name" },
        { data: "visibility" },
        { data: "owner_name" },
        { data: "opsec_str" },
    ];
    let lengthMenu = [
        [10, 25, 50, 100, -1],
        [10, 25, 50, 100, "All"],
    ];
    let idxStart = 8;
    let columnDefs = [
        { sortable: false, searchable: false, targets: [idxStart - 1] },
        createVisibleColumDef(idxStart),
    ];

    $("#tbl_timers_past").DataTable({
        ajax: {
            url: listDataPastUrl,
            dataSrc: "",
            cache: false,
        },
        columns: columns,
        order: [[0, "desc"]],
        lengthMenu: lengthMenu,
        paging: dataTablesPaging,
        pageLength: dataTablesPageLength,
        filterDropDown: createFilterDropDown(
            idxStart,
            hasPermOPSEC,
            titleSolarSystem,
            titleRegion,
            titleStructureType,
            titleTimerType,
            titleObjective,
            titleVisibility,
            titleOwner
        ),
        columnDefs: columnDefs,
    });
    $("#tbl_preliminary").DataTable({
        ajax: {
            url: listDataTargetUrl,
            dataSrc: "",
            cache: false,
        },
        columns: [
            { data: "location" },
            {
                data: "distance",
                render: {
                    _: "display",
                    sort: "sort",
                },
            },
            { data: "structure_details" },
            { data: "owner" },
            { data: "name_objective" },
            {
                data: "last_updated_at",
                render: function (data, type, row) {
                    return moment(data).utc().format("YYYY-MM-DD HH:mm");
                },
            },
            { data: "actions" },
            /* hidden columns */
            { data: "system_name" },
            { data: "region_name" },
            { data: "structure_type_name" },
            { data: "timer_type_name" },
            { data: "objective_name" },
            { data: "visibility" },
            { data: "owner_name" },
            { data: "opsec_str" },
        ],
        order: [[5, "desc"]],
        lengthMenu: lengthMenu,
        paging: dataTablesPaging,
        pageLength: dataTablesPageLength,
        columnDefs: [
            { sortable: false, searchable: false, targets: [6] },
            createVisibleColumDef(7),
        ],
        createdRow: markTimerRow,
        filterDropDown: createFilterDropDown(
            7,
            hasPermOPSEC,
            titleSolarSystem,
            titleRegion,
            titleStructureType,
            titleTimerType,
            titleObjective,
            titleVisibility,
            titleOwner
        ),
    });
    const table_current = $("#tbl_timers_current").DataTable({
        ajax: {
            url: listDataCurrentUrl,
            dataSrc: "",
            cache: false,
        },
        columns: columns,
        order: [[0, "asc"]],
        lengthMenu: lengthMenu,
        paging: dataTablesPaging,
        pageLength: dataTablesPageLength,
        filterDropDown: createFilterDropDown(
            idxStart,
            hasPermOPSEC,
            titleSolarSystem,
            titleRegion,
            titleStructureType,
            titleTimerType,
            titleObjective,
            titleVisibility,
            titleOwner
        ),
        columnDefs: columnDefs,
        createdRow: markTimerRow,
    });

    function timedUpdate() {
        updateClock();
        updateTimers(table_current);
    }

    /* check every second, so an elapsed timer shows right away,
    also after the computer wakes up from sleep */
    setInterval(timedUpdate, 1000);
});
