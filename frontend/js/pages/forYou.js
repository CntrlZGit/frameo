
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    API_CONFIG,
    MOVIE_CONFIG,
} from "../core/config.js";

import * as state from "../core/state.js";

import {
    buildRoute,
    navigate,
    refreshRoute,
} from "../core/router.js";

import {
    getPersonalizedRecommendations,
    getColdStartRecommendations,
    getStrategyInformation,
} from "../services/recommendationService.js";

import {
    ensureLibraryLoaded,
} from "../services/userService.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
    scrollToTop,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatNumber,
    formatCount,
    formatPaginationRange,
} from "../utils/formatters.js";

import {
    createMovieGrid,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createMovieCollectionSkeleton,
} from "../components/loading.js";

import {
    createEmptyRecommendationsState,
    createAPIErrorState,
    createAlert,
} from "../components/states.js";

import {
    createPagination,
    shouldShowPagination,
} from "../components/pagination.js";

/* ============================================================
   PAGE CONFIGURATION
   ============================================================ */

const PAGE_SIZE =
    MOVIE_CONFIG.recommendationPageSize;

/* ============================================================
   PAGE LIFECYCLE
   ============================================================ */

function isPageCurrent(context, page) {
    return (
        !context.signal?.aborted
        && page.isConnected
        && (
            typeof context.isCurrent !== "function"
            || context.isCurrent()
        )
    );
}

function parseOffset(value) {
    if (
        typeof value !== "string"
        || !/^\d+$/.test(value)
    ) {
        return 0;
    }

    const offset = Number(value);

    if (
        !Number.isSafeInteger(offset)
        || offset < 0
        || offset > API_CONFIG.maxOffset
    ) {
        return 0;
    }

    return Math.floor(offset / PAGE_SIZE) * PAGE_SIZE;
}

/* ============================================================
   PAGE HEADER
   ============================================================ */

function createPageHeader() {
    return createElement("header", {
        className: "page-header",
        children: [
            createElement("span", {
                className: "page-eyebrow",
                text: "Intelligent recommendations",
            }),

            createElement("h1", {
                className: "page-title",
                text: "For You",
            }),

            createElement("p", {
                className: "page-description",
                text:
                    "Discover movies selected according to "
                    + "your cinematic interests and rating history.",
            }),
        ],
    });
}

/* ============================================================
   INTERNAL ACTION LINKS
   ============================================================ */

function createActionLink({
    label,
    route,
    icon,
    variant = "primary",
}) {
    return createElement("a", {
        className: `btn btn-${variant}`,
        attributes: {
            href: buildRoute(route),
        },
        children: [
            createIcon(icon, { size: 18 }),

            createElement("span", {
                text: label,
            }),
        ],
    });
}

/* ============================================================
   RECOMMENDATION INTRODUCTION
   ============================================================ */

function createRecommendationIntro(response = null) {
    const authenticated = state.isAuthenticated();

    const strategy = response?.strategy
        ?? "cold_start";

    const information =
        getStrategyInformation(strategy);

    const ratingCount =
        response?.personal_rating_count ?? 0;

    const preferencesApplied =
        response?.preferences_applied === true;

    const title = authenticated
        ? information.label
        : "Start your cinematic journey";

    const description = authenticated
        ? information.description
        : (
            "Explore recommended movies and create "
            + "an account to unlock personalized discovery."
        );

    return createElement("section", {
        className: "recommendations-intro panel",
        children: [
            createElement("div", {
                className: "recommendations-intro-icon",
                children: [
                    createIcon("sparkles", {
                        size: 36,
                    }),
                ],
            }),

            createElement("div", {
                className: "recommendations-intro-content",
                children: [
                    createElement("h2", {
                        className: "recommendations-intro-title",
                        text: title,
                    }),

                    createElement("p", {
                        className: "recommendations-intro-description",
                        text: description,
                    }),

                    response
                        ? createElement("div", {
                            className: "chip-group",
                            children: [
                                createElement("span", {
                                    className: "badge badge-accent",
                                    text: information.label,
                                }),

                                authenticated
                                    ? createElement("span", {
                                        className: "badge",
                                        text: formatCount(
                                            ratingCount,
                                            "personal rating"
                                        ),
                                    })
                                    : null,

                                preferencesApplied
                                    ? createElement("span", {
                                        className: "badge badge-success",
                                        text: "Preferences applied",
                                    })
                                    : null,
                            ],
                        })
                        : null,
                ],
            }),
        ],
    });
}

