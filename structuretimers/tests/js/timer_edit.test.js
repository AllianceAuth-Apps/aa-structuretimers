/* Tests for structuretimers/static/structuretimers/js/timer_edit.js */

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { describe, test } = require("node:test");
const vm = require("node:vm");

const TIMER_EDIT_JS = path.join(
    __dirname,
    "../../static/structuretimers/js/timer_edit.js"
);

/**
 * Load timer_edit.js like a browser script.
 * Computed styles are looked up by the element they were given for.
 */
function loadTimerEditJs(computedStyles = new Map()) {
    const body = {};
    const rootProperties = {};
    const document = {
        body,
        documentElement: {
            style: {
                setProperty: (name, value) => {
                    rootProperties[name] = value;
                },
            },
        },
    };
    const context = {
        $: () => ({ ready: () => {} }),
        document,
        getComputedStyle: (element) => computedStyles.get(element),
    };
    vm.createContext(context);
    vm.runInContext(fs.readFileSync(TIMER_EDIT_JS, "utf8"), context);
    return { ctx: context, body, rootProperties };
}

describe("isDarkTheme", () => {
    const cases = [
        { name: "dark", color: "rgb(34, 34, 34)", want: true },
        { name: "light", color: "rgb(255, 255, 255)", want: false },
        { name: "dark blue", color: "rgb(0, 0, 255)", want: true },
        { name: "yellow", color: "rgb(255, 255, 0)", want: false },
        { name: "dark with alpha", color: "rgba(34, 34, 34, 0.9)", want: true },
    ];
    for (const { name, color, want } of cases) {
        test(`should detect a ${name} background`, () => {
            // given
            const styles = new Map();
            const { ctx, body } = loadTimerEditJs(styles);
            styles.set(body, { backgroundColor: color });
            // when
            const result = ctx.isDarkTheme();
            // then
            assert.equal(result, want);
        });
    }
});

describe("shareFieldStyle", () => {
    test("should share the look of the field as CSS variables", () => {
        // given
        const field = {};
        const styles = new Map([
            [
                field,
                {
                    color: "rgb(1, 2, 3)",
                    backgroundColor: "rgb(4, 5, 6)",
                    borderTopColor: "rgb(7, 8, 9)",
                    boxShadow: "none",
                },
            ],
        ]);
        const { ctx, rootProperties } = loadTimerEditJs(styles);
        // when
        ctx.shareFieldStyle(field);
        // then
        assert.deepEqual(rootProperties, {
            "--field-color": "rgb(1, 2, 3)",
            "--field-bg": "rgb(4, 5, 6)",
            "--field-border-color": "rgb(7, 8, 9)",
            "--field-shadow": "none",
        });
    });
});
