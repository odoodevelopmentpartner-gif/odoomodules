(function () {
    "use strict";
    const $ = (id) => document.getElementById(id);
    const token = document.body.dataset.token;
    const input = $("code");
    let busy = false, resetTimer, lastCode = "", lastAt = 0;

    function show(data) {
        $("status").className = data.result;
        $("status").textContent = data.message;
        // Card HTML is rendered and escaped by the server (QWeb)
        $("card").innerHTML = data.card || "";
        const list = $("details");
        list.textContent = "";
        const rows = [["Name", data.name], ["Job", data.job], ["Department", data.department],
                      ["Card no.", data.number], ["Time", data.time], ["Hours today", data.hours_today]];
        for (const [label, value] of rows) {
            if (value === undefined || value === "") continue;
            const dt = document.createElement("dt"), dd = document.createElement("dd");
            dt.textContent = label;
            dd.textContent = value;
            list.append(dt, dd);
        }
        clearTimeout(resetTimer);
        resetTimer = setTimeout(() => {
            $("status").className = "";
            $("status").textContent = "Waiting for a card";
            $("card").innerHTML = "";
            list.textContent = "";
        }, 8000);
    }

    async function scan(code) {
        if (busy || !code) return;
        busy = true;
        try {
            const response = await fetch("/id_card/kiosk/scan", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({jsonrpc: "2.0", method: "call", params: {token, code}}),
            });
            const body = await response.json();
            show(body.result || {result: "error", message: "Scan failed. Try again."});
        } catch {
            show({result: "error", message: "No connection. Try again."});
        }
        busy = false;
    }

    input.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
            scan(input.value.trim());
            input.value = "";
        }
    });
    // USB scanners type like a keyboard, so keep the box focused
    document.addEventListener("click", (ev) => { if (ev.target.tagName !== "BUTTON") input.focus(); });

    $("camera").addEventListener("click", async () => {
        if (!window.ZXing || !navigator.mediaDevices) {
            show({result: "error", message: "The camera needs HTTPS or localhost."});
            return;
        }
        $("video").style.display = "block";
        $("camera").style.display = "none";
        try {
            await new window.ZXing.BrowserMultiFormatReader().decodeFromVideoDevice(undefined, "video", (result) => {
                if (!result) return;
                const code = result.getText(), now = Date.now();
                if (code !== lastCode || now - lastAt > 5000) {
                    lastCode = code;
                    lastAt = now;
                    scan(code);
                }
            });
        } catch {
            $("video").style.display = "none";
            $("camera").style.display = "";
            show({result: "error", message: "Camera not available. Allow access and try again."});
        }
    });
    // Web NFC: Chrome on Android over HTTPS. USB NFC readers type into the box instead.
    $("nfc").addEventListener("click", async () => {
        if (!("NDEFReader" in window)) {
            show({result: "error", message: "Phone NFC needs Chrome on Android over HTTPS."});
            return;
        }
        try {
            const reader = new window.NDEFReader();
            await reader.scan();
            reader.onreading = (ev) => {
                const code = ev.serialNumber, now = Date.now();
                if (code && (code !== lastCode || now - lastAt > 5000)) {
                    lastCode = code;
                    lastAt = now;
                    scan(code);
                }
            };
            reader.onreadingerror = () => show({result: "error", message: "Could not read this tag."});
            $("nfc").style.display = "none";
        } catch {
            show({result: "error", message: "NFC not available. Turn it on and allow access."});
        }
    });
    setInterval(() => { $("clock").textContent = new Date().toLocaleString(); }, 1000);
})();
