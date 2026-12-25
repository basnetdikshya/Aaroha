
document.addEventListener("DOMContentLoaded", function () {

    // =========================================
    // SEAMLESS HORIZONTAL PROMOTIONAL BELT
    // =========================================

    const tickerTrack = document.getElementById("homeTickerTrack");

    if (tickerTrack) {

        const originalGroup = tickerTrack.querySelector(
            ".home-ticker-group"
        );

        if (originalGroup) {

            // Duplicate the original messages for continuous movement
            const duplicateGroup = originalGroup.cloneNode(true);

            duplicateGroup.setAttribute("aria-hidden", "true");

            // Make duplicate links non-focusable
            duplicateGroup.querySelectorAll("a").forEach(function (link) {
                link.setAttribute("tabindex", "-1");
            });

            tickerTrack.appendChild(duplicateGroup);

            // Pause animation when user focuses a belt link
            tickerTrack.querySelectorAll(".ticker-item").forEach(function (link) {

                link.addEventListener("focus", function () {
                    tickerTrack.style.animationPlayState = "paused";
                });

                link.addEventListener("blur", function () {
                    tickerTrack.style.animationPlayState = "";
                });

            });

        }

    }

});
