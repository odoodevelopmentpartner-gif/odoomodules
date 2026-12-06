document.addEventListener("DOMContentLoaded", function () {
    const video   = document.getElementById('video');
    const canvas  = document.getElementById('canvas');
    const snap    = document.getElementById('snap');
    const imgData = document.getElementById('image_data');
    const ctx     = canvas.getContext('2d');

    navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 } })
        .then(function (stream) {
            video.srcObject = stream;

            video.addEventListener('loadedmetadata', function () {
                // Set canvas internal resolution = video resolution
                canvas.width  = video.videoWidth;
                canvas.height = video.videoHeight;

                // Set canvas display size = video display size
                const videoRect = video.getBoundingClientRect();
                canvas.style.width  = videoRect.width  + 'px';
                canvas.style.height = videoRect.height + 'px';
            });
        })
        .catch(function (err) {
            console.error("Webcam error:", err);
            alert("Could not access webcam. Please allow camera permission.");
        });

    snap.addEventListener('click', function () {
        // Re-sync sizes at capture time
        canvas.width  = video.videoWidth;
        canvas.height = video.videoHeight;

        const videoRect = video.getBoundingClientRect();
        canvas.style.width  = videoRect.width  + 'px';
        canvas.style.height = videoRect.height + 'px';

        // Draw full frame
        ctx.drawImage(video, 0, 0, video.videoWidth, video.videoHeight);
        imgData.value = canvas.toDataURL('image/png');
    });

    // Re-sync on window resize
    window.addEventListener('resize', function () {
        if (video.videoWidth) {
            const videoRect = video.getBoundingClientRect();
            canvas.style.width  = videoRect.width  + 'px';
            canvas.style.height = videoRect.height + 'px';
        }
    });
});