(function () {
    "use strict";

    function init() {
        const modal = document.getElementById("release_notes_modal");
        if (!modal) return;

        function markSeen() {
            fetch(modal.dataset.seenUrl, {
                method: "POST",
                keepalive: true,
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({digest: modal.dataset.digest}),
            }).catch(() => {
                // A failed request leaves the note unread.
            });
        }

        // Bootstrap 4 emits modal events through jQuery only.
        if (window.jQuery?.fn.modal) {
            window.jQuery(modal).one("hide.bs.modal", markSeen).modal("show");
        } else if (window.bootstrap?.Modal) {
            modal.addEventListener("hide.bs.modal", markSeen, {once: true});
            new window.bootstrap.Modal(modal).show();
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
