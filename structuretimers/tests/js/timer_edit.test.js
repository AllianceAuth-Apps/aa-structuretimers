/* Tests for structuretimers/static/structuretimers/js/timer_edit.js */

"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { afterEach, beforeEach, describe, mock, test } = require("node:test");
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
        setTimeout: (...args) => setTimeout(...args),
        clearTimeout: (...args) => clearTimeout(...args),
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

/** Fake of a DOM element with the parts the image preview uses. */
function fakeElement() {
    const classes = new Set(["d-none"]);
    const listeners = {};
    const attributes = {};
    return {
        classList: {
            toggle: (name, force) => (force ? classes.add(name) : classes.delete(name)),
        },
        addEventListener: (type, listener) => {
            listeners[type] = listener;
        },
        dispatch: (type) => listeners[type](),
        get isVisible() {
            return !classes.has("d-none");
        },
        get src() {
            return attributes.src;
        },
        set src(value) {
            attributes.src = value;
        },
        getAttribute: (name) => attributes[name],
        removeAttribute: (name) => {
            delete attributes[name];
        },
    };
}

describe("previewImageUrl", () => {
    const cases = [
        { name: "https URL", value: "https://i.imgur.com/a.png", want: "https://i.imgur.com/a.png" },
        { name: "http URL", value: "http://example.com/a.png", want: "http://example.com/a.png" },
        { name: "URL with spaces around", value: "  https://example.com/a.png ", want: "https://example.com/a.png" },
        { name: "empty value", value: "", want: "" },
        { name: "ftp URL", value: "ftp://example.com/a.png", want: "" },
        { name: "text", value: "not a url", want: "" },
        { name: "URL with a space", value: "https://example.com/a b.png", want: "" },
    ];
    for (const { name, value, want } of cases) {
        test(`should return the right URL for ${name}`, () => {
            // given
            const { ctx } = loadTimerEditJs();
            // when
            const result = ctx.previewImageUrl(value);
            // then
            assert.equal(result, want);
        });
    }
});

describe("createImagePreview", () => {
    let ctx;
    let image;
    let message;
    let update;

    beforeEach(() => {
        mock.timers.enable({ apis: ["setTimeout"] });
        ({ ctx } = loadTimerEditJs());
        image = fakeElement();
        message = fakeElement();
        update = ctx.createImagePreview(image, message, 500);
    });

    afterEach(() => {
        mock.timers.reset();
    });

    test("should load the image after the delay", () => {
        // given
        update("https://example.com/a.png");
        assert.equal(image.src, undefined);
        // when
        mock.timers.tick(500);
        // then
        assert.equal(image.src, "https://example.com/a.png");
    });

    test("should load only the last URL while typing", () => {
        // given
        update("https://example.com/a");
        mock.timers.tick(200);
        update("https://example.com/a.png");
        // when
        mock.timers.tick(500);
        // then
        assert.equal(image.src, "https://example.com/a.png");
    });

    test("should show the image when it loaded", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        // when
        image.dispatch("load");
        // then
        assert.equal(image.isVisible, true);
        assert.equal(message.isVisible, false);
    });

    test("should show the message when the image failed to load", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        // when
        image.dispatch("error");
        // then
        assert.equal(image.isVisible, false);
        assert.equal(message.isVisible, true);
    });

    test("should hide the image and the message when the field is emptied", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        image.dispatch("load");
        // when
        update("");
        // then
        assert.equal(image.isVisible, false);
        assert.equal(message.isVisible, false);
        assert.equal(image.src, undefined);
    });

    test("should keep the image when the URL is changed back while waiting", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        image.dispatch("load");
        update("https://example.com/a.pngx");
        mock.timers.tick(200);
        // when
        update("https://example.com/a.png");
        mock.timers.tick(500);
        // then
        assert.equal(image.isVisible, true);
        assert.equal(message.isVisible, false);
    });

    test("should keep the message when the URL is changed back while waiting", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        image.dispatch("error");
        update("https://example.com/a.pngx");
        mock.timers.tick(200);
        // when
        update("https://example.com/a.png");
        mock.timers.tick(500);
        // then
        assert.equal(image.isVisible, false);
        assert.equal(message.isVisible, true);
    });

    test("should hide the old image when loading a new URL", () => {
        // given
        update("https://example.com/a.png");
        mock.timers.tick(500);
        image.dispatch("load");
        // when
        update("https://example.com/b.png");
        mock.timers.tick(500);
        // then
        assert.equal(image.src, "https://example.com/b.png");
        assert.equal(image.isVisible, false);
    });

    test("should not load a value that is no URL", () => {
        // given
        update("not a url");
        // when
        mock.timers.tick(500);
        // then
        assert.equal(image.src, undefined);
        assert.equal(message.isVisible, false);
    });
});
