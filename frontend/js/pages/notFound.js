
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "../core/config.js";

import {
    buildRoute,
} from "../core/router.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

function createAction(label, route, icon, variant) {
    return createElement("a", {
        className: `btn btn-${variant}`,
        attributes: {
            href: buildRoute(route),
        },
        children: [
            createIcon(icon, { size: 20 }),
            label,
        ],
    });
}

/* PUBLIC NOT FOUND PAGE */

export async function renderNotFoundPage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    const page = createElement("div", {
        className:
            "page-container not-found-page page-enter",

        children: [
            createIcon("film", {
                size: 72,
            }),

            createElement("div", {
                className: "not-found-code",
                text: "404",
                attributes: {
                    "aria-hidden": "true",
                },
            }),

            createElement("h1", {
                className: "page-title",
                text: "Page not found",
            }),

            createElement("p", {
                className: "not-found-description",
                text:
                    "This scene seems to be missing. "
                    + "The page you are looking for does not exist.",
            }),

            createElement("div", {
                className: "btn-group",
                children: [
                    createAction(
                        "Back to home",
                        ROUTES.HOME,
                        "home",
                        "primary"
                    ),

                    createAction(
                        "Explore movies",
                        ROUTES.EXPLORE,
                        "compass",
                        "secondary"
                    ),
                ],
            }),
        ],
    });

    replaceContent(main, page);

    setBusy(main, false);

    return page;
}

export const notFoundPage = Object.freeze({
    render: renderNotFoundPage,
});

export default notFoundPage;
