// web/js/pipe_hub.js — Pipe Hub UI v7.4
// Developed by Light-x02
// https://github.com/Light-x02/ComfyUI-Lightx02-Node

import { app } from "/scripts/app.js";

(function () {
    const HUB_CLASS = "PipeHub";
    const UNIVERSAL_CLASS = "Lightx02PipeUniversal";
    const fixedPipe = /^Pipe_(5|10|20|30|40)CH_Any$/;
    const TITLE = "🔗 Pipe Hub";
    const MAX = 30;

    const INPUT_ANY = "*";
    const OUTPUT_ANY = "*";

    const PASS_THROUGH_CLASSES = new Set(["Reroute"]);

    // -------- utils ports
    const findIn = (n, name) => (n.inputs || []).findIndex((s) => s.name === name);

    const isHub = (n) => n && (n.comfyClass === HUB_CLASS || n.comfyClass === UNIVERSAL_CLASS);
    const isFixed = (n) => fixedPipe.test(n?.comfyClass ?? n?.type);
    const isPipe = (n) => isHub(n) || isFixed(n);
    let dotStyles;
    const isPassThrough = (n) => PASS_THROUGH_CLASSES.has(n?.comfyClass) || PASS_THROUGH_CLASSES.has(n?.type);

    // -------- détection robuste Set/Get
    function normKey(v) {
        try { return JSON.stringify(v ?? "").toString(); } catch { return String(v ?? ""); }
    }
    function widgetValue(node, idx) {
        const w = node.widgets?.[idx];
        if (!w) return node.widgets_values?.[idx];
        return typeof w.value !== "undefined" ? w.value : node.widgets_values?.[idx];
    }
    function bestKeyWidgetIndex(node) {
        const ws = node.widgets || [];
        let best = -1;
        for (let i = 0; i < ws.length; i++) {
            const nm = String(ws[i].name || ws[i].label || "").toLowerCase();
            if (nm.includes("key") || nm.includes("name") || nm.includes("constant") || nm.includes("id")) { best = i; break; }
        }
        if (best === -1 && ws.length) best = 0;
        return best;
    }
    function keyOf(node) {
        const i = bestKeyWidgetIndex(node);
        if (i < 0) return null;
        return normKey(widgetValue(node, i));
    }
    function isLikelySetNode(n) {
        // un Set a au moins 1 input, 0 ou N outputs; clé présente
        return n && [n.type, n.comfyClass].includes("SetNode") && keyOf(n) != null;
    }
    function isLikelyGetNode(n) {
        // un Get a 0 input, >=1 outputs; clé présente
        return n && [n.type, n.comfyClass].includes("GetNode") && keyOf(n) != null;
    }
    function findAllSetsByKey(graph, key) {
        const out = [];
        (graph?._nodes || graph.nodes || []).forEach((n) => { if (isLikelySetNode(n) && keyOf(n) === key) out.push(n); });
        return out;
    }
    // -------- remonter l’origine réelle d’un link (Get→Set→source, reroute, etc.)
    function ultimateOriginOut(graph, linkId) {
        let L = graph?.links?.[linkId];
        if (!L) return null;
        let node = graph.getNodeById(L.origin_id);
        const seen = new Set();

        while (node && !seen.has(node)) {
            seen.add(node);

            if (isLikelyGetNode(node)) {
                const setter = node.findSetter ? node.findSetter(graph) : findAllSetsByKey(graph, keyOf(node))[0];
                const inputLink = setter?.inputs?.[0]?.link;
                if (inputLink == null) return null;
                graph = setter.graph || graph;
                L = graph.links[inputLink];
                if (!L) break;
                node = graph.getNodeById(L.origin_id);
                continue;
            }

            if (isPassThrough(node)) {
                const in0 = node.inputs?.[0];
                if (!in0 || in0.link == null) break;
                L = graph.links[in0.link];
                if (!L) break;
                node = graph.getNodeById(L.origin_id);
                continue;
            }

            break;
        }

        if (!node || !L) return null;
        const out = node.outputs?.[L.origin_slot];
        return { node, out, link: L };
    }

    // -------- hub amont direct (via pipe_in)
    function upstreamHub(node) {
        const g = node.graph; if (!g) return null;
        const i = findIn(node, isFixed(node) ? "pipe" : "pipe_in"); if (i < 0) return null;
        const s = node.inputs[i]; if (!s || s.link == null) return null;
        const u = ultimateOriginOut(g, s.link);
        if (!u) return null;
        if (u.out?.name !== "pipe") return null;
        if (isPipe(u.node)) return u.node;
        return null;
    }

    // -------- usage / meta / labels
    function usageLevel(node) {
        let used = 0;
        for (const slot of node.inputs) {
            if (slot.link != null && /^in\d+$/.test(slot.name)) used = Math.max(used, Number(slot.name.slice(2)));
        }
        for (const slot of node.outputs) {
            if (slot.links?.length && /^out\d+$/.test(slot.name)) used = Math.max(used, Number(slot.name.slice(3)));
        }
        return used;
    }
    function metaLevel(node) {
        let lvl = 0;
        const meta = node.__pairMeta || {};
        for (const k of Object.keys(meta)) if (meta[k].label || meta[k].type) lvl = Math.max(lvl, Number(k));
        return lvl;
    }
    const advertisedLevel = (n) => Math.max(usageLevel(n), metaLevel(n));

    function setSlotUILabel(slot, label) { slot.label = label; slot._display_name = label; }
    function resetSlotUILabel(slot) { slot.label = null; delete slot._display_name; }
    function sourceMeta(origin, preferType) {
        if (!origin) return null;
        const { node, out, link } = origin;
        if (isPipe(node) && link.origin_slot > 0) {
            const meta = node.__pairMeta?.[link.origin_slot];
            return meta && { ...meta, color: link.color || meta.color };
        }
        const type = out?.type && out.type !== "*" ? out.type : link.type;
        const concrete = typeof type === "string" && type !== "*";
        const label = out?.label || (preferType && concrete ? type : out?.name);
        return { label, type: concrete ? type : null, color: link.color };
    }
    function renderChannels(node, origins, up, rules) {
        const fixed = isFixed(node);
        const seen = new Map();
        node.__pairMeta = {};
        for (let k = 1; k < node.inputs.length; k++) {
            const input = node.inputs[k], output = node.outputs[k];
            const meta = input.link != null ? sourceMeta(origins[k], fixed) : up?.__pairMeta?.[k];
            if (meta) node.__pairMeta[k] = meta;
            const base = (fixed ? meta?.type : meta?.label) || meta?.label || meta?.type;
            const count = seen.get(base) || 0;
            seen.set(base, count + 1);
            const label = base && (fixed || !count ? base : `${base}_${count}`);
            const type = meta?.type;
            const palette = globalThis.LGraphCanvas?.link_type_colors;
            const color = meta?.color || (type ? palette?.[type] || "#AAA" : undefined);
            for (const slot of [input, output]) {
                if (!slot) continue;
                if (fixed) slot.localized_name = label || slot.name;
                else if (label) setSlotUILabel(slot, label);
                else resetSlotUILabel(slot);
                slot.color_on = slot.color_off = color;
            }
            // Nodes 2.0 paints wildcard dots in the DOM, ignoring LiteGraph's slot colors.
            if (rules && color) {
                const key = CSS.escape(String(node.id));
                const fallback = CSS.supports("color", color) ? color : "#AAA";
                const fill = type && !meta.color ? `var(--color-datatype-${CSS.escape(type.toUpperCase())}, ${fallback})` : fallback;
                rules.push(`[data-slot-key="${key}-in-${k}"],[data-slot-key="${key}-out-${k}"]{background-color:${fill}}`);
            }
        }
        node.setDirtyCanvas(true, true);
    }
    // -------- sizing / héritage
    function resizeHub(node, up) {
        const universal = node.comfyClass === UNIVERSAL_CLASS;
        const fixed = isFixed(up);
        const inherited = fixed ? up.outputs.length - 1 : up ? advertisedLevel(up) : 0;
        const used = Math.max(usageLevel(node), inherited);
        const inputCount = universal ? Math.min(50, Math.max(4, used + 1)) : Math.min(MAX, Math.max(2, used + 1));
        const outputCount = universal ? Math.min(50, Math.max(3, used)) : inputCount;
        // The backend selects outputs by index. Only trim the unused suffix.
        let resized = false;
        while (node.outputs.length > outputCount + 1 && !node.outputs.at(-1).links?.length) { node.removeOutput(node.outputs.length - 1); resized = true; }
        while (node.inputs.length > inputCount + 1 && node.inputs.at(-1).link == null) { node.removeInput(node.inputs.length - 1); resized = true; }
        while (node.inputs.length <= inputCount) { node.addInput(`in${node.inputs.length}`, INPUT_ANY); resized = true; }
        while (node.outputs.length <= outputCount) { node.addOutput(`out${node.outputs.length}`, OUTPUT_ANY); resized = true; }

        if (resized) node.setSize(node.computeSize());
    }

    const pendingGraphs = new WeakSet();
    function syncGraph(graph) {
        const root = graph.rootGraph || graph;
        const seen = new Set();
        const rules = [];
        function visit(node) {
            if (seen.has(node)) return;
            seen.add(node);
            const up = upstreamHub(node);
            if (up) visit(up);
            const origins = [];
            for (let k = 1; k < node.inputs.length; k++) {
                if (node.inputs[k].link == null) continue;
                const origin = ultimateOriginOut(node.graph, node.inputs[k].link);
                if (isPipe(origin?.node)) visit(origin.node);
                origins[k] = origin;
            }
            if (!isFixed(node)) resizeHub(node, up);
            renderChannels(node, origins, up, dotStyles && node.graph === app.canvas?.graph ? rules : null);
        }
        for (const g of [root, ...(root.subgraphs?.values() ?? [])]) {
            for (const node of g._nodes) if (isPipe(node)) visit(node);
        }
        if (dotStyles && root === (app.canvas?.graph?.rootGraph || app.canvas?.graph)) dotStyles.textContent = rules.join("\n");
    }
    function scheduleSync(graph) {
        if (!graph) return;
        const root = graph.rootGraph || graph;
        if (pendingGraphs.has(root)) return;
        pendingGraphs.add(root);
        setTimeout(() => {
            pendingGraphs.delete(root);
            syncGraph(root);
        }, 0);
    }

    // Older versions could save out5 at index 3 after pruning empty middle slots.
    function restoreSlotOrder(graph) {
        let byId;
        for (const node of graph.nodes || []) {
            if (node.type !== HUB_CLASS) continue;
            for (const [side, prefix] of [["inputs", "in"], ["outputs", "out"]]) {
                const slots = node[side];
                if (!slots?.length) continue;
                const numbers = slots.slice(1).map(s => Number(s.name.slice(prefix.length)));
                if (numbers.every((n, i) => n === i + 1)) continue;
                if (numbers.some(n => !Number.isInteger(n) || n < 1 || n > MAX)) continue;
                byId ??= new Map((graph.links || []).map(link => [Array.isArray(link) ? link[0] : link.id, link]));
                const input = side === "inputs";
                const ordered = [slots[0]];
                for (const [i, n] of numbers.entries()) {
                    const slot = slots[i + 1];
                    const ids = input ? (slot.link == null ? [] : [slot.link]) : (slot.links || []);
                    if (!input && ordered[n]?.links?.length) {
                        ordered[n].links = [...new Set([...ordered[n].links, ...ids])];
                    } else if (!ordered[n] || ids.length) {
                        ordered[n] = slot;
                    }
                    if (slot.slot_index != null) slot.slot_index = n;
                    for (const id of ids) {
                        const link = byId.get(id);
                        if (!link) continue;
                        if (Array.isArray(link)) link[input ? 4 : 2] = n;
                        else link[input ? "target_slot" : "origin_slot"] = n;
                    }
                }
                for (let i = 1; i < ordered.length; i++) {
                    ordered[i] ??= input ? { name: prefix + i, type: "*", link: null } : { name: prefix + i, type: "*", links: [] };
                }
                node[side] = ordered;
            }
        }
    }

    // -------- extension
    app.registerExtension({
        name: "Lightx02.PipeHub.UI.anyIO.v7.4",
        setup() {
            dotStyles = document.createElement("style");
            document.head.append(dotStyles);
            app.canvas.canvas.addEventListener("litegraph:set-graph", () => scheduleSync(app.canvas.graph));
            scheduleSync(app.canvas.graph);
        },
        afterConfigureGraph() { scheduleSync(app.canvas?.graph); },
        beforeConfigureGraph(graph) {
            restoreSlotOrder(graph);
            for (const subgraph of graph.definitions?.subgraphs ?? []) restoreSlotOrder(subgraph);
        },
        beforeRegisterNodeDef(nodeType, nodeData) {
            const universal = nodeData?.name === UNIVERSAL_CLASS;
            const fixed = fixedPipe.test(nodeData?.name);
            if (nodeData?.name !== HUB_CLASS && !universal && !fixed) return;

            const onCreated = nodeType.prototype.onNodeCreated;
            const onConn = nodeType.prototype.onConnectionsChange;
            const onMenu = nodeType.prototype.getExtraMenuOptions;

            nodeType.prototype.onConnectionsChange = function () {
                const ret = onConn ? onConn.apply(this, arguments) : undefined;
                scheduleSync(this.graph);
                return ret;
            };
            const onRemoved = nodeType.prototype.onRemoved;
            nodeType.prototype.onRemoved = function () {
                scheduleSync(this.graph || app.canvas?.graph);
                return onRemoved?.apply(this, arguments);
            };
            if (fixed) return;

            nodeType.prototype.onNodeCreated = function () {
                if (!universal) this.title = TITLE;
                this.__pairMeta = this.__pairMeta || {};
                if (universal) resizeHub(this, null);
                else this.addWidget?.("button", "Fix", null, () => syncGraph(this.graph));
                setTimeout(() => scheduleSync(this.graph), 0);

                if (onCreated) onCreated.apply(this, arguments);
            };

            nodeType.prototype.getExtraMenuOptions = function (_, options) {
                options.push({ content: "Fix Pipe Network", callback: () => syncGraph(this.graph) });
                if (onMenu) onMenu.apply(this, arguments);
            };

        },
    });

})();

