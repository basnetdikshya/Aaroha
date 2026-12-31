
document.addEventListener("DOMContentLoaded", function () {

    // ==========================================
    // AAROHA MOVING PROMOTIONAL BELT
    // ==========================================

    const tickerTrack = document.getElementById("homeTickerTrack");

    if (tickerTrack) {

        const originalGroup = tickerTrack.querySelector(".home-ticker-group");

        if (originalGroup) {

            // Remove any previous duplicate
            const existingDuplicate = tickerTrack.querySelector(
                ".home-ticker-group.clone"
            );

            if (existingDuplicate) {
                existingDuplicate.remove();
            }

            // Create an identical group for seamless movement
            const duplicateGroup = originalGroup.cloneNode(true);

            duplicateGroup.classList.add("clone");
            duplicateGroup.setAttribute("aria-hidden", "true");

            // Add duplicate beside original
            tickerTrack.appendChild(duplicateGroup);
        }
    }

    // ==========================================
    // AAROHA QR CODE
    // ==========================================

    const qrContainer = document.getElementById("aarohaQr");

    if (qrContainer) {

        qrContainer.innerHTML = "";

        if (typeof QRCode !== "undefined") {

            new QRCode(qrContainer, {
                text: window.location.origin + "/",
                width: 76,
                height: 76,
                colorDark: "#174832",
                colorLight: "#ffffff",
                correctLevel: QRCode.CorrectLevel.H
            });

        } else {
            qrContainer.textContent = "QR code unavailable.";
        }
    }

});
