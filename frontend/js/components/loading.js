
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { UI_CONFIG } from "../core/config.js";

import {
    createElement,
    replaceContent,
    setBusy,
} from "../utils/dom.js";

/* ============================================================
   LOADING CONFIGURATION
   ============================================================ */

const SPINNER_SIZES = new Set([
    "sm",
    "md",
    "lg",
]);

const MAX_SKELETON_COUNT = 100;

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateSkeletonCount(count) {

    if (
        !Number.isInteger(count)
        || count < 1
        || count > MAX_SKELETON_COUNT
    ) {

        throw new TypeError(
            "Invalid skeleton count."
        );
    }

    return count;
}

function validateContainer(container) {

    if (!(container instanceof HTMLElement)) {

        throw new TypeError(
            "A valid HTML container is required."
        );
    }

    return container;
}

/* ============================================================
   SPINNER COMPONENT
   ============================================================ */

export function createSpinner({

    size = "md",

    label = "Loading",

    decorative = false,

} = {}) {

    if (!SPINNER_SIZES.has(size)) {

        throw new TypeError(
            "Invalid spinner size."
        );
    }

    const className = [

        "spinner",

        size !== "md"
            ? `spinner-${size}`
            : "",

    ].filter(Boolean).join(" ");

    return createElement(

        "span",

        {

            className,

            attributes: {

                role:
                    decorative ? null : "status",

                "aria-label":
                    decorative ? null : label,

                "aria-hidden":
                    decorative ? "true" : null,

            },

        }
    );
}

/* ============================================================
   GENERAL LOADING STATE
   ============================================================ */

export function createLoadingState({

    title = "Loading",

    message = "Please wait while we prepare your content.",

    size = "lg",

} = {}) {

    return createElement(

        "div",

        {

            className: "loading-state",

            attributes: {

                role: "status",

                "aria-live": "polite",

                "aria-atomic": "true",

            },

            children: [

                createSpinner({

                    size,

                    decorative: true,

                }),

                createElement(

                    "h2",

                    {

                        className: "state-title",

                        text: title,

                    }
                ),

                message

                    ? createElement(

                        "p",

                        {

                            className: "state-description",

                            text: message,

                        }
                    )

                    : null,

            ],

        }
    );
}

/* ============================================================
   SKELETON ELEMENTS
   ============================================================ */

export function createSkeleton({

    className = "",

} = {}) {

    return createElement(

        "div",

        {

            className: [

                "skeleton",

                className,

            ].filter(Boolean).join(" "),

            attributes: {

                "aria-hidden": "true",

            },

        }
    );
}

/* ============================================================
   TEXT SKELETONS
   ============================================================ */

export function createTextSkeleton({

    short = false,

} = {}) {

    return createSkeleton({

        className: short

            ? "skeleton-text skeleton-text-short"

            : "skeleton-text",

    });
}

/* ============================================================
   MOVIE CARD SKELETON
   ============================================================ */

