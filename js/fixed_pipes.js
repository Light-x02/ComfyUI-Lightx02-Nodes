// Developed by Light-x02
// https://github.com/Light-x02/ComfyUI-Lightx02-Nodes

import { app } from "/scripts/app.js";

(function () {
    const fixedPipe = /^Pipe_(5|10|20|30|40)CH_Any$/;
    const isFixed = (node) => fixedPipe.test(node?.comfyClass ?? node?.type);
    let dotStyles;
    let active = true;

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

            if (node.type === "Reroute" || node.comfyClass === "Reroute") {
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

    function sourceMeta(origin) {
        if (!origin) return null;
        const { node, out, link } = origin;
        if (isFixed(node) && link.origin_slot > 0) {
            const meta = node.__pairMeta?.[link.origin_slot];
            return meta && { ...meta, color: link.color || meta.color };
        }
        const type = out?.type && out.type !== "*" ? out.type : link.type;
        const concrete = typeof type === "string" && type !== "*";
        const label = out?.label || (concrete ? type : out?.name);
        return { label, type: concrete ? type : null, color: link.color };
    }
    function renderChannels(node, origins, up, rules) {
        node.__pairMeta = {};
        for (let k = 1; k < node.inputs.length; k++) {
            const input = node.inputs[k], output = node.outputs[k];
            const meta = input.link != null ? sourceMeta(origins[k]) : up?.__pairMeta?.[k];
            if (meta) node.__pairMeta[k] = meta;
            const label = meta?.type || meta?.label;
            const type = meta?.type;
            const palette = globalThis.LGraphCanvas?.link_type_colors;
            const color = meta?.color || (type ? palette?.[type] || "#AAA" : undefined);
            for (const slot of [input, output]) {
                if (!slot) continue;
                slot.localized_name = label || slot.name;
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
    const pendingGraphs = new WeakSet();
    function syncGraph(graph) {
        const root = graph.rootGraph || graph;
        const seen = new Set();
        const rules = [];
        function visit(node) {
            if (seen.has(node)) return;
            seen.add(node);
            const pipeInput = node.inputs.find(slot => slot.name === "pipe");
            const origin = ultimateOriginOut(node.graph, pipeInput?.link);
            const up = origin?.out?.name === "pipe" && isFixed(origin.node) ? origin.node : null;
            if (up) visit(up);
            const origins = [];
            for (let k = 1; k < node.inputs.length; k++) {
                if (node.inputs[k].link == null) continue;
                const origin = ultimateOriginOut(node.graph, node.inputs[k].link);
                if (isFixed(origin?.node)) visit(origin.node);
                origins[k] = origin;
            }
            renderChannels(node, origins, up, dotStyles && node.graph === app.canvas?.graph ? rules : null);
        }
        for (const g of [root, ...(root.subgraphs?.values() ?? [])]) {
            for (const node of g._nodes) if (isFixed(node)) visit(node);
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

    app.registerExtension({
        name: "Lightx02.FixedPipes",
        init() {
            // Studio handles fixed pipes too, including chains that cross a Universal.
            active = !app.extensions.some(ext => ext.name === "ImageStudio.PipeUniversal");
        },
        setup() {
            if (!active) return;
            dotStyles = document.createElement("style");
            document.head.append(dotStyles);
            app.canvas.canvas.addEventListener("litegraph:set-graph", () => scheduleSync(app.canvas.graph));
            scheduleSync(app.canvas.graph);
        },
        afterConfigureGraph() { if (active) scheduleSync(app.canvas?.graph); },
        beforeRegisterNodeDef(nodeType, nodeData) {
            if (!active || !fixedPipe.test(nodeData?.name)) return;
            const onConn = nodeType.prototype.onConnectionsChange;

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
        },
    });

})();
