// ----- SECTION: Imports -----
import { app } from "../../scripts/app.js";

// ----- SECTION: Data -----
const NODE_CLASS = "UniversalLatentSettings";

const response = await fetch(new URL("./lib/resolutions.json", import.meta.url));
if (!response.ok) throw new Error("Cannot load Lightx02 resolution choices");
const resolutions = await response.json();

// ----- SECTION: Helpers -----
function findWidget(node, name) {
    const ws = node?.widgets || [];
    for (const w of ws) {
        if (w?.name === name) return w;
    }
    return null;
}

function isSeparator(v) {
    const s = String(v || "");
    return s.startsWith("----") && s.endsWith("----");
}

function parseWH(label) {
    const m = String(label || "").match(/(\d+)\s*x\s*(\d+)/);
    if (!m) return null;
    return [parseInt(m[1], 10), parseInt(m[2], 10)];
}

function firstSelectable(values) {
    for (const v of values || []) {
        if (!isSeparator(v)) return v;
    }
    return (values && values[0]) || "";
}

function commitWidgetValues(node) {
    if (!node || !Array.isArray(node.widgets)) return;
    node.widgets_values = node.widgets.map((w) => w?.value);
    node.setDirtyCanvas(true, true);
}

function groupPortraitSquareLandscape(rawList) {
    const portrait = [];
    const square = [];
    const landscape = [];

    for (const item of rawList || []) {
        const wh = parseWH(item);
        if (!wh) continue;
        const w = wh[0];
        const h = wh[1];

        if (h > w) portrait.push({ item, w, h });
        else if (w === h) square.push({ item, w, h });
        else landscape.push({ item, w, h });
    }

    portrait.sort((a, b) => {
        const ra = a.h / a.w;
        const rb = b.h / b.w;
        if (rb !== ra) return rb - ra;
        if (b.h !== a.h) return b.h - a.h;
        return b.w - a.w;
    });

    square.sort((a, b) => {
        if (b.w !== a.w) return b.w - a.w;
        return b.h - a.h;
    });

    landscape.sort((a, b) => {
        const ra = a.w / a.h;
        const rb = b.w / b.h;
        if (ra !== rb) return ra - rb;
        if (a.w !== b.w) return a.w - b.w;
        return a.h - b.h;
    });

    const out = [];

    if (portrait.length) out.push("----PORTRAIT----", ...portrait.map((x) => x.item));
    if (square.length) out.push("----SQUARE----", ...square.map((x) => x.item));
    if (landscape.length) out.push("----LANDSCAPE----", ...landscape.map((x) => x.item));

    return out.length ? out : (rawList || []);
}

function buildResolutionList(model) {
    return groupPortraitSquareLandscape(resolutions[model] || resolutions["Z-image (1024)"]);
}

function setComboValues(node, widget, values) {
    if (!widget || !Array.isArray(values) || values.length === 0) return;

    widget.options = widget.options || {};
    widget.options.values = values.slice(0);

    if (!values.includes(widget.value) || isSeparator(widget.value)) {
        widget.value = firstSelectable(values);
    }

    commitWidgetValues(node);
}

function syncResolutionChoices(node) {
    const modelW = findWidget(node, "model_resolution");
    const resW = findWidget(node, "resolution");
    if (!modelW || !resW) return;

    const list = buildResolutionList(modelW.value);
    setComboValues(node, resW, list);
}

function fixSeparatorSelection(node) {
    const resW = findWidget(node, "resolution");
    if (!resW) return;

    const values = resW?.options?.values || [];
    if (!isSeparator(resW.value)) return;

    const idx = values.indexOf(resW.value);

    for (let i = idx + 1; i < values.length; i++) {
        if (!isSeparator(values[i])) {
            resW.value = values[i];
            commitWidgetValues(node);
            return;
        }
    }

    for (let i = idx - 1; i >= 0; i--) {
        if (!isSeparator(values[i])) {
            resW.value = values[i];
            commitWidgetValues(node);
            return;
        }
    }

    resW.value = firstSelectable(values);
    commitWidgetValues(node);
}

function applyVioletTheme(node) {
    node.color = "#553355";
    node.bgcolor = "#553355";
    node.boxcolor = "#3f243f";
}

function enforceModelChoices(node) {
    const modelW = findWidget(node, "model_resolution");
    if (!modelW) return;

    const desired = Object.keys(resolutions);

    modelW.options = modelW.options || {};
    modelW.options.values = desired.slice(0);

    if (!desired.includes(modelW.value)) {
        modelW.value = "Z-image (1024)";
    }
}

function bindCallbacksOnce(node) {
    if (!node || node._uls_bound === true) return;
    node._uls_bound = true;
    node._uls_lock = false;

    const modelW = findWidget(node, "model_resolution");
    if (modelW) {
        const prev = modelW.callback;
        modelW.callback = function () {
            if (typeof prev === "function") prev.apply(this, arguments);
            if (node._uls_lock) return;

            node._uls_lock = true;
            try {
                enforceModelChoices(node);
                syncResolutionChoices(node);
                fixSeparatorSelection(node);
                commitWidgetValues(node);
            } finally {
                node._uls_lock = false;
            }
        };
    }

    const resW = findWidget(node, "resolution");
    if (resW) {
        const prev = resW.callback;
        resW.callback = function () {
            if (typeof prev === "function") prev.apply(this, arguments);
            if (node._uls_lock) return;

            node._uls_lock = true;
            try {
                fixSeparatorSelection(node);
                commitWidgetValues(node);
            } finally {
                node._uls_lock = false;
            }
        };
    }
}

function bootNode(node) {
    if (!node) return;

    enforceModelChoices(node);
    bindCallbacksOnce(node);

    node._uls_lock = true;
    try {
        syncResolutionChoices(node);
        fixSeparatorSelection(node);
        commitWidgetValues(node);
    } finally {
        node._uls_lock = false;
    }
}

// ----- SECTION: Register Extension -----
app.registerExtension({
    name: "lightx02.universal_latent_settings.dynamic_resolutions",
    beforeRegisterNodeDef(nodeType, nodeData) {
        const comfyClass = String(nodeType?.comfyClass || nodeData?.name || "");
        if (comfyClass !== NODE_CLASS) return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = onNodeCreated?.apply(this, arguments);
            applyVioletTheme(this);
            bootNode(this);
            return r;
        };

        const configure = nodeType.prototype.configure;
        nodeType.prototype.configure = function () {
            const r = configure?.apply(this, arguments);
            bootNode(this);
            return r;
        };
    },
});
