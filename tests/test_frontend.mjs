import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function extension(file, globals) {
    let registered;
    globals.app.registerExtension = (ext) => { registered = ext; };
    const source = readFileSync(file instanceof URL ? file : new URL("../js/" + file, import.meta.url), "utf8");
    vm.runInNewContext(source.replace(/^import .*?;$/gm, ""), globals, { filename: String(file) });
    return registered;
}

test("unreadable server presets cannot be overwritten, a missing file is created once", async () => {
    const alerts = [], writes = [];
    let response;
    const api = {
        getUserData: async () => response,
        storeUserData: async (path, data) => { writes.push(JSON.parse(data)); },
    };
    const app = { storageLocation: "server", ui: { settings: { getSettingValue: () => true } } };
    const ext = extension("node_presets_universal.js", {
        app, api, navigator: {}, console, alert: (msg) => alerts.push(msg),
        requestPresetName: async () => "Seven",
    });
    class Crop {}
    await ext.beforeRegisterNodeDef(Crop);
    const node = Object.assign(new Crop(), { type: "cropImage", widgets: [{ name: "crop_top", value: 7 }] });
    const options = [];
    node.getExtraMenuOptions(null, options);
    const menu = options.find((item) => item?.content === "Presets");
    assert.equal(menu.has_submenu, true);
    const save = menu.submenu.options.find((item) => item.content.startsWith("Save")).callback;
    for (response of [new Response("", { status: 503 }), new Response("{"), new Response("{}")]) {
        await save();
    }
    assert.equal(alerts.length, 3);
    assert.equal(writes.length, 0);
    response = new Response("", { status: 404 });
    await save();
    assert.deepEqual(writes, [{ nodeType: "cropImage", version: 1, presets: [{ name: "Seven", values: { crop_top: 7 } }] }]);
});

test("local universal presets save, restore and delete values using the V2 menu", async () => {
    const saved = new Map(), alerts = [], applied = [];
    const ext = extension("node_presets_universal.js", {
        app: { storageLocation: "local", ui: { settings: { getSettingValue: () => true } } },
        api: {}, navigator: {}, console, confirm: () => true, alert: s => alerts.push(s),
        requestPresetName: async () => "local", selectPreset: async names => names[0],
        localStorage: { getItem: k => saved.get(k) ?? null, setItem: (k, v) => saved.set(k, v) },
    });
    class Crop {}
    await ext.beforeRegisterNodeDef(Crop);
    const widget = { name: "crop_top", value: 7, callback: v => applied.push(v) };
    const node = Object.assign(new Crop(), { type: "cropImage", widgets: [widget] });
    const options = [];
    node.getExtraMenuOptions(null, options);
    const actions = options.find(o => o?.content === "Presets").submenu.options;
    await actions.find(o => o.content.startsWith("Save")).callback();
    widget.value = 25;
    await actions.find(o => o.content.startsWith("Load")).callback();
    assert.equal(widget.value, 7);
    assert.deepEqual(applied, [7]);
    await actions.find(o => o.content.startsWith("Delete")).callback();
    assert.equal(JSON.parse([...saved.values()][0]).presets.length, 0);
    assert.deepEqual(alerts, []);
});

test("link coloring keeps reroute data, explicit colors, and wrappers installed later", () => {
    const calls = [];
    class Canvas {
        renderLink(...args) { calls.push(args); }
        getCanvasMenuOptions() { return []; }
    }
    Canvas.link_type_colors = { IMAGE: "#64b", "*": "#eee" };
    const app = { canvas: { setDirty() {} }, ui: { settings: {} } };
    const ext = extension("LinkColorToggle.js", {
        app, LGraphCanvas: Canvas, LiteGraph: { LGraphCanvas: Canvas }, localStorage: { getItem() {}, setItem() {} },
    });
    ext.setup();
    const canvas = new Canvas();
    canvas.graph = { getNodeById: (id) => id === 1 ? { outputs: [{ type: "*" }] } : { inputs: [{ type: "IMAGE" }] } };
    const link = { origin_id: 1, origin_slot: 0, target_id: 2, target_slot: 0 };
    const reroute = { disabled: true, endControl: [0, 3] };
    const wrapper = Canvas.prototype.renderLink;
    let count = 0;
    Canvas.prototype.renderLink = function (...args) { count++; return wrapper.apply(this, args); };
    const draw = (color) => canvas.renderLink(null, [], [], link, false, 0, color, 0, 1, reroute);
    draw(null);
    ext.settings[0].onChange(false);
    draw(null);
    ext.settings[0].onChange(true);
    draw("white");
    canvas.graph = { getNodeById: (id) => id === 1
        ? { outputs: [{ type: "*" }], __pairMeta: { 0: { type: "IMAGE" } } }
        : { inputs: [{ type: "*" }] } };
    draw(null);
    assert.equal(count, 4);
    assert.deepEqual(calls.map((args) => args[6]), ["#64b", null, "white", "#64b"]);
    for (const args of calls) assert.equal(args[9], reroute);
});

