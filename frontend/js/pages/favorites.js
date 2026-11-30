
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "../core/config.js";

import * as state from "../core/state.js";

import {
    buildRoute,
    refreshRoute,
} from "../core/router.js";

import {
    getMovieDetails,
} from "../services/movieService.js";

import {
    getFavorites,
} from "../services/userService.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatMovieTitle,
    formatCount,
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
    createEmptyFavoritesState,
    createNoResultsState,
    createAuthenticationRequiredState,
    createAPIErrorState,
    createAlert,
} from "../components/states.js";

/* ============================================================
   PAGE CONFIGURATION
   ============================================================ */

const PAGE_SIZE = 20;

const MAX_CONCURRENT_REQUESTS = 2;

const SORT_OPTIONS = Object.freeze([
    {
        value: "recent",
        label: "Recently added",
    },
    {
        value: "oldest",
        label: "Oldest added",
    },
    {
        value: "title",
        label: "Title (A–Z)",
    },
    {
        value: "rating",
        label: "Highest rated",
    },
    {
        value: "year",
        label: "Release year",
    },
]);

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

/* ============================================================
   PAGE HEADER
   ============================================================ */

function createPageHeader() {
    const count = createElement("p", {
        className: "library-count",
        text: "Loading your favorites...",
        attributes: {
            "aria-live": "polite",
        },
    });

    const element = createElement("header", {
        className: "page-header library-header",
        children: [
            createElement("span", {
                className: "page-eyebrow",
                text: "Your library",
            }),

            createElement("h1", {
                className: "page-title",
                children: [
                    createIcon("heart", {
                        size: 32,
                    }),

                    "Favorites",
                ],
            }),

            createElement("p", {
                className: "page-description",
                text:
                    "Keep all the movies you love "
                    + "in your personal cinematic collection.",
            }),

            count,

            createElement("a", {
                className: "btn btn-primary",
                attributes: {
                    href: buildRoute(ROUTES.EXPLORE),
                },
                children: [
                    createIcon("compass", {
                        size: 18,
                    }),

                    "Discover movies",
                ],
            }),
        ],
    });

    return {
        element,
        count,
    };
}

/* ============================================================
   LIBRARY TOOLBAR
   ============================================================ */

function createLibraryToolbar() {
    const search = createElement("input", {
        className: "form-input library-search",
        attributes: {
            type: "search",
            placeholder: "Search your favorites...",
            maxlength: 200,
            autocomplete: "off",
            "aria-label": "Search favorite movies",
        },
    });

    const sort = createElement("select", {
        className: "form-select library-sort",
        attributes: {
            "aria-label": "Sort favorite movies",
        },
        children: SORT_OPTIONS.map(option =>
            createElement("option", {
                text: option.label,
                attributes: {
                    value: option.value,
                },
            })
        ),
    });

    const element = createElement("div", {
        className: "library-toolbar",
        children: [
            search,
            sort,
        ],
    });

    return {
        element,
        search,
        sort,
    };
}

/* ============================================================
   FAVORITE MOVIE DETAILS
   ============================================================ */

async function loadFavoriteMovies(
    entries,
    context,
    expectedToken
) {
    const results = new Array(entries.length);

    let nextIndex = 0;

    function ensureCurrentSession() {
        context.signal?.throwIfAborted();

        if (
            state.getSessionToken() !== expectedToken
        ) {
            throw new DOMException(
                "The user session has changed.",
                "AbortError"
            );
        }
    }

    async function worker() {
        while (nextIndex < entries.length) {
            ensureCurrentSession();

            const index = nextIndex++;

            const entry = entries[index];

            try {
                const movie = await getMovieDetails(
                    entry.movie_id,
                    {
                        signal: context.signal ?? null,
                    }
                );

                ensureCurrentSession();

                results[index] = {
                    movie,
                    savedAt: entry.created_at,
                };

            } catch (error) {
                if (
                    error?.name === "AbortError"
                    || context.signal?.aborted
                ) {
                    throw error;
                }

                results[index] = null;
            }
        }
    }

    const workerCount = Math.min(
        MAX_CONCURRENT_REQUESTS,
        entries.length
    );

    await Promise.all(
        Array.from(
            { length: workerCount },
            () => worker()
        )
    );

    return {
        items: results.filter(Boolean),

        failedCount: results.filter(
            item => item === null
        ).length,
    };
}

/* ============================================================
   LOCAL SEARCH AND SORTING
   ============================================================ */

function getSavedTimestamp(entry) {
    const timestamp =
        Date.parse(entry.savedAt);

    return Number.isFinite(timestamp)
        ? timestamp
        : 0;
}

