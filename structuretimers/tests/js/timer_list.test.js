/* Tests for structuretimers/static/structuretimers/js/timer_list.js */

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { describe, test } = require("node:test");
const vm = require("node:vm");

const TIMER_LIST_JS = path.join(
    __dirname,
    "../../static/structuretimers/js/timer_list.js"
);
const NOW = "2026-12-20T10:30:00Z";

/** Stand-in for a moment.js duration. */
function fakeDuration({
    years = 0,
    months = 0,
    days = 0,
    hours = 0,
    minutes = 0,
    seconds = 0,
    ms = 0,
} = {}) {
    return {
        years: () => years,
        months: () => months,
        days: () => days,
        hours: () => hours,
        minutes: () => minutes,
        seconds: () => seconds,
        valueOf: () => ms,
    };
}

/**
 * Stand-in for moment.js with a fixed current time.
 * Durations are split into days and smaller units only.
 * Formatting returns the UTC time and the requested pattern.
 */
function fakeMoment(now = NOW) {
    const makeMoment = (ms) => ({
        utc() {
            return this;
        },
        valueOf: () => ms,
        format: (pattern) => `${new Date(ms).toISOString()} as ${pattern}`,
    });
    const moment = (value = now) => makeMoment(Date.parse(value));
    moment.duration = (ms) => {
        const totalSeconds = Math.floor(Math.abs(ms) / 1000);
        return fakeDuration({
            days: Math.floor(totalSeconds / 86400),
            hours: Math.floor(totalSeconds / 3600) % 24,
            minutes: Math.floor(totalSeconds / 60) % 60,
            seconds: totalSeconds % 60,
            ms,
        });
    };
    return moment;
}

/** Stand-in for the classList of an element. */
class FakeClassList extends Set {
    remove(name) {
        this.delete(name);
    }
}

/** Stand-in for an element and the jQuery object wrapping it. */
class FakeElement {
    constructor({ data = {} } = {}) {
        this._data = data;
        this._handlers = {};
        this._loadCallback = null;
        this.classList = new FakeClassList();
        this.content = null;
        this.innerHTML = "";
        this.isVisible = null;
        this.loadedUrl = null;
    }

    data(key) {
        return this._data[key];
    }

    hide() {
        this.isVisible = false;
    }

    show() {
        this.isVisible = true;
    }

    html(content) {
        this.content = content;
    }

    text(content) {
        this.textContent = content;
    }

    attr(name, value) {
        this.attributes = { ...this.attributes, [name]: value };
    }

    on(eventName, handler) {
        this._handlers[eventName] = handler;
    }

    load(url, callback) {
        this.loadedUrl = url;
        this._loadCallback = callback;
    }

    /** Fire an event, like Bootstrap does when a button opens a modal. */
    trigger(eventName, event) {
        this._handlers[eventName].call(this, event);
    }

    /** Complete a started load(), like jQuery does on a response. */
    finishLoad(status, xhr) {
        this._loadCallback.call(this, "", status, xhr);
    }
}

/** Stand-in for the api object of a datatable, which records updates. */
class FakeTableApi {
    constructor(rows) {
        this._rows = rows;
        this.rowNodes = rows.map(() => new FakeElement());
        this.updatedCells = [];
        this.updatedRows = [];
    }

    rows() {
        return {
            every: (callback) => {
                this._rows.forEach((data, idx) => {
                    callback.call({ data: () => data, index: () => idx });
                });
            },
        };
    }

    row(rowSelector) {
        return {
            data: (data) => this.updatedRows.push([rowSelector, data]),
            node: () => this.rowNodes[rowSelector],
        };
    }

    cell(rowIdx, columnIdx) {
        return {
            data: (data) => this.updatedCells.push([rowIdx, columnIdx, data]),
        };
    }
}

/** Stand-in for jQuery, which finds the given elements by their id. */
function fakeJQuery(elements) {
    return (target) => {
        if (typeof target !== "string") return target;
        const element = elements[target.slice(1)];
        if (!element) throw new Error(`Unknown element: ${target}`);
        return element;
    };
}

