(function () {
    "use strict";
    const $ = (id) => document.getElementById(id);
    const video = $("video"), canvas = $("canvas"), snap = $("snap");
    const retake = $("retake"), save = $("save"), imgData = $("image_data");
    const errorBox = $("error");
    const ctx = canvas.getContext("2d");
    let stream = null;

    function showError(msg) {
        errorBox.textContent = msg;
        errorBox.style.display = "block";
    }
    function stopCamera() {
        if (stream) {
            stream.getTracks().forEach((t) => t.stop());
            stream = null;
        }
    }

    async function startCamera() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            showError("Camera is not available. Open Odoo over HTTPS (or localhost) and use a modern browser.");
            return;
        }
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 1280 }, height: { ideal: 720 } },
                audio: false,
            });
            video.srcObject = stream;
            snap.disabled = false;
        } catch (err) {
            console.error("Webcam error:", err);
            showError("Could not access the camera. Please allow camera permission and check that no other app is using it.");
        }
    }

    snap.addEventListener("click", () => {
        const w = video.videoWidth, h = video.videoHeight;
        if (!w || !h) { return; }
        const side = Math.min(w, h); // centre square crop, matches the avatar shape
        canvas.width = canvas.height = Math.min(side, 1024);
        ctx.drawImage(video, (w - side) / 2, (h - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
        imgData.value = canvas.toDataURL("image/jpeg", 0.92);
        save.disabled = false;
        retake.disabled = false;
    });

    retake.addEventListener("click", () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        imgData.value = "";
        save.disabled = true;
        retake.disabled = true;
    });

    $("save_form").addEventListener("submit", (ev) => {
        if (!imgData.value) {
            ev.preventDefault();
            return;
        }
        save.disabled = true;
    });

    window.addEventListener("pagehide", stopCamera);
    startCamera();
})();