/* ============================================================
   GUEST PERSONALIZATION PANEL
   ============================================================ */

function createGuestPanel() {
    return createElement("section", {
        className: "panel",
        children: [
            createElement("h2", {
                className: "panel-title",
                text: "Unlock personalized recommendations",
            }),

            createElement("p", {
                className: "panel-description",
                text:
                    "Create a free FRAMEO account, rate movies "
                    + "and choose your favorite genres to receive "
                    + "recommendations adapted to your taste.",
            }),

            createElement("div", {
                className: "btn-group",
                children: [
                    createActionLink({
                        label: "Create account",
                        route: ROUTES.REGISTER,
                        icon: "plus",
                    }),

                    createActionLink({
                        label: "Sign in",
                        route: ROUTES.LOGIN,
                        icon: "login",
                        variant: "secondary",
                    }),
                ],
            }),
        ],
    });
}

/* ============================================================
   PERSONALIZATION STATISTICS
   ============================================================ */

function createStatistic(label, value, icon) {
    return createElement("div", {
        className: "stat-card",
        children: [
            createElement("div", {
                className: "stat-card-icon",
                children: [
                    createIcon(icon, {
                        size: 24,
                    }),
                ],
            }),

            createElement("strong", {
                className: "stat-card-value",
                text: formatNumber(value),
            }),

            createElement("span", {
                className: "stat-card-label",
                text: label,
            }),
        ],
    });
}

function createPersonalizationStatistics() {
    const library = state.getLibrary();

    const preferences = library.preferences;

    const preferredGenres =
        Array.isArray(preferences?.favorite_genres)
            ? preferences.favorite_genres.length
            : 0;

    return createElement("section", {
        className: "profile-statistics",
        attributes: {
            "aria-label": "Personalization statistics",
        },
        children: [
            createStatistic(
                "Rated movies",
                library.ratings.length,
                "star"
            ),

            createStatistic(
                "Preferred genres",
                preferredGenres,
                "tag"
            ),

            createStatistic(
                "Favorite movies",
                library.favorites.length,
                "heart"
            ),
        ],
    });
}

/* ============================================================
   PREFERENCE SUMMARY
   ============================================================ */

function createPreferenceSummary() {
    const preferences = state.getPreferences();

    const favoriteGenres =
        preferences?.favorite_genres ?? [];

    const excludedGenres =
        preferences?.excluded_genres ?? [];

    const hasPreferences = Boolean(
        favoriteGenres.length
        || excludedGenres.length
        || preferences?.year_from != null
        || preferences?.year_to != null
        || preferences?.min_rating != null
    );

    const chips = [];

    for (const genre of favoriteGenres) {
        chips.push(
            createElement("span", {
                className: "chip is-active",
                children: [
                    createIcon("check", {
                        size: 14,
                    }),
                    genre,
                ],
            })
        );
    }

    for (const genre of excludedGenres) {
        chips.push(
            createElement("span", {
                className: "chip is-excluded",
                children: [
                    createIcon("minus", {
                        size: 14,
                    }),
                    genre,
                ],
            })
        );
    }

    if (preferences?.year_from != null) {
        chips.push(
            createElement("span", {
                className: "chip",
                text: `From ${preferences.year_from}`,
            })
        );
    }

    if (preferences?.year_to != null) {
        chips.push(
            createElement("span", {
                className: "chip",
                text: `Until ${preferences.year_to}`,
            })
        );
    }

    if (preferences?.min_rating != null) {
        chips.push(
            createElement("span", {
                className: "chip",
                text: `Minimum rating: ${preferences.min_rating}`,
            })
        );
    }

    return createElement("section", {
        className: "panel",
        children: [
            createElement("header", {
                className: "panel-header",
                children: [
                    createElement("h2", {
                        className: "panel-title",
                        text: "Your movie preferences",
                    }),

                    createActionLink({
                        label: "Edit preferences",
                        route: ROUTES.PROFILE,
                        icon: "settings",
                        variant: "secondary",
                    }),
                ],
            }),

            createElement("p", {
                className: "panel-description",
                text: hasPreferences
                    ? "These preferences help refine your recommendations."
                    : "Choose your preferred genres and filters to personalize your experience.",
            }),

            chips.length
                ? createElement("div", {
                    className: "chip-group",
                    children: chips,
                })
                : null,
        ],
    });
}