/** Load timer_list.js like a browser script. */
function loadTimerListJs(elements = {}) {
    const document = {
        ready: () => {},
        getElementById: (id) => elements[id],
    };
    const context = {
        $: fakeJQuery(elements),
        console: { log: () => {} },
        document,
        moment: fakeMoment(),
    };
    vm.createContext(context);
    vm.runInContext(fs.readFileSync(TIMER_LIST_JS, "utf8"), context);
    return context;
}

describe("durationToCountdownStr", () => {
    const cases = [
        {
            name: "hours and minutes",
            duration: { hours: 1, minutes: 2 },
            want: "1h 2m",
        },
        {
            name: "zero hours",
            duration: { minutes: 5 },
            want: "0h 5m",
        },
        {
            name: "days",
            duration: { days: 4, hours: 1, minutes: 2 },
            want: "4d 1h 2m",
        },
        {
            name: "no seconds",
            duration: { hours: 1, minutes: 2, seconds: 3 },
            want: "1h 2m",
        },
        {
            name: "all units",
            duration: {
                years: 1,
                months: 2,
                days: 3,
                hours: 4,
                minutes: 5,
                seconds: 6,
            },
            want: "1y 2mo 3d 4h 5m",
        },
    ];
    for (const { name, duration, want } of cases) {
        test(`should show ${name}`, () => {
            // given
            const ctx = loadTimerListJs();
            // when
            const result = ctx.durationToCountdownStr(fakeDuration(duration));
            // then
            assert.equal(result, want);
        });
    }
});

describe("dateToCountdownStr", () => {
    const cases = [
        {
            name: "full minutes",
            date: "2026-12-21T12:32:00Z",
            want: "1d 2h 2m",
        },
        {
            name: "minutes and seconds",
            date: "2026-12-20T10:34:59Z",
            want: "0h 5m",
        },
        {
            name: "seconds only",
            date: "2026-12-20T10:30:01Z",
            want: "0h 1m",
        },
        {
            name: "one minute",
            date: "2026-12-20T10:31:00Z",
            want: "0h 1m",
        },
    ];
    for (const { name, date, want } of cases) {
        test(`should round up the countdown for ${name} left`, () => {
            // given
            const ctx = loadTimerListJs();
            // when
            const result = ctx.dateToCountdownStr(date);
            // then
            assert.equal(result, want);
        });
    }

    test("should show elapsed for the current time", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.dateToCountdownStr(NOW);
        // then
        assert.equal(result, "ELAPSED");
    });

    test("should show elapsed for a past date", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.dateToCountdownStr("2026-12-19T10:30:00Z");
        // then
        assert.equal(result, "ELAPSED");
    });
});

describe("localTimeOutputHtml", () => {
    test("should show the local time above the countdown", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.localTimeOutputHtml("2026-12-20T11:30:00Z");
        // then
        assert.equal(
            result,
            "2026-12-20T11:30:00.000Z as ddd @ LT<br>1h 0m"
        );
    });
});

describe("renderLocalTime", () => {
    test("should sort timers by their time", () => {
        // given
        const ctx = loadTimerListJs();
        const monday = "2026-12-21T10:00:00+00:00";
        const tuesday = "2026-12-22T10:00:00+00:00";
        const friday = "2026-12-25T10:00:00+00:00";
        // when
        const result = [tuesday, friday, monday].map((date) =>
            ctx.renderLocalTime(date, "sort")
        );
        // then
        assert.deepEqual(result.toSorted(), [monday, tuesday, friday]);
    });

    test("should show the local time and countdown", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.renderLocalTime("2026-12-20T11:30:00Z", "display");
        // then
        assert.equal(
            result,
            "2026-12-20T11:30:00.000Z as ddd @ LT<br>1h 0m"
        );
    });
});

describe("updateClock", () => {
    test("should show the current EVE time", () => {
        // given
        const clock = new FakeElement();
        const ctx = loadTimerListJs({ "current-time": clock });
        // when
        ctx.updateClock();
        // then
        assert.equal(clock.innerHTML, "2026-12-20T10:30:00.000Z as HH:mm");
    });

    test("should not write the clock when its text is unchanged", () => {
        // given
        const writes = [];
        const clock = {
            get innerHTML() {
                return "2026-12-20T10:30:00.000Z as HH:mm";
            },
            set innerHTML(value) {
                writes.push(value);
            },
        };
        const ctx = loadTimerListJs({ "current-time": clock });
        // when
        ctx.updateClock();
        // then
        assert.deepEqual(writes, []);
    });
});

