(() => {
    "use strict";

    const BUTTON_ID = "optiblack-crm-whatsapp-button";
    const METHOD =
        "whatsapp_inbox.api.webhook.find_or_create_crm_conversation";
    const STATUS_METHOD =
        "whatsapp_inbox.api.webhook.get_crm_whatsapp_status";

    let lastRouteKey = "";
    let updateTimer = null;

    function getRouteInfo() {
        const pathname = window.location.pathname.replace(/\/+$/, "");
        const decodedPath = decodeURIComponent(pathname);

        const patterns = [
            {
                regex: /\/crm\/leads\/([^/?#]+)$/i,
                doctype: "CRM Lead",
            },
            {
                regex: /\/crm\/lead\/([^/?#]+)$/i,
                doctype: "CRM Lead",
            },
            {
                regex: /\/crm\/deals\/([^/?#]+)$/i,
                doctype: "CRM Deal",
            },
            {
                regex: /\/crm\/deal\/([^/?#]+)$/i,
                doctype: "CRM Deal",
            },
            {
                regex: /\/app\/crm-lead\/([^/?#]+)$/i,
                doctype: "CRM Lead",
            },
            {
                regex: /\/app\/crm-deal\/([^/?#]+)$/i,
                doctype: "CRM Deal",
            },
        ];

        for (const pattern of patterns) {
            const match = decodedPath.match(pattern.regex);

            if (match && match[1]) {
                return {
                    doctype: pattern.doctype,
                    docname: match[1],
                };
            }
        }

        return null;
    }

    function removeButton() {
        document.getElementById(BUTTON_ID)?.remove();
        lastRouteKey = "";
    }

    function showMessage(message, indicator = "blue") {
        if (window.frappe?.show_alert) {
            window.frappe.show_alert({
                message,
                indicator,
            });
            return;
        }

        console.info(message);
    }

    function openWhatsAppConversation(routeInfo, button) {
        if (!window.frappe?.call) {
            alert(
                "Frappe API is not available on this page. " +
                "Please refresh and try again."
            );
            return;
        }

        const oldHtml = button.innerHTML;

        button.disabled = true;
        button.classList.add("is-loading");
        button.innerHTML = `
            <span class="optiblack-wa-spinner"></span>
            Opening…
        `;

        window.frappe.call({
            method: METHOD,
            args: {
                doctype: routeInfo.doctype,
                docname: routeInfo.docname,
            },
            freeze: true,
            freeze_message: "Opening WhatsApp conversation…",
            callback(response) {
                const result = response?.message;

                if (!result?.conversation) {
                    button.disabled = false;
                    button.classList.remove("is-loading");
                    button.innerHTML = oldHtml;
                    return;
                }

                showMessage(
                    result.created
                        ? "WhatsApp conversation created"
                        : "WhatsApp conversation opened",
                    "green"
                );

                window.location.href =
                    "/app/wa-inbox?conversation="
                    + encodeURIComponent(result.conversation);
            },
            error() {
                button.disabled = false;
                button.classList.remove("is-loading");
                button.innerHTML = oldHtml;
            },
        });
    }

    function updateUnreadBadge(routeInfo, button) {
        if (!window.frappe?.call) return;

        window.frappe.call({
            method: STATUS_METHOD,
            args: {
                doctype: routeInfo.doctype,
                docname: routeInfo.docname,
            },
            callback(response) {
                const result = response?.message || {};
                const unread = Number(result.unread_count || 0);

                const badge = button.querySelector(
                    ".optiblack-wa-unread"
                );

                if (!badge) return;

                if (unread > 0) {
                    badge.textContent =
                        unread > 99 ? "99+" : String(unread);
                    badge.hidden = false;
                } else {
                    badge.hidden = true;
                }
            },
        });
    }

    function createButton(routeInfo) {
        const button = document.createElement("button");

        button.id = BUTTON_ID;
        button.type = "button";
        button.className = "optiblack-crm-wa-button";
        button.dataset.doctype = routeInfo.doctype;
        button.dataset.docname = routeInfo.docname;

        button.innerHTML = `
            <span class="optiblack-wa-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                    <path
                        fill="currentColor"
                        d="M12.04 2a9.84 9.84 0 0 0-8.43 14.91L2 22l5.23-1.54A9.96 9.96 0 1 0 12.04 2Zm0 17.99a8.1 8.1 0 0 1-4.13-1.13l-.3-.18-3.1.91.93-3.02-.2-.31A8.12 8.12 0 1 1 12.04 20Zm4.45-6.08c-.24-.12-1.44-.71-1.66-.79-.22-.08-.38-.12-.54.12-.16.24-.62.79-.76.95-.14.16-.28.18-.52.06-.24-.12-1.03-.38-1.96-1.21-.72-.64-1.21-1.44-1.35-1.68-.14-.24-.01-.37.11-.49.11-.11.24-.28.36-.42.12-.14.16-.24.24-.4.08-.16.04-.3-.02-.42-.06-.12-.54-1.31-.74-1.79-.2-.47-.4-.4-.54-.41h-.46c-.16 0-.42.06-.64.3-.22.24-.84.82-.84 2s.86 2.32.98 2.48c.12.16 1.69 2.58 4.1 3.62.57.25 1.02.4 1.37.51.58.18 1.1.16 1.51.1.46-.07 1.44-.59 1.64-1.16.2-.57.2-1.06.14-1.16-.06-.1-.22-.16-.46-.28Z"
                    />
                </svg>
            </span>

            <span class="optiblack-wa-label">
                WhatsApp
            </span>

            <span
                class="optiblack-wa-unread"
                hidden
            ></span>
        `;

        button.addEventListener("click", () => {
            openWhatsAppConversation(routeInfo, button);
        });

        document.body.appendChild(button);
        updateUnreadBadge(routeInfo, button);
    }

    function ensureButton() {
        const routeInfo = getRouteInfo();

        if (!routeInfo) {
            removeButton();
            return;
        }

        const routeKey =
            routeInfo.doctype + "::" + routeInfo.docname;

        const existingButton =
            document.getElementById(BUTTON_ID);

        if (
            existingButton
            && existingButton.dataset.doctype === routeInfo.doctype
            && existingButton.dataset.docname === routeInfo.docname
        ) {
            return;
        }

        existingButton?.remove();
        lastRouteKey = routeKey;
        createButton(routeInfo);
    }

    function scheduleUpdate() {
        window.clearTimeout(updateTimer);

        updateTimer = window.setTimeout(
            ensureButton,
            150
        );
    }

    const observer = new MutationObserver(scheduleUpdate);

    function start() {
        ensureButton();

        observer.observe(document.documentElement, {
            childList: true,
            subtree: true,
        });

        window.addEventListener("popstate", scheduleUpdate);
        window.addEventListener("hashchange", scheduleUpdate);

        const originalPushState = history.pushState;
        const originalReplaceState = history.replaceState;

        history.pushState = function (...args) {
            const result = originalPushState.apply(this, args);
            scheduleUpdate();
            return result;
        };

        history.replaceState = function (...args) {
            const result = originalReplaceState.apply(this, args);
            scheduleUpdate();
            return result;
        };

        window.setInterval(ensureButton, 1500);
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            start,
            { once: true }
        );
    } else {
        start();
    }
})();