function compareTitles(first, second) {
    return formatMovieTitle(first.movie).localeCompare(
        formatMovieTitle(second.movie),
        "en",
        {
            sensitivity: "base",
        }
    );
}

function filterFavorites(items, query, sortBy) {
    const normalizedQuery =
        query.trim().toLowerCase();

    const filtered = items.filter(entry => {
        if (!normalizedQuery) {
            return true;
        }

        const title =
            formatMovieTitle(entry.movie)
                .toLowerCase();

        const originalTitle =
            typeof entry.movie.original_title === "string"
                ? entry.movie.original_title.toLowerCase()
                : "";

        return (
            title.includes(normalizedQuery)
            || originalTitle.includes(normalizedQuery)
        );
    });

    filtered.sort((first, second) => {
        switch (sortBy) {
            case "title":
                return compareTitles(first, second);

            case "rating":
                return (
                    (second.movie.average_rating ?? -1)
                    - (first.movie.average_rating ?? -1)
                    || compareTitles(first, second)
                );

            case "year":
                return (
                    (second.movie.release_year ?? 0)
                    - (first.movie.release_year ?? 0)
                    || compareTitles(first, second)
                );

            case "oldest":
                return (
                    getSavedTimestamp(first)
                    - getSavedTimestamp(second)
                    || compareTitles(first, second)
                );

            case "recent":
            default:
                return (
                    getSavedTimestamp(second)
                    - getSavedTimestamp(first)
                    || compareTitles(first, second)
                );
        }
    });

    return filtered;
}

/* ============================================================
   FAVORITES PAGINATION
   ============================================================ */

function renderPagination(
    layout,
    totalItems,
    context
) {
    replaceContent(layout.pagination);

    const totalPages = Math.max(
        1,
        Math.ceil(totalItems / PAGE_SIZE)
    );

    if (totalPages <= 1) {
        return;
    }

    function createPageButton(label, icon, disabled) {
        return createElement("button", {
            className: "pagination-btn",
            attributes: {
                type: "button",
                disabled,
            },
            children: [
                createIcon(icon, {
                    size: 18,
                }),

                label,
            ],
        });
    }

    const previous = createPageButton(
        "Previous",
        "chevronLeft",
        layout.currentPage === 1
    );

    const next = createPageButton(
        "Next",
        "chevronRight",
        layout.currentPage >= totalPages
    );

    function changePage(page) {
        if (
            !isPageCurrent(context, layout.page)
            || page < 1
            || page > totalPages
        ) {
            return;
        }

        layout.currentPage = page;

        renderFavorites(layout, context);

        layout.toolbar.element.scrollIntoView({
            block: "start",
            behavior: "instant",
        });
    }

    previous.addEventListener("click", () => {
        changePage(layout.currentPage - 1);
    });

    next.addEventListener("click", () => {
        changePage(layout.currentPage + 1);
    });

    replaceContent(
        layout.pagination,

        createElement("nav", {
            className: "pagination",
            attributes: {
                "aria-label": "Favorite movies pagination",
            },
            children: [
                previous,

                createElement("span", {
                    className: "pagination-info",
                    text:
                        `Page ${layout.currentPage}`
                        + ` of ${totalPages}`,
                }),

                next,
            ],
        })
    );
}

/* ============================================================
   FAVORITES RENDERING
   ============================================================ */