describe("markTimerRow", () => {
    const cases = [
        {
            name: "passed timer",
            data: { is_passed: true, is_important: false },
            want: ["timer-passed"],
        },
        {
            name: "important timer",
            data: { is_passed: false, is_important: true },
            want: ["timer-important"],
        },
        {
            name: "passed important timer",
            data: { is_passed: true, is_important: true },
            want: ["timer-passed"],
        },
        {
            name: "normal timer",
            data: { is_passed: false, is_important: false },
            want: [],
        },
    ];
    for (const { name, data, want } of cases) {
        test(`should mark the row of a ${name}`, () => {
            // given
            const ctx = loadTimerListJs();
            const row = new FakeElement();
            // when
            ctx.markTimerRow(row, data);
            // then
            assert.deepEqual([...row.classList], want);
        });
    }
});

describe("createVisibleColumDef", () => {
    test("should hide the 8 columns from the given index", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.createVisibleColumDef(7);
        // then
        assert.deepEqual(JSON.parse(JSON.stringify(result)), {
            visible: false,
            targets: [7, 8, 9, 10, 11, 12, 13, 14],
        });
    });
});

describe("createFilterDropDown", () => {
    const titles = [
        "System",
        "Region",
        "Structure",
        "Timer",
        "Objective",
        "Visibility",
        "Owner",
    ];

    test("should create a filter for each hidden column", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.createFilterDropDown(8, false, ...titles);
        // then
        const config = JSON.parse(JSON.stringify(result));
        assert.deepEqual(
            config.columns.map((column) => [column.idx, column.title]),
            [
                [8, "System"],
                [9, "Region"],
                [10, "Structure"],
                [11, "Timer"],
                [12, "Objective"],
                [13, "Visibility"],
                [14, "Owner"],
            ]
        );
        assert.equal(config.columns[6].maxWidth, "12em");
        assert.equal(config.bootstrap, true);
        assert.equal(config.bootstrap_version, 5);
        assert.equal(config.autoSize, false);
    });

    test("should add the OPSEC filter for users with the permission", () => {
        // given
        const ctx = loadTimerListJs();
        // when
        const result = ctx.createFilterDropDown(8, true, ...titles);
        // then
        const columns = JSON.parse(JSON.stringify(result.columns));
        assert.equal(columns.length, 8);
        assert.deepEqual(columns[7], { idx: 15, title: "OPSEC" });
    });
});

describe("updateTimers", () => {
    test("should update only the countdown of timers which have not passed", () => {
        // given
        const ctx = loadTimerListJs();
        const passed = { date: "2026-12-19T10:00:00Z", is_passed: true };
        const current = { date: "2026-12-21T10:00:00Z", is_passed: false };
        const table = new FakeTableApi([passed, current]);
        // when
        ctx.updateTimers(table);
        // then
        assert.deepEqual(table.updatedCells, [[1, 1, "2026-12-21T10:00:00Z"]]);
        assert.deepEqual(table.updatedRows, []); // rebuilding rows reloads icons
    });

    test("should not update a countdown which is unchanged", () => {
        // given
        const ctx = loadTimerListJs();
        const current = { date: "2026-12-21T10:00:00Z", is_passed: false };
        const table = new FakeTableApi([current]);
        ctx.updateTimers(table);
        table.updatedCells = [];
        ctx.moment = fakeMoment("2026-12-20T10:30:59Z");
        // when
        ctx.updateTimers(table);
        // then
        assert.deepEqual(table.updatedCells, []);
    });

    test("should update a countdown which has changed", () => {
        // given
        const ctx = loadTimerListJs();
        const current = { date: "2026-12-20T10:30:30Z", is_passed: false };
        const table = new FakeTableApi([current]);
        ctx.updateTimers(table);
        table.updatedCells = [];
        ctx.moment = fakeMoment("2026-12-20T10:30:31Z"); // timer has elapsed
        // when
        ctx.updateTimers(table);
        // then
        assert.deepEqual(table.updatedCells, [[0, 1, "2026-12-20T10:30:30Z"]]);
    });

    test("should mark the row of a timer which has elapsed as passed", () => {
        // given
        const ctx = loadTimerListJs();
        const current = {
            date: "2026-12-20T10:30:30Z",
            is_passed: false,
            is_important: true,
        };
        const table = new FakeTableApi([current]);
        table.rowNodes[0].classList.add("timer-important");
        ctx.updateTimers(table);
        ctx.moment = fakeMoment("2026-12-20T10:30:31Z");
        // when
        ctx.updateTimers(table);
        // then
        assert.deepEqual([...table.rowNodes[0].classList], ["timer-passed"]);
        assert.equal(current.is_passed, true);
    });

    test("should not mark the row of a timer which has not elapsed", () => {
        // given
        const ctx = loadTimerListJs();
        const current = { date: "2026-12-20T10:30:30Z", is_passed: false };
        const table = new FakeTableApi([current]);
        // when
        ctx.updateTimers(table);
        // then
        assert.deepEqual([...table.rowNodes[0].classList], []);
        assert.equal(current.is_passed, false);
    });
});

