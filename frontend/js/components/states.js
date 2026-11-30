
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "../core/config.js";

import {
    APIError,
    getAPIErrorMessage,
} from "../core/api.js";

import { buildRoute } from "../core/router.js";

import {
    createElement,
    replaceContent,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    setButtonLoading,
} from "./loading.js";

import { showError } from "./toast.js";

/* ============================================================
   STATE CONFIGURATION
   ============================================================ */

const ALERT_VARIANTS = Object.freeze({

    info: "info",

    success: "checkCircle",

    warning: "alertTriangle",

    error: "alertCircle",

});

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateText(value, name) {

    if (
        typeof value !== "string"
        || !value.trim()
    ) {

        throw new TypeError(
            `${name} must be a non-empty string.`
        );
    }

    return value.trim();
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
   STATE ACTIONS
   ============================================================ */

function createStateAction({

    label,

    route = null,

    onClick = null,

    icon = null,

    secondary = false,

} = {}) {

    const validatedLabel =
        validateText(label, "Action label");

    const hasRoute = route !== null;

    const hasHandler =
        typeof onClick === "function";

    if (hasRoute === hasHandler) {

        throw new TypeError(
            "An action requires either a route or a click handler."
        );
    }

    const className = secondary

        ? "btn btn-secondary"

        : "btn btn-primary";

    const children = [

        icon

            ? createIcon(
                icon,
                { size: 18 }
            )

            : null,

        createElement(

            "span",

            {
                text: validatedLabel,
            }
        ),

    ];

    if (hasRoute) {

        return createElement(

            "a",

            {

                className,

                attributes: {

                    href: buildRoute(route),

                },

                children,

            }
        );
    }

    const button = createElement(

        "button",

        {

            className,

            attributes: {

                type: "button",

            },

            children,

        }
    );

    button.addEventListener(

        "click",

        async () => {

            if (button.disabled) {

                return;
            }

            setButtonLoading(button, true);

            try {

                await onClick();

            } catch (error) {

                if (error?.name !== "AbortError") {

                    showError(
                        getAPIErrorMessage(error)
                    );
                }

            } finally {

                setButtonLoading(button, false);
            }
        }
    );

    return button;
}

/* ============================================================
   GENERIC STATE COMPONENT
   ============================================================ */

function createState({

    type = "empty",

    icon = "film",

    title,

    message,

    action = null,

    secondaryAction = null,

} = {}) {

    const validatedTitle =
        validateText(title, "State title");

    const validatedMessage =
        validateText(message, "State message");

    const actions = [

        action

            ? createStateAction(action)

            : null,

        secondaryAction

            ? createStateAction({

                ...secondaryAction,

                secondary: true,

            })

            : null,

    ].filter(Boolean);

    return createElement(

        "div",

        {

            className: type === "error"

                ? "error-state"

                : "empty-state",

            attributes: {

                role: type === "error"

                    ? "alert"

                    : "status",

            },

            children: [

                createElement(

                    "div",

                    {

                        className: "state-icon",

                        children: [

                            createIcon(

                                icon,

                                {
                                    size: 48,
                                }
                            ),

                        ],

                    }
                ),

                createElement(

                    "h2",

                    {

                        className: "state-title",

                        text: validatedTitle,

                    }
                ),

                createElement(

                    "p",

                    {

                        className: "state-description",

                        text: validatedMessage,

                    }
                ),

                actions.length

                    ? createElement(

                        "div",

                        {

                            className: "btn-group",

                            children: actions,

                        }
                    )

                    : null,

            ],

        }
    );
}

/* ============================================================
   EMPTY STATE
   ============================================================ */

export function createEmptyState({

    title = "Nothing to display",

    message = "There is no content available at the moment.",

    icon = "film",

    action = null,

    secondaryAction = null,

} = {}) {

    return createState({

        type: "empty",

        title,

        message,

        icon,

        action,

        secondaryAction,

    });
}

/* ============================================================
   SEARCH RESULTS STATE
   ============================================================ */

export function createNoResultsState({

    query = "",

    onReset = null,

} = {}) {

    const normalizedQuery =

        typeof query === "string"

            ? query.trim()

            : "";

    const message = normalizedQuery

        ? `No movies were found matching "${normalizedQuery}". Try another title or adjust your filters.`

        : "No movies match your current filters. Try adjusting your search criteria.";

    return createEmptyState({

        title: "No movies found",

        message,

        icon: "search",

        action: typeof onReset === "function"

            ? {

                label: "Reset filters",

                icon: "refresh",

                onClick: onReset,

            }

            : {

                label: "Explore movies",

                icon: "compass",

                route: ROUTES.EXPLORE,

            },

    });
}

/* ============================================================
   EMPTY FAVORITES STATE
   ============================================================ */

export function createEmptyFavoritesState() {

    return createEmptyState({

        title: "No favorites yet",

        message:
            "Save the movies you love by selecting the heart icon. "
            + "Your favorite movies will appear here.",

        icon: "heart",

        action: {

            label: "Discover movies",

            icon: "compass",

            route: ROUTES.EXPLORE,

        },

    });
}

/* ============================================================
   EMPTY WATCHLIST STATE
   ============================================================ */

export function createEmptyWatchlistState() {

    return createEmptyState({

        title: "Your watchlist is empty",

        message:
            "Add movies you want to watch later "
            + "and build your personal watchlist.",

        icon: "bookmark",

        action: {

            label: "Explore movies",

            icon: "compass",

            route: ROUTES.EXPLORE,

        },

    });
}

/* ============================================================
   EMPTY RATINGS STATE
   ============================================================ */

export function createEmptyRatingsState() {

    return createEmptyState({

        title: "No ratings yet",

        message:
            "Rate the movies you have watched to help "
            + "FRAMEO understand your cinematic preferences.",

        icon: "star",

        action: {

            label: "Find movies to rate",

            icon: "compass",

            route: ROUTES.EXPLORE,

        },

    });
}

/* ============================================================
   EMPTY RECOMMENDATIONS STATE
   ============================================================ */

export function createEmptyRecommendationsState({

    onRetry = null,

} = {}) {

    return createEmptyState({

        title: "No recommendations available",

        message:
            "Try adjusting your movie preferences "
            + "or rating more movies to discover new recommendations.",

        icon: "sparkles",

        action: {

            label: "Update preferences",

            icon: "settings",

            route: ROUTES.PROFILE,

        },

        secondaryAction:

            typeof onRetry === "function"

                ? {

                    label: "Try again",

                    icon: "refresh",

                    onClick: onRetry,

                }

                : {

                    label: "Explore movies",

                    route: ROUTES.EXPLORE,

                },

    });
}

/* ============================================================
   AUTHENTICATION REQUIRED STATE
   ============================================================ */

export function createAuthenticationRequiredState({

    message =
        "Sign in to access your personal movie collection "
        + "and personalized recommendations.",

} = {}) {

    return createEmptyState({

        title: "Sign in to continue",

        message,

        icon: "lock",

        action: {

            label: "Sign in",

            icon: "login",

            route: ROUTES.LOGIN,

        },

        secondaryAction: {

            label: "Create account",

            route: ROUTES.REGISTER,

        },

    });
}

/* ============================================================
   CONTENT UNAVAILABLE STATE
   ============================================================ */

export function createUnavailableState({

    title = "Content unavailable",

    message =
        "This content is temporarily unavailable.",

    onRetry = null,

} = {}) {

    return createEmptyState({

        title,

        message,

        icon: "image",

        action: typeof onRetry === "function"

            ? {

                label: "Try again",

                icon: "refresh",

                onClick: onRetry,

            }

            : null,

    });
}

/* ============================================================
   ERROR STATE
   ============================================================ */

export function createErrorState({

    title = "Something went wrong",

    message =
        "We could not load this content. Please try again.",

    icon = "alertCircle",

    onRetry = null,

    showHomeLink = true,

} = {}) {

    return createState({

        type: "error",

        title,

        message,

        icon,

        action: typeof onRetry === "function"

            ? {

                label: "Try again",

                icon: "refresh",

                onClick: onRetry,

            }

            : null,

        secondaryAction: showHomeLink

            ? {

                label: "Back to home",

                icon: "home",

                route: ROUTES.HOME,

            }

            : null,

    });
}

/* ============================================================
   OFFLINE STATE
   ============================================================ */

export function createOfflineState({

    onRetry = null,

} = {}) {

    return createErrorState({

        title: "You are offline",

        message:
            "Check your internet connection "
            + "and try loading this content again.",

        icon: "wifiOff",

        onRetry,

    });
}

/* ============================================================
   CONNECTION ERROR STATE
   ============================================================ */

export function createConnectionErrorState({

    onRetry = null,

} = {}) {

    return createErrorState({

        title: "Unable to connect",

        message:
            "FRAMEO could not connect to the server. "
            + "Please check your connection or try again later.",

        icon: "wifiOff",

        onRetry,

    });
}

/* ============================================================
   NOT FOUND STATE
   ============================================================ */

export function createNotFoundState({

    title = "Content not found",

    message =
        "The requested content does not exist "
        + "or is no longer available.",

} = {}) {

    return createEmptyState({

        title,

        message,

        icon: "search",

        action: {

            label: "Back to home",

            icon: "home",

            route: ROUTES.HOME,

        },

        secondaryAction: {

            label: "Explore movies",

            icon: "compass",

            route: ROUTES.EXPLORE,

        },

    });
}

/* ============================================================
   RATE LIMIT STATE
   ============================================================ */

export function createRateLimitState({

    retryAfter = null,

    onRetry = null,

} = {}) {

    const hasRetryTime =

        Number.isFinite(retryAfter)

        && retryAfter > 0;

    const message = hasRetryTime

        ? `Too many requests have been made. Please try again after ${Math.ceil(retryAfter)} seconds.`

        : "Too many requests have been made. Please try again later.";

    return createErrorState({

        title: "Request limit reached",

        message,

        icon: "clock",

        onRetry,

    });
}

/* ============================================================
   API ERROR RESOLUTION
   ============================================================ */

export function createAPIErrorState(

    error,

    {

        onRetry = null,

        showHomeLink = true,

    } = {}

) {

    if (!navigator.onLine) {

        return createOfflineState({
            onRetry,
        });
    }

    if (error instanceof APIError) {

        if (error.status === 401) {

            return createAuthenticationRequiredState();
        }

        if (error.status === 403) {

            return createErrorState({

                title: "Access unavailable",

                message:
                    "You do not currently have access "
                    + "to this content or feature.",

                icon: "lock",

                showHomeLink,

            });
        }

        if (error.status === 404) {

            return createNotFoundState();
        }

        if (error.status === 429) {

            return createRateLimitState({

                retryAfter: error.retryAfter,

                onRetry,

            });
        }

        if (error.isNetworkError) {

            return createConnectionErrorState({
                onRetry,
            });
        }

        if (error.isTimeout) {

            return createErrorState({

                title: "Request timed out",

                message:
                    "The server took too long to respond. "
                    + "Please try again.",

                icon: "clock",

                onRetry,

                showHomeLink,

            });
        }

        if (error.status >= 500) {

            return createErrorState({

                title: "Server temporarily unavailable",

                message:
                    "FRAMEO is experiencing a temporary server issue. "
                    + "Please try again later.",

                onRetry,

                showHomeLink,

            });
        }
    }

    return createErrorState({

        message: getAPIErrorMessage(error),

        onRetry,

        showHomeLink,

    });
}

/* ============================================================
   INLINE ALERT COMPONENT
   ============================================================ */

export function createAlert({

    variant = "info",

    title = null,

    message,

} = {}) {

    if (!Object.hasOwn(ALERT_VARIANTS, variant)) {

        throw new TypeError(
            "Invalid alert variant."
        );
    }

    const validatedMessage =
        validateText(message, "Alert message");

    return createElement(

        "div",

        {

            className: `alert alert-${variant}`,

            attributes: {

                role:

                    variant === "error"
                    || variant === "warning"

                        ? "alert"

                        : "status",

            },

            children: [

                createElement(

                    "div",

                    {

                        className: "alert-icon",

                        children: [

                            createIcon(

                                ALERT_VARIANTS[variant],

                                {
                                    size: 22,
                                }
                            ),

                        ],

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "alert-content",

                        children: [

                            title

                                ? createElement(

                                    "strong",

                                    {

                                        className: "alert-title",

                                        text: title,

                                    }
                                )

                                : null,

                            createElement(

                                "p",

                                {

                                    className: "alert-description",

                                    text: validatedMessage,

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
   CONTAINER STATE MANAGEMENT
   ============================================================ */

export function showEmptyState(

    container,

    options = {}

) {

    validateContainer(container);

    const state = createEmptyState(options);

    replaceContent(container, state);

    setBusy(container, false);

    return state;
}

export function showErrorState(

    container,

    options = {}

) {

    validateContainer(container);

    const state = createErrorState(options);

    replaceContent(container, state);

    setBusy(container, false);

    return state;
}

export function showAPIErrorState(

    container,

    error,

    options = {}

) {

    // Route cancellation is not a user-facing error.

    if (error?.name === "AbortError") {

        return null;
    }

    validateContainer(container);

    const state = createAPIErrorState(

        error,

        options
    );

    replaceContent(container, state);

    setBusy(container, false);

    return state;
}

/* ============================================================
   PUBLIC STATES COMPONENT
   ============================================================ */

export const states = Object.freeze({

    createEmptyState,

    createNoResultsState,

    createEmptyFavoritesState,

    createEmptyWatchlistState,

    createEmptyRatingsState,

    createEmptyRecommendationsState,

    createAuthenticationRequiredState,

    createUnavailableState,

    createErrorState,

    createOfflineState,

    createConnectionErrorState,

    createNotFoundState,

    createRateLimitState,

    createAPIErrorState,

    createAlert,

    showEmptyState,

    showErrorState,

    showAPIErrorState,

});

export default states;