/* ============================================================
   RECOMMENDATION STRATEGY EXPLANATION
   ============================================================ */

const STRATEGY_DESCRIPTIONS = Object.freeze({
    cold_start:
        "FRAMEO uses audience ratings and popularity "
        + "to recommend movies when personal rating data "
        + "is not yet available.",

    preference_based:
        "FRAMEO selects movies according to your "
        + "preferred genres and other saved filters.",

    hybrid:
        "FRAMEO combines collaborative filtering, "
        + "content similarity and popularity signals "
        + "to generate recommendations from your movie ratings.",
});

function createStrategyExplanation(strategy) {
    const description = Object.hasOwn(
        STRATEGY_DESCRIPTIONS,
        strategy
    )
        ? STRATEGY_DESCRIPTIONS[strategy]
        : "FRAMEO selects movies using its recommendation engine.";

    return createElement("section", {
        className: "panel recommendation-explanation",
        children: [
            createElement("h2", {
                className: "panel-title",
                children: [
                    createIcon("brain", {
                        size: 22,
                    }),
                    "How your recommendations work",
                ],
            }),

            createElement("p", {
                className: "panel-description",
                text: description,
            }),

            createElement("p", {
                className: "panel-description",
                text:
                    "Recommendation scores represent algorithmic "
                    + "ranking signals, not guaranteed probabilities "
                    + "that you will enjoy a movie.",
            }),
        ],
    });
}

/* ============================================================
   DISCOVERY ACTIONS
   ============================================================ */

