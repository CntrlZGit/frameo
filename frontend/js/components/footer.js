
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    APP_CONFIG,
    ROUTES,
} from "../core/config.js";

import {
    buildRoute,
} from "../core/router.js";

import {
    createElement,
    replaceContent,
    requireElement,
} from "../utils/dom.js";

import {
    getAttributionNotice,
} from "../services/tmdbService.js";

import {
    getAIDisclosureNotice,
} from "../services/geminiService.js";

/* ============================================================
   FOOTER CONFIGURATION
   ============================================================ */

const EXTERNAL_LINKS = Object.freeze({

    movieLens:
        "https://grouplens.org/datasets/movielens/",

    tmdb:
        "https://www.themoviedb.org/",

    gemini:
        "https://ai.google.dev/",

    developer:
        "https://github.com/CntrlZGit",

});

/* ============================================================
   COMPONENT STATE
   ============================================================ */

let footerContainer = null;

let initialized = false;

/* ============================================================
   EXTERNAL LINK CREATION
   ============================================================ */

function createExternalLink(label, url) {

    return createElement(

        "a",

        {

            className: "text-link",

            text: label,

            attributes: {

                href: url,

                target: "_blank",

                rel: "noopener noreferrer",

                title: `${label} (opens in a new tab)`,

            },

        }
    );
}

/* ============================================================
   INTERNAL LINK CREATION
   ============================================================ */

function createInternalLink(label, route) {

    return createElement(

        "a",

        {

            className: "text-link",

            text: label,

            attributes: {

                href: buildRoute(route),

            },

        }
    );
}

/* ============================================================
   SEPARATOR CREATION
   ============================================================ */

function createSeparator() {

    return createElement("span", {
        className: "footer-separator",
        text: " · ",
        attributes: {
            "aria-hidden": "true",
        },
    });
}

/* ============================================================
   PROJECT IDENTITY
   ============================================================ */

function createProjectIdentity() {

    return createElement(

        "p",

        {

            children: [

                createElement(

                    "strong",

                    {

                        text: APP_CONFIG.name,

                    }
                ),

                createSeparator(),

                createElement(

                    "span",

                    {

                        text: APP_CONFIG.tagline,

                    }
                ),

                createSeparator(),

                createElement(

                    "span",

                    {

                        text: `v${APP_CONFIG.version}`,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   DEVELOPER INFORMATION
   ============================================================ */

function createDeveloperInformation() {

    return createElement(

        "p",

        {

            children: [

                "Developed by ",

                createExternalLink(

                    APP_CONFIG.developer,

                    EXTERNAL_LINKS.developer

                ),

            ],

        }
    );
}

/* ============================================================
   FOOTER NAVIGATION
   ============================================================ */

function createFooterNavigation() {

    return createElement(

        "nav",

        {

            attributes: {

                "aria-label": "Footer navigation",

            },

            children: [

                createInternalLink(

                    "Home",

                    ROUTES.HOME

                ),

                createSeparator(),

                createInternalLink(

                    "Explore",

                    ROUTES.EXPLORE

                ),

                createSeparator(),

                createInternalLink(

                    "AI Assistant",

                    ROUTES.ASSISTANT

                ),

            ],

        }
    );
}

/* ============================================================
   MOVIELENS ATTRIBUTION
   ============================================================ */

function createMovieLensAttribution() {

    return createElement(

        "p",

        {

            children: [

                "Movie ratings and catalog data provided by ",

                createExternalLink(

                    "MovieLens",

                    EXTERNAL_LINKS.movieLens

                ),

                " from GroupLens Research.",

            ],

        }
    );
}

/* ============================================================
   TMDB ATTRIBUTION
   ============================================================ */

function createTMDBAttribution() {

    return createElement(

        "div",

        {

            children: [

                createElement(

                    "p",

                    {

                        children: [

                            "Cinematic artwork and metadata provided by ",

                            createExternalLink(

                                "TMDB",

                                EXTERNAL_LINKS.tmdb

                            ),

                            " when available.",

                        ],

                    }
                ),

                createElement(

                    "p",

                    {

                        text: getAttributionNotice(),

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   ARTIFICIAL INTELLIGENCE DISCLOSURE
   ============================================================ */

function createAIAttribution() {

    return createElement(

        "div",

        {

            children: [

                createElement(

                    "p",

                    {

                        children: [

                            "AI features powered by ",

                            createExternalLink(

                                "Google Gemini",

                                EXTERNAL_LINKS.gemini

                            ),

                            ".",

                        ],

                    }
                ),

                createElement(

                    "p",

                    {

                        text: getAIDisclosureNotice(),

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   PROJECT DISCLAIMER
   ============================================================ */

function createProjectDisclaimer() {

    return createElement(

        "p",

        {

            text:
                "FRAMEO is an independent educational movie "
                + "discovery and recommendation project. "
                + "It does not host or stream movies.",

        }
    );
}

/* ============================================================
   FOOTER RENDERING
   ============================================================ */

export function renderFooter() {

    if (!footerContainer) {

        return;
    }

    replaceContent(

        footerContainer,

        createProjectIdentity(),

        createFooterNavigation(),

        createElement("hr"),

        createMovieLensAttribution(),

        createTMDBAttribution(),

        createAIAttribution(),

        createProjectDisclaimer(),

        createDeveloperInformation()

    );
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeFooter() {

    if (initialized) {

        return;
    }

    footerContainer =
        requireElement("#app-footer");

    renderFooter();

    initialized = true;
}

/* ============================================================
   COMPONENT CLEANUP
   ============================================================ */

export function destroyFooter() {

    if (footerContainer) {

        footerContainer.replaceChildren();
    }

    footerContainer = null;

    initialized = false;
}

/* ============================================================
   PUBLIC FOOTER COMPONENT
   ============================================================ */

export const footer = Object.freeze({

    initializeFooter,

    renderFooter,

    destroyFooter,

});

export default footer;