test("latent settings restore saved choices, group orientations and skip separators for every model", async () => {
    const url = new URL("../js/Universal_Latent_Settings.js", import.meta.url);
    const tables = JSON.parse(readFileSync(new URL("./lib/resolutions.json", url), "utf8"));
    const source = readFileSync(url, "utf8").replace(/^import .*?;$/gm, "").replace("import.meta.url", JSON.stringify(url.href));
    let ext;
    await vm.runInNewContext("(async () => {" + source + "})()", {
        URL, app: { registerExtension(e) { ext = e; } },
        fetch: async u => ({ ok: u.href === new URL("./lib/resolutions.json", url).href, json: () => tables }),
    });
    class Latent { setDirtyCanvas() {} }
    ext.beforeRegisterNodeDef(Latent, { name: "UniversalLatentSettings" });
    const model = { name: "model_resolution", value: "invalid" };
    const resolution = { name: "resolution", value: "" };
    const node = Object.assign(new Latent(), { widgets: [model, resolution] });
    node.onNodeCreated();
    assert.equal(model.value, "Z-image (1024)");
    for (const [family, options] of Object.entries(tables)) {
        model.value = family;
        model.callback();
        assert.deepEqual([...resolution.options.values.filter(v => !v.startsWith("----"))].sort(), [...options].sort());
        for (const separator of resolution.options.values.filter(v => v.startsWith("----"))) {
            resolution.value = separator;
            resolution.callback();
            assert.ok(options.includes(resolution.value));
        }
        resolution.value = options.at(-1);
        node.configure({});
        assert.equal(resolution.value, options.at(-1));
        assert.deepEqual([...node.widgets_values], [family, options.at(-1)]);
    }
});

const studioScript = new URL("../../ComfyUI-Lightx02-Image-Studio/js/pipe_universal.js", import.meta.url);