function createDiscoveryActions() {
    return createElement("section", {
        className: "panel",
        children: [
            createElement("h2", {
                className: "panel-title",
                text: "Improve your discovery experience",
            }),

            createElement("p", {
                className: "panel-description",
                text:
                    "Explore more movies, rate the films you know "
                    + "and discover new recommendations with FRAMEO AI.",
            }),

            createElement("div", {
                className: "btn-group",
                children: [
                    createActionLink({
                        label: "Explore movies",
                        route: ROUTES.EXPLORE,
                        icon: "compass",
                    }),

                    createActionLink({
                        label: "Ask FRAMEO AI",
                        route: ROUTES.ASSISTANT,
                        icon: "sparkles",
                        variant: "secondary",
                    }),
                ],
            }),
        ],
    });
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createPageLayout() {
    const introduction = createElement("div", {
        children: [
            createRecommendationIntro(),
        ],
    });

    const notice = createElement("div");

    const personalization = createElement("div");

    const resultsCount = createElement("p", {
        className: "explore-results-count",
        text: "Loading recommendations...",
        attributes: {
            "aria-live": "polite",
        },
    });

    const results = createElement("div", {
        children: [
            createMovieCollectionSkeleton({
                count: 8,
                label: "Loading recommended movies",
            }),
        ],
    });

    const pagination = createElement("div");

    const explanation = createElement("div");

    const page = createElement("div", {
        className: "page-container page-enter",
        children: [
            createPageHeader(),

            introduction,

            notice,

            personalization,

            createElement("header", {
                className: "section-header",
                children: [
                    createElement("h2", {
                        className: "section-title",
                        text: "Recommended movies",
                    }),

                    resultsCount,
                ],
            }),

            results,

            pagination,

            explanation,

            createDiscoveryActions(),
        ],
    });

    return {
        page,
        introduction,
        notice,
        personalization,
        results,
        resultsCount,
        pagination,
        explanation,
    };
}

/* ============================================================
   PERSONAL LIBRARY LOADING
   ============================================================ */

async function loadPersonalization(layout, context) {
    if (!state.isAuthenticated()) {
        replaceContent(
            layout.personalization,
            createGuestPanel()
        );

        return;
    }

    const expectedToken =
        state.getSessionToken();

    try {
        await ensureLibraryLoaded({
            signal: context.signal ?? null,
        });

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        replaceContent(
            layout.personalization,

            createPersonalizationStatistics(),

            createPreferenceSummary()
        );

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        replaceContent(
            layout.notice,

            createAlert({
                variant: "warning",
                title: "Preferences unavailable",
                message:
                    "Your personal library could not be loaded. "
                    + "Recommendations may still be available.",
            })
        );
    }
}

/* ============================================================
   RECOMMENDATION RESULTS
   ============================================================ */

function renderRecommendations(
    layout,
    response,
    context
) {
    const { items, pagination } = response;

    const strategy = response.strategy
        ?? "cold_start";

    replaceContent(
        layout.introduction,
        createRecommendationIntro(response)
    );

    replaceContent(
        layout.explanation,
        createStrategyExplanation(strategy)
    );

    layout.resultsCount.textContent =
        formatPaginationRange(pagination);

    destroyMovieCollections(layout.results);

    if (!items.length) {
        if (state.isAuthenticated()) {
            replaceContent(
                layout.results,
                createEmptyRecommendationsState({
                    onRetry: refreshRoute,
                })
            );

        } else {
            replaceContent(
                layout.results,

                createAlert({
                    variant: "info",
                    title: "No recommendations available",
                    message:
                        "Explore the movie catalog to discover more films.",
                })
            );
        }

    } else {
        const collection = createMovieGrid(items, {
            title: "Recommended movies",
            showFavorite: true,
            showRecommendation: true,
            loadArtwork: true,
            signal: context.signal ?? null,
        });

        const header =
            collection.querySelector(".section-header");

        if (header) {
            header.hidden = true;
        }

        replaceContent(
            layout.results,
            collection
        );

        activateMovieCollections(layout.results);
    }

    if (shouldShowPagination(pagination)) {
        replaceContent(
            layout.pagination,

            createPagination(pagination, {
                signal: context.signal ?? null,

                onPageChange: ({ offset }) => {
                    navigate(ROUTES.FOR_YOU, {
                        query: offset > 0
                            ? { offset }
                            : {},
                    });

                    scrollToTop();
                },
            })
        );

    } else {
        replaceContent(layout.pagination);
    }
}

/* ============================================================
   RECOMMENDATION LOADING
   ============================================================ */

async function loadRecommendations(
    layout,
    offset,
    context
) {
    const expectedToken =
        state.getSessionToken();

    const authenticated =
        state.isAuthenticated();

    const options = {
        limit: PAGE_SIZE,
        offset,
        signal: context.signal ?? null,
    };

    setBusy(layout.results, true);

    try {
        const response = authenticated

            ? await getPersonalizedRecommendations(options)

            : await getColdStartRecommendations(options);

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        renderRecommendations(
            layout,
            response,
            context
        );

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        layout.resultsCount.textContent =
            "Recommendations unavailable";

        destroyMovieCollections(layout.results);

        replaceContent(
            layout.results,

            createAPIErrorState(error, {
                onRetry: refreshRoute,
                showHomeLink: false,
            })
        );

        replaceContent(layout.pagination);

    } finally {
        if (isPageCurrent(context, layout.page)) {
            setBusy(layout.results, false);
        }
    }
}

/* ============================================================
   PUBLIC FOR YOU PAGE HANDLER
   ============================================================ */

export async function renderForYouPage(context = {}) {
    context.signal?.throwIfAborted();

    const main =
        requireElement("#main-content");

    const offset =
        parseOffset(context.query?.offset);

    destroyMovieCollections(main);

    const layout =
        createPageLayout();

    setBusy(main, true);

    replaceContent(
        main,
        layout.page
    );

    try {
        await Promise.all([
            loadPersonalization(
                layout,
                context
            ),

            loadRecommendations(
                layout,
                offset,
                context
            ),
        ]);

    } finally {
        if (isPageCurrent(context, layout.page)) {
            setBusy(main, false);
        }
    }

    return layout.page;
}

/* ============================================================
   PUBLIC FOR YOU PAGE MODULE
   ============================================================ */

export const forYouPage = Object.freeze({
    render: renderForYouPage,
});

export default forYouPage;
