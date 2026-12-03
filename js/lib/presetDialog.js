function askPreset(control, action, title) {
    return new Promise((resolve) => {
        const dialog = document.createElement("dialog");
        dialog.setAttribute("aria-label", title);
        const form = document.createElement("form");
        form.method = "dialog";
        const label = document.createElement("label");
        label.textContent = title;
        label.append(control);
        const submit = document.createElement("button");
        submit.value = "apply";
        submit.textContent = action;
        submit.disabled = control.disabled;
        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.textContent = "Cancel";
        cancel.onclick = () => dialog.close();
        form.append(label, submit, cancel);
        dialog.append(form);
        document.body.append(dialog);
        dialog.addEventListener("close", () => {
            const value = dialog.returnValue === "apply" ? control.value : null;
            dialog.remove();
            resolve(value);
        }, { once: true });
        dialog.showModal();
        if (!control.disabled) control.focus();
    });
}

export function selectPreset(names, action) {
    const select = document.createElement("select");
    for (const name of names) select.add(new Option(name, name));
    if (!names.length) {
        select.add(new Option("No presets", ""));
        select.disabled = true;
    }
    return askPreset(select, action, "Preset");
}

export function requestPresetName(title, initial = "") {
    const input = document.createElement("input");
    input.value = initial;
    input.required = true;
    return askPreset(input, "OK", title);
}

export function mountPresetDialog(wrap, box, title, close) {
    const previous = document.activeElement;
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", title);
    const dismiss = () => {
        wrap.remove();
        if (previous?.isConnected) previous.focus();
    };
    close.onclick = dismiss;
    wrap.addEventListener("mousedown", (event) => {
        if (event.target === wrap) dismiss();
    });
    wrap.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            event.stopPropagation();
            dismiss();
        } else if (event.key === "Tab") {
            const controls = box.querySelectorAll("button:not(:disabled), select:not(:disabled), input:not(:disabled)");
            const first = controls[0], last = controls[controls.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        }
    });
    document.body.append(wrap);
    close.focus();
}