function renderFavorites(layout, context) {
    if (
        !isPageCurrent(context, layout.page)
    ) {
        return;
    }

    destroyMovieCollections(layout.results);

    const totalFavorites =
        state.getFavorites().length;

    layout.count.textContent =
        formatCount(
            totalFavorites,
            "favorite movie"
        );

    layout.toolbar.element.hidden =
        totalFavorites === 0;

    if (totalFavorites === 0) {
        replaceContent(
            layout.results,
            createEmptyFavoritesState()
        );

        replaceContent(layout.pagination);

        return;
    }

    if (!layout.items.length) {
        replaceContent(
            layout.results,

            createAlert({
                variant: "warning",
                title: "Movie details unavailable",
                message:
                    "Your favorites are saved, but their "
                    + "movie details could not be loaded.",
            }),

            createElement("button", {
                className: "btn btn-secondary",
                text: "Reload favorites",
                attributes: {
                    type: "button",
                },
            })
        );

        layout.results
            .querySelector("button")
            ?.addEventListener("click", () => {
                refreshRoute();
            });

        replaceContent(layout.pagination);

        return;
    }

    const filtered = filterFavorites(
        layout.items,
        layout.toolbar.search.value,
        layout.toolbar.sort.value
    );

    if (!filtered.length) {
        replaceContent(
            layout.results,

            createNoResultsState({
                query: layout.toolbar.search.value,

                onReset: () => {
                    layout.toolbar.search.value = "";

                    layout.currentPage = 1;

                    renderFavorites(layout, context);
                },
            })
        );

        replaceContent(layout.pagination);

        return;
    }

    const totalPages = Math.max(
        1,
        Math.ceil(filtered.length / PAGE_SIZE)
    );

    layout.currentPage = Math.min(
        layout.currentPage,
        totalPages
    );

    const offset =
        (layout.currentPage - 1) * PAGE_SIZE;

    const movies = filtered
        .slice(offset, offset + PAGE_SIZE)
        .map(entry => entry.movie);

    const collection = createMovieGrid(movies, {
        title: "Your favorite movies",

        showFavorite: true,

        loadArtwork: true,

        signal: context.signal ?? null,

        onFavoriteChange: result => {
            if (
                !result.isSaved
                && isPageCurrent(context, layout.page)
            ) {
                layout.items = layout.items.filter(
                    entry =>
                        entry.movie.movie_id !== result.movieId
                );

                renderFavorites(layout, context);
            }
        },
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

    renderPagination(
        layout,
        filtered.length,
        context
    );
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createFavoritesLayout() {
    const header = createPageHeader();

    const toolbar = createLibraryToolbar();

    toolbar.element.hidden = true;

    const notice = createElement("div");

    const results = createElement("div", {
        children: [
            createMovieCollectionSkeleton({
                count: 8,
                label: "Loading favorite movies",
            }),
        ],
    });

    const pagination = createElement("div");

    const page = createElement("div", {
        className: "page-container page-enter",
        children: [
            header.element,
            toolbar.element,
            notice,
            results,
            pagination,
        ],
    });

    return {
        page,
        count: header.count,
        toolbar,
        notice,
        results,
        pagination,
        items: [],
        currentPage: 1,
    };
}

/* ============================================================
   PAGE EVENTS
   ============================================================ */

function registerPageEvents(layout, context) {
    function updateResults() {
        if (
            !isPageCurrent(context, layout.page)
        ) {
            return;
        }

        layout.currentPage = 1;

        renderFavorites(layout, context);
    }

    layout.toolbar.search.addEventListener(
        "input",
        updateResults
    );

    layout.toolbar.sort.addEventListener(
        "change",
        updateResults
    );
}

/* ============================================================
   PUBLIC FAVORITES PAGE HANDLER
   ============================================================ */

export async function renderFavoritesPage(context = {}) {
    context.signal?.throwIfAborted();

    const main =
        requireElement("#main-content");

    destroyMovieCollections(main);

    if (!state.isAuthenticated()) {
        replaceContent(
            main,

            createAuthenticationRequiredState({
                message:
                    "Sign in to access your favorite movies.",
            })
        );

        setBusy(main, false);

        return null;
    }

    const expectedToken =
        state.getSessionToken();

    const layout =
        createFavoritesLayout();

    setBusy(main, true);

    replaceContent(main, layout.page);

    try {
        const favorites = await getFavorites({
            signal: context.signal ?? null,
        });

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return null;
        }

        /*
         * Load a bounded batch of saved movies.
         * Avoid hundreds of catalog requests for large libraries.
         */

        const initialEntries = favorites.items
            .slice()
            .sort((first, second) =>
                Date.parse(second.created_at)
                - Date.parse(first.created_at)
            )
            .slice(0, PAGE_SIZE);

        const result = await loadFavoriteMovies(
            initialEntries,
            context,
            expectedToken
        );

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return null;
        }

        layout.items = result.items;

        const notices = [];

        if (favorites.count > PAGE_SIZE) {
            notices.push(
                createAlert({
                    variant: "info",
                    title: "Recent favorites",
                    message:
                        "Showing your 20 most recently saved movies. "
                        + "Search and sorting currently apply to this batch.",
                })
            );
        }

        if (result.failedCount > 0) {
            notices.push(
                createAlert({
                    variant: "warning",
                    title: "Some movies could not be loaded",
                    message:
                        "Your saved favorites have not been deleted. "
                        + "Reload the page to try again.",
                })
            );
        }

        replaceContent(
            layout.notice,
            notices
        );

        registerPageEvents(layout, context);

        renderFavorites(layout, context);

        return layout.page;

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return null;
        }

        layout.count.textContent =
            "Favorites unavailable";

        replaceContent(
            layout.results,

            createAPIErrorState(error, {
                onRetry: refreshRoute,
            })
        );

        return null;

    } finally {
        if (
            isPageCurrent(context, layout.page)
        ) {
            setBusy(main, false);
        }
    }
}

/* ============================================================
   PUBLIC FAVORITES PAGE MODULE
   ============================================================ */

export const favoritesPage = Object.freeze({
    render: renderFavoritesPage,
});

export default favoritesPage;
