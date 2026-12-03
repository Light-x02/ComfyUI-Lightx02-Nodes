import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

function extension(file, globals) {
    let registered;
    globals.app.registerExtension = (ext) => { registered = ext; };
    const source = readFileSync(new URL("../js/" + file, import.meta.url), "utf8");
    vm.runInNewContext(source.replace(/^import .*?;$/gm, ""), globals, { filename: file });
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

test("fixed pipe mirrors the source on both wildcard sockets when loading and rewiring", async () => {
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
    pipe.graph = receiver.graph = graph;
    pipe.setDirtyCanvas = receiver.setDirtyCanvas = () => {};
    const styles = {}, tasks = [];
    const flush = () => { while (tasks.length) tasks.shift()(); };
    const app = { canvas: { graph, canvas: new EventTarget(), setDirty() {} } };
    const ext = extension("pipe_hub.js", {
        app, setTimeout: f => tasks.push(f), CSS: { escape: String, supports: () => true },
        LGraphCanvas: { link_type_colors: { CONDITIONING: "orange", MODEL: "purple" } },
        document: { createElement: () => styles, head: { append() {} } },
    });
    class Pipe {}
    ext.beforeRegisterNodeDef(Pipe, { name: pipe.type });
    ext.setup();
    const check = (name, color) => {
        for (const slot of [pipe.inputs[2], pipe.outputs[2], receiver.inputs[2], receiver.outputs[2]]) {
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
});

test("sparse Hub channels keep their output indexes and current labels across Set/Get", () => {
    const tasks = [];
    const nodes = [];
    const graph = { _nodes: nodes, links: {}, getNodeById: (id) => nodes.find((n) => n.id === id) };
    const ext = extension("pipe_hub.js", { app: { graph }, LiteGraph: { INPUT: 1, OUTPUT: 2 },
        setTimeout: (f) => tasks.push(f), setInterval() {}, clearInterval() {}, console });
    const flush = () => { while (tasks.length) tasks.shift()(); };
    const input = (name) => ({ name, link: null });
    const output = (name) => ({ name, links: [], type: "*" });
    class Hub {
        constructor(id) {
            Object.assign(this, { id, graph, comfyClass: "PipeHub", inputs: [input("pipe_in")], outputs: [output("pipe")] });
            for (let k = 1; k <= 6; k++) { this.addInput("in" + k); this.addOutput("out" + k); }
            nodes.push(this);
            this.onNodeCreated();
        }
        addInput(name) { this.inputs.push(input(name)); }
        addOutput(name) { this.outputs.push(output(name)); }
        removeInput(i) { assert.equal(this.inputs[i].link, null); this.inputs.splice(i, 1); }
        removeOutput(i) { assert.equal(this.outputs[i].links.length, 0); this.outputs.splice(i, 1); }
        addWidget(type, name, value, callback) { this.fix = callback; }
        computeSize() { return [200, 200]; }
        setSize() {}
        setDirtyCanvas() {}
    }
    ext.beforeRegisterNodeDef(Hub, { name: "PipeHub" });
    const sender = new Hub(1), receiver = new Hub(2);
    const source = { id: 3, outputs: ["A", "B", "C", "D", "E", "Override"].map(output) };
    const setter = { id: 4, type: "SetNode", inputs: [input("pipe")], widgets: [{ name: "key", value: "test" }] };
    const getter = { id: 5, type: "GetNode", outputs: [output("pipe")], widgets: setter.widgets };
    const preview = { id: 6, inputs: [input("a"), input("b")] };
    nodes.push(source, setter, getter, preview);
    let serial = 0;
    function connect(src, out, dst, pos) {
        const id = ++serial;
        graph.links[id] = { origin_id: src.id, origin_slot: out, target_id: dst.id, target_slot: pos };
        dst.inputs[pos].link = id;
        src.outputs[out].links.push(id);
        dst.onConnectionsChange?.(1, pos);
        src.onConnectionsChange?.(2, out);
    }
    function disconnect(dst, pos) {
        const id = dst.inputs[pos].link;
        const link = graph.links[id], src = graph.getNodeById(link.origin_id);
        dst.inputs[pos].link = null;
        const slot = src.outputs[link.origin_slot];
        slot.links.splice(slot.links.indexOf(id), 1);
        delete graph.links[id];
        dst.onConnectionsChange?.(1, pos);
        src.onConnectionsChange?.(2, link.origin_slot);
        flush();
    }
    for (const k of [1, 2, 4, 5]) connect(source, k - 1, sender, k);
    connect(sender, 0, setter, 0);
    connect(getter, 0, receiver, 0);
    connect(receiver, 5, preview, 0);
    connect(receiver, 5, preview, 1);
    flush();
    assert.equal(receiver.outputs[5]?.name, "out5");
    assert.equal(receiver.outputs[5].label, "E");
    assert.equal(receiver.outputs[3].label, null);
    disconnect(sender, 2);
    assert.equal(receiver.outputs[2].label, null);
    assert.equal(receiver.outputs[4].label, "D");
    connect(source, 5, receiver, 4);
    flush();
    receiver.fix();
    assert.equal(receiver.outputs[4].label, "Override");
    disconnect(receiver, 4);
    assert.equal(receiver.outputs[4].label, "D");
    disconnect(preview, 0);
    assert.equal(receiver.outputs[5].links.length, 1);
    disconnect(setter, 0);
    assert.equal(receiver.outputs[5].label, null);
    connect(sender, 0, setter, 0);
    flush();
    assert.equal(receiver.outputs[5].label, "E");
    disconnect(receiver, 0);
    assert.equal(receiver.outputs[5].label, null);
    assert.equal(receiver.outputs[5].name, "out5");
    disconnect(preview, 1);
    assert.deepEqual(receiver.outputs.map((s) => s.name), ["pipe", "out1", "out2"]);
});

test("loading legacy sparse Hub sockets restores both endpoint indexes in root and subgraph links", () => {
    const ext = extension("pipe_hub.js", { app: {} });
    const node = { id: 2, type: "PipeHub", inputs: [{ name: "pipe_in" }, { name: "in18", link: 8 }],
        outputs: [{ name: "pipe" }, { name: "out30", slot_index: 1, links: [9, 10] }] };
    const graph = { nodes: [node], links: [[8, 1, 0, 2, 1, "INT"], [9, 2, 1, 3, 0, "*"], [10, 2, 1, 4, 0, "*"]] };
    const sub = { nodes: [structuredClone(node)], links: graph.links.map(([id, origin_id, origin_slot, target_id, target_slot, type]) =>
        ({ id, origin_id, origin_slot, target_id, target_slot, type })) };
    graph.definitions = { subgraphs: [sub] };
    ext.beforeConfigureGraph(graph);
    ext.beforeConfigureGraph(graph);
    for (const n of [node, sub.nodes[0]]) {
        assert.equal(n.inputs[18].link, 8);
        assert.equal(n.inputs[17].link, null);
        assert.equal(n.outputs[30].slot_index, 30);
        assert.deepEqual(n.outputs[30].links, [9, 10]);
    }
    assert.equal(graph.links[0][4], 18);
    assert.equal(sub.links[0].target_slot, 18);
    assert.deepEqual(graph.links.slice(1).map(l => l[2]), [30, 30]);
    assert.deepEqual(sub.links.slice(1).map(l => l.origin_slot), [30, 30]);
});

test("Pipe Universal grows from 4/3 to 50/50 and only removes unused trailing channels", () => {
    const graph = { _nodes: [], links: {}, getNodeById: (id) => graph._nodes.find(n => n.id === id) };
    const tasks = [];
    const ext = extension("pipe_hub.js", { app: { graph }, setTimeout: f => tasks.push(f) });
    const flush = () => { while (tasks.length) tasks.shift()(); };
    class Universal {
        constructor(id) {
            Object.assign(this, { id, graph, comfyClass: "Lightx02PipeUniversal", inputs: [], outputs: [] });
            this.addInput("pipe_in"); this.addOutput("pipe");
            for (let i = 1; i <= 50; i++) { this.addInput("in" + i); this.addOutput("out" + i); }
            graph._nodes.push(this);
            this.onNodeCreated();
        }
        addInput(name) { this.inputs.push({ name, link: null }); }
        addOutput(name) { this.outputs.push({ name, links: [] }); }
        removeInput(i) { assert.equal(this.inputs[i].link, null); this.inputs.splice(i, 1); }
        removeOutput(i) { assert.equal(this.outputs[i].links.length, 0); this.outputs.splice(i, 1); }
        computeSize() { return [220, 150]; }
        setSize() {}
        setDirtyCanvas() {}
    }
    ext.beforeRegisterNodeDef(Universal, { name: "Lightx02PipeUniversal" });
    const node = new Universal(1), receiver = new Universal(2);
    const source = { id: 3, outputs: [{ name: "Source", type: "INT" }] };
    graph._nodes.push(source);
    graph.links[0] = { origin_id: node.id, origin_slot: 0 };
    receiver.inputs[0].link = 0;
    node.outputs[0].links.push(0);
    flush();
    const counts = (n, inputs, outputs) => {
        assert.deepEqual(n.inputs.map(s => s.name), ["pipe_in", ...Array.from({ length: inputs }, (_, i) => "in" + (i + 1))]);
        assert.deepEqual(n.outputs.map(s => s.name), ["pipe", ...Array.from({ length: outputs }, (_, i) => "out" + (i + 1))]);
    };
    counts(node, 4, 3);
    const setInput = (i, connected) => {
        graph.links[i] = { origin_id: source.id, origin_slot: 0 };
        node.inputs[i].link = connected ? i : null;
        node.onConnectionsChange();
        flush();
    };
    for (let i = 4; i <= 50; i++) {
        setInput(i, true);
        counts(node, Math.min(50, i + 1), i);
        counts(receiver, Math.min(50, i + 1), i);
    }
    const eighth = node.inputs[8], output8 = node.outputs[8];
    setInput(7, false);
    assert.equal(node.inputs[8], eighth);
    assert.equal(eighth.link, 8);
    assert.equal(node.outputs[8], output8);
    assert.equal(receiver.outputs[7].label, null);
    setInput(7, true);
    output8.links.push(301, 302);
    for (let i = 50; i >= 4; i--) setInput(i, false);
    counts(node, 9, 8);
    output8.links.pop(); node.onConnectionsChange(); flush();
    counts(node, 9, 8);
    output8.links.pop(); node.onConnectionsChange(); flush();
    counts(node, 4, 3);
    counts(receiver, 4, 3);
});