describe("handleTimerDetailsModal", () => {
    const URL = "/structuretimers/get_timer_data/pk_dummy";

    function setupModal() {
        const elements = {
            modalTimerDetails: new FakeElement(),
            modalContent: new FakeElement(),
            modalLoadError: new FakeElement(),
            modal_div_spinner: new FakeElement(),
        };
        const ctx = loadTimerListJs(elements);
        ctx.handleTimerDetailsModal(URL);
        return elements;
    }

    function openModal(elements) {
        const button = new FakeElement({ data: { timerpk: 42 } });
        elements.modalTimerDetails.trigger("show.bs.modal", {
            relatedTarget: button,
        });
    }

    test("should show the spinner while loading the timer", () => {
        // given
        const elements = setupModal();
        // when
        openModal(elements);
        // then
        assert.equal(
            elements.modalContent.loadedUrl,
            "/structuretimers/get_timer_data/42"
        );
        assert.equal(elements.modal_div_spinner.isVisible, true);
        assert.equal(elements.modalContent.isVisible, false);
        assert.equal(elements.modalLoadError.content, "");
    });

    test("should show the timer when loaded", () => {
        // given
        const elements = setupModal();
        openModal(elements);
        // when
        elements.modalContent.finishLoad("success", { status: 200 });
        // then
        assert.equal(elements.modal_div_spinner.isVisible, false);
        assert.equal(elements.modalContent.isVisible, true);
        assert.equal(elements.modalLoadError.content, "");
    });

    test("should show an error when loading failed", () => {
        // given
        const elements = setupModal();
        openModal(elements);
        // when
        elements.modalContent.finishLoad("error", {
            status: 500,
            statusText: "Internal Server Error",
        });
        // then
        assert.equal(elements.modal_div_spinner.isVisible, false);
        assert.match(
            elements.modalLoadError.content,
            /500 Internal Server Error/
        );
    });

    test("should clear an earlier error when opened again", () => {
        // given
        const elements = setupModal();
        openModal(elements);
        elements.modalContent.finishLoad("error", {
            status: 500,
            statusText: "Internal Server Error",
        });
        // when
        openModal(elements);
        // then
        assert.equal(elements.modalLoadError.content, "");
    });
});

describe("handleDeleteTimerModal", () => {
    test("should show the clicked timer in the delete modal", () => {
        // given
        const elements = {
            modalDeleteTimer: new FakeElement(),
            formDeleteTimer: new FakeElement(),
            deleteTimerName: new FakeElement(),
        };
        const ctx = loadTimerListJs(elements);
        ctx.handleDeleteTimerModal();
        const button = new FakeElement({
            data: {
                url: "/structuretimers/remove/42",
                name: "Armor timer for <b>Alpha</b>",
            },
        });
        // when
        elements.modalDeleteTimer.trigger("show.bs.modal", {
            relatedTarget: button,
        });
        // then
        assert.deepEqual(elements.formDeleteTimer.attributes, {
            action: "/structuretimers/remove/42",
        });
        assert.equal(
            elements.deleteTimerName.textContent,
            "Armor timer for <b>Alpha</b>"
        );
        assert.equal(elements.deleteTimerName.content, null); // not set as HTML
    });
});