function checkPipeColors(files) {
    const workflow = JSON.parse(readFileSync(new URL("../workflows/Z-Image_Turbo_Pipe_WiFi.json", import.meta.url), "utf8"));
    const pipe = workflow.nodes.find(n => n.id === 7);
    const receiver = structuredClone(pipe);
    receiver.id = 80;
    receiver.type = "Pipe_10CH_Any";
    for (let k = receiver.inputs.length; k <= 10; k++) {
        receiver.inputs.push({ name: "any" + k, type: "*", link: null });
        receiver.outputs.push({ name: "any" + k, type: "*", links: [] });
    }
    receiver.inputs.forEach(s => { s.link = null; });
    receiver.inputs[0].link = 101;
    const graph = { _nodes: [receiver, pipe, ...workflow.nodes.filter(n => n.id < 7)],
        getNodeById(id) { return this._nodes.find(n => n.id === id); }, links: {} };
    for (const [id, origin_id, origin_slot, target_id, target_slot, type] of workflow.links) {
        graph.links[id] = { origin_id, origin_slot, target_id, target_slot, type };
    }
    graph.links[101] = { origin_id: 7, origin_slot: 0 };
    graph.links[102] = { origin_id: 7, origin_slot: 2, type: "*" };
    const chain = [pipe, receiver];
    const setter = { id: 81, type: "SetNode", inputs: [{ link: 103 }], widgets: [{ name: "key", value: "shared" }] };
    const getter = { id: 82, type: "GetNode", widgets: setter.widgets };
    const reroute = { id: 83, type: "Reroute", inputs: [{ link: 104 }] };
    graph._nodes.push(setter, getter, reroute);
    graph.links[103] = { origin_id: receiver.id, origin_slot: 0 };
    graph.links[104] = { origin_id: getter.id, origin_slot: 0 };
    let upstream = reroute;
    for (const size of [20, 30, 40]) {
        const node = { id: size + 100, type: `Pipe_${size}CH_Any`, inputs: [], outputs: [] };
        for (let k = 0; k <= size; k++) {
            const name = k ? "any" + k : "pipe";
            const type = k ? "*" : "pipe";
            node.inputs.push({ name, type, link: null });
            node.outputs.push({ name, type });
        }
        node.inputs[0].link = node.id;
        graph.links[node.id] = { origin_id: upstream.id, origin_slot: 0 };
        graph._nodes.unshift(node);
        chain.push(node);
        upstream = node;
    }
    for (const node of chain) {
        node.graph = graph;
        node.setDirtyCanvas = () => {};
    }
    const styles = {}, tasks = [];
    const flush = () => { while (tasks.length) tasks.shift()(); };
    const app = { canvas: { graph, canvas: new EventTarget(), setDirty() {} } };
    let stylesInstalled = 0;
    const globals = {
        app, setTimeout: f => tasks.push(f), CSS: { escape: String, supports: () => true },
        LGraphCanvas: { link_type_colors: { CONDITIONING: "orange", MODEL: "purple" } },
        document: { createElement: () => styles, head: { append() { stylesInstalled++; } } },
    };
    app.extensions = files.map(file => extension(file, globals));
    assert.equal(app.extensions.some(ext => ext.name === "Lightx02.PipeUniversal"), false);
    for (const ext of app.extensions) ext.init();
    class Pipe {}
    class Universal {}
    for (const ext of app.extensions) {
        const previous = Pipe.prototype.onConnectionsChange;
        ext.beforeRegisterNodeDef(Pipe, { name: pipe.type });
        const ownsPipes = files.length === 1 || ext.name === "ImageStudio.PipeUniversal";
        assert.equal(previous !== Pipe.prototype.onConnectionsChange, ownsPipes);
        ext.beforeRegisterNodeDef(Universal, { name: "Lightx02PipeUniversal" });
        ext.setup();
    }
    assert.equal(stylesInstalled, 1);
    assert.equal(typeof Universal.prototype.onNodeCreated, files.length === 1 ? "undefined" : "function");
    const check = (name, color) => {
        for (const slot of chain.flatMap(node => [node.inputs[2], node.outputs[2]])) {
            assert.equal(slot.name, "any2");
            assert.equal(slot.type, "*");
            assert.equal(slot.localized_name, name);
            assert.equal(slot.color_on, color);
            assert.equal(slot.color_off, color);
        }
    };
    flush();
    check("CONDITIONING", "orange");
    assert.match(styles.textContent, /7-in-2.*7-out-2.*--color-datatype-CONDITIONING/);
    receiver.inputs[2].link = 102; // An explicit wildcard channel wire takes precedence over the packed pipe.
    Pipe.prototype.onConnectionsChange.call(receiver);
    flush();
    check("CONDITIONING", "orange");
    pipe.inputs[2].link = pipe.inputs[1].link;
    Pipe.prototype.onConnectionsChange.call(pipe);
    flush();
    check("MODEL", "purple");
    pipe.inputs[2].link = null;
    Pipe.prototype.onConnectionsChange.call(pipe);
    flush();
    check("any2", undefined);
    assert.doesNotMatch(styles.textContent, /7-in-2"/);
}

test("fixed pipes preserve channel names and colors when used alone", () => {
    checkPipeColors(["fixed_pipes.js"]);
});

test("Image Studio owns the socket hooks in either extension order", { skip: !existsSync(studioScript) }, () => {
    checkPipeColors(["fixed_pipes.js", studioScript]);
    checkPipeColors([studioScript, "fixed_pipes.js"]);
});