export function createMovieCardSkeleton() {

    return createElement(

        "article",

        {

            className:
                "movie-card movie-card-skeleton",

            attributes: {

                "aria-hidden": "true",

            },

            children: [

                createSkeleton({

                    className: "skeleton-poster",

                }),

                createElement(

                    "div",

                    {

                        className: "movie-card-info",

                        children: [

                            createTextSkeleton(),

                            createTextSkeleton({

                                short: true,

                            }),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   MOVIE COLLECTION SKELETON
   ============================================================ */

export function createMovieCollectionSkeleton({

    count = UI_CONFIG.skeletonCount,

    horizontal = false,

    label = "Loading movies",

} = {}) {

    const validatedCount =
        validateSkeletonCount(count);

    const cards = Array.from(

        {
            length: validatedCount,
        },

        () => createMovieCardSkeleton()
    );

    return createElement(

        "div",

        {

            attributes: {

                role: "status",

                "aria-live": "polite",

            },

            children: [

                createElement(

                    "span",

                    {

                        className: "sr-only",

                        text: label,

                    }
                ),

                createElement(

                    "div",

                    {

                        className: horizontal

                            ? "movie-row"

                            : "movie-grid",

                        attributes: {

                            "aria-hidden": "true",

                        },

                        children: cards,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   FEATURED HERO SKELETON
   ============================================================ */

export function createHeroSkeleton() {

    return createElement(

        "div",

        {

            className: "featured-hero skeleton",

            attributes: {

                role: "status",

            },

            children: [

                createElement(

                    "span",

                    {

                        className: "sr-only",

                        text: "Loading featured movies",

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "hero-content",

                        attributes: {

                            "aria-hidden": "true",

                        },

                        children: [

                            createTextSkeleton({

                                short: true,

                            }),

                            createTextSkeleton(),

                            createTextSkeleton(),

                            createTextSkeleton({

                                short: true,

                            }),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   MOVIE DETAILS SKELETON
   ============================================================ */

export function createMovieDetailsSkeleton() {

    return createElement(

        "div",

        {

            className: "movie-details-page",

            attributes: {

                role: "status",

            },

            children: [

                createElement(

                    "span",

                    {

                        className: "sr-only",

                        text: "Loading movie details",

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "movie-details-header",

                        attributes: {

                            "aria-hidden": "true",

                        },

                        children: [

                            createSkeleton({

                                className:
                                    "movie-details-poster skeleton-poster",

                            }),

                            createElement(

                                "div",

                                {

                                    className:
                                        "movie-details-info",

                                    children: [

                                        createTextSkeleton(),

                                        createTextSkeleton({

                                            short: true,

                                        }),

                                        createTextSkeleton(),

                                        createTextSkeleton(),

                                        createTextSkeleton(),

                                        createTextSkeleton({

                                            short: true,

                                        }),

                                    ],

                                }
                            ),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   STATISTICS SKELETON
   ============================================================ */

export function createStatisticsSkeleton({

    count = 3,

} = {}) {

    const validatedCount =
        validateSkeletonCount(count);

    const cards = Array.from(

        {
            length: validatedCount,
        },

        () => createElement(

            "div",

            {

                className: "stat-card",

                attributes: {

                    "aria-hidden": "true",

                },

                children: [

                    createTextSkeleton(),

                    createTextSkeleton({

                        short: true,

                    }),

                ],

            }
        )
    );

    return createElement(

        "div",

        {

            className: "profile-statistics",

            attributes: {

                role: "status",

            },

            children: [

                createElement(

                    "span",

                    {

                        className: "sr-only",

                        text: "Loading statistics",

                    }
                ),

                cards,

            ],

        }
    );
}

/* ============================================================
   AI ASSISTANT TYPING INDICATOR
   ============================================================ */

export function createTypingIndicator() {

    return createElement(

        "div",

        {

            className: "chat-typing",

            attributes: {

                role: "status",

                "aria-live": "polite",

            },

            children: [

                createSpinner({

                    size: "sm",

                    decorative: true,

                }),

                createElement(

                    "span",

                    {

                        text: "FRAMEO AI is thinking...",

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   CONTAINER LOADING MANAGEMENT
   ============================================================ */

export function showLoading(

    container,

    options = {}

) {

    validateContainer(container);

    const loadingState =
        createLoadingState(options);

    setBusy(container, true);

    replaceContent(

        container,

        loadingState
    );

    return loadingState;
}

export function showMovieSkeletons(

    container,

    options = {}

) {

    validateContainer(container);

    const skeleton =
        createMovieCollectionSkeleton(options);

    setBusy(container, true);

    replaceContent(

        container,

        skeleton
    );

    return skeleton;
}

export function finishLoading(

    container,

    ...children

) {

    validateContainer(container);

    replaceContent(

        container,

        ...children
    );

    setBusy(container, false);

    return container;
}

/* ============================================================
   BUTTON LOADING MANAGEMENT
   ============================================================ */

const buttonLoadingStates = new WeakMap();

export function setButtonLoading(

    button,

    loading = true,

    {

        label = "Loading...",

    } = {}

) {

    if (!(button instanceof HTMLButtonElement)) {

        throw new TypeError(
            "A valid button element is required."
        );
    }

    if (loading) {

        if (buttonLoadingStates.has(button)) {

            return button;
        }

        const previousState = {

            children: [...button.childNodes],

            disabled: button.disabled,

            ariaBusy:
                button.getAttribute("aria-busy"),

        };

        buttonLoadingStates.set(

            button,

            previousState
        );

        button.disabled = true;

        setBusy(button, true);

        replaceContent(

            button,

            createSpinner({

                size: "sm",

                decorative: true,

            }),

            createElement(

                "span",

                {
                    text: label,
                }
            )

        );

        return button;
    }

    const previousState =
        buttonLoadingStates.get(button);

    if (!previousState) {

        return button;
    }

    replaceContent(

        button,

        previousState.children
    );

    button.disabled =
        previousState.disabled;

    if (previousState.ariaBusy === null) {

        button.removeAttribute("aria-busy");

    } else {

        button.setAttribute(

            "aria-busy",

            previousState.ariaBusy
        );
    }

    buttonLoadingStates.delete(button);

    return button;
}

export function isButtonLoading(button) {

    return buttonLoadingStates.has(button);
}

/* ============================================================
   PUBLIC LOADING COMPONENT
   ============================================================ */

export const loading = Object.freeze({

    createSpinner,

    createLoadingState,

    createSkeleton,

    createTextSkeleton,

    createMovieCardSkeleton,

    createMovieCollectionSkeleton,

    createHeroSkeleton,

    createMovieDetailsSkeleton,

    createStatisticsSkeleton,

    createTypingIndicator,

    showLoading,

    showMovieSkeletons,

    finishLoading,

    setButtonLoading,

    isButtonLoading,

});

export default loading;
