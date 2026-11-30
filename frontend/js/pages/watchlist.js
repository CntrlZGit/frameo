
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
    getAPIErrorMessage,
} from "../core/api.js";

import {
    getMovieDetails,
} from "../services/movieService.js";

import {
    getWatchlist,
    removeWatchlistMovie,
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
    formatDate,
} from "../utils/formatters.js";

import {
    createMovieGrid,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createMovieCollectionSkeleton,
    setButtonLoading,
} from "../components/loading.js";

import {
    createEmptyWatchlistState,
    createNoResultsState,
    createAuthenticationRequiredState,
    createAPIErrorState,
    createAlert,
} from "../components/states.js";

import {
    createPagination,
    shouldShowPagination,
} from "../components/pagination.js";

import {
    showSuccess,
    showError,
} from "../components/toast.js";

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

function isPageCurrent(context, layout) {
    return (
        !context.signal?.aborted
        && layout.page.isConnected
        && state.getSessionToken() === layout.expectedToken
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
        text: "Loading your watchlist...",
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
                    createIcon("bookmark", {
                        size: 32,
                    }),
                    "Watchlist",
                ],
            }),

            createElement("p", {
                className: "page-description",
                text:
                    "Save movies you want to watch later "
                    + "and plan your next cinematic adventure.",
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
            placeholder: "Search this page...",
            maxlength: 200,
            autocomplete: "off",
            "aria-label": "Search watchlist movies on this page",
        },
    });

    const sort = createElement("select", {
        className: "form-select library-sort",

        attributes: {
            "aria-label": "Sort watchlist movies",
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
   PAGE STRUCTURE
   ============================================================ */

function createWatchlistLayout(expectedToken) {
    const header = createPageHeader();

    const toolbar = createLibraryToolbar();

    toolbar.element.hidden = true;

    const notice = createElement("div");

    const results = createElement("div", {
        children: [
            createMovieCollectionSkeleton({
                count: 8,
                label: "Loading watchlist movies",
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
        expectedToken,
        entries: [],
        items: [],
        offset: 0,
        loading: false,
        requestVersion: 0,
        pendingRemovals: new Set(),
        movieCache: new Map(),
    };
}

/* ============================================================
   WATCHLIST ENTRY SORTING
   ============================================================ */

function getSavedTimestamp(entry) {
    const timestamp = Date.parse(entry.created_at);

    return Number.isFinite(timestamp)
        ? timestamp
        : 0;
}

function getSortedEntries(layout) {
    const oldestFirst =
        layout.toolbar.sort.value === "oldest";

    return [...layout.entries].sort(
        (first, second) => {
            const difference =
                getSavedTimestamp(second)
                - getSavedTimestamp(first);

            return (
                (oldestFirst ? -difference : difference)
                || first.movie_id - second.movie_id
            );
        }
    );
}

/* ============================================================
   MOVIE DETAILS LOADING
   ============================================================ */

async function loadMovieBatch(entries, layout, context) {
    const results = new Array(entries.length);

    let nextIndex = 0;

    async function worker() {
        while (nextIndex < entries.length) {
            context.signal?.throwIfAborted();

            if (!isPageCurrent(context, layout)) {
                throw new DOMException(
                    "The current page is no longer active.",
                    "AbortError"
                );
            }

            const index = nextIndex++;

            const entry = entries[index];

            try {
                let movie = layout.movieCache.get(
                    entry.movie_id
                );

                if (!movie) {
                    movie = await getMovieDetails(
                        entry.movie_id,
                        {
                            signal: context.signal ?? null,
                        }
                    );

                    context.signal?.throwIfAborted();

                    if (!isPageCurrent(context, layout)) {
                        throw new DOMException(
                            "The user session has changed.",
                            "AbortError"
                        );
                    }

                    layout.movieCache.set(
                        entry.movie_id,
                        movie
                    );
                }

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

    await Promise.all(
        Array.from(
            {
                length: Math.min(
                    MAX_CONCURRENT_REQUESTS,
                    entries.length
                ),
            },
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

function filterMovies(items, query, sortBy) {
    const normalizedQuery =
        query.trim().toLowerCase();

    const filtered = items.filter(entry => {
        const title =
            formatMovieTitle(entry.movie)
                .toLowerCase();

        const originalTitle =
            typeof entry.movie.original_title === "string"

                ? entry.movie.original_title.toLowerCase()

                : "";

        return (
            !normalizedQuery
            || title.includes(normalizedQuery)
            || originalTitle.includes(normalizedQuery)
        );
    });

    function compareTitles(first, second) {
        return formatMovieTitle(first.movie)
            .localeCompare(
                formatMovieTitle(second.movie),
                "en",
                {
                    sensitivity: "base",
                }
            );
    }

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
                    Date.parse(first.savedAt)
                    - Date.parse(second.savedAt)
                    || compareTitles(first, second)
                );

            case "recent":
            default:
                return (
                    Date.parse(second.savedAt)
                    - Date.parse(first.savedAt)
                    || compareTitles(first, second)
                );
        }
    });

    return filtered;
}

/* ============================================================
   WATCHLIST REMOVAL
   ============================================================ */

async function handleRemoveMovie(
    movie,
    button,
    layout,
    context
) {
    const movieId = movie.movie_id;

    if (
        !isPageCurrent(context, layout)
        || layout.loading
        || layout.pendingRemovals.has(movieId)
    ) {
        return;
    }

    layout.pendingRemovals.add(movieId);

    setButtonLoading(button, true, {
        label: "Removing...",
    });

    try {
        await removeWatchlistMovie(
            movieId,
            {
                signal: context.signal ?? null,
            }
        );

        if (!isPageCurrent(context, layout)) {
            return;
        }

        layout.entries = layout.entries.filter(
            entry => entry.movie_id !== movieId
        );

        showSuccess(
            `${formatMovieTitle(movie)} `
            + "has been removed from your watchlist."
        );

        const maximumOffset = Math.max(
            0,
            Math.floor(
                (layout.entries.length - 1) / PAGE_SIZE
            ) * PAGE_SIZE
        );

        await loadWatchlistPage(
            layout,
            context,
            Math.min(layout.offset, maximumOffset)
        );

    } catch (error) {
        if (
            error?.name !== "AbortError"
            && isPageCurrent(context, layout)
        ) {
            showError(
                getAPIErrorMessage(error)
            );
        }

    } finally {
        layout.pendingRemovals.delete(movieId);

        setButtonLoading(button, false);

        for (const currentButton of
            layout.results.querySelectorAll(
                "[data-watchlist-remove]"
            )
        ) {
            if (
                Number(currentButton.dataset.watchlistRemove)
                === movieId
            ) {
                currentButton.disabled = false;
            }
        }
    }
}

/* ============================================================
   WATCHLIST CARD ACTIONS
   ============================================================ */

function createWatchlistActions(entry, layout, context) {
    const movie = entry.movie;

    const button = createElement("button", {
        className: "btn btn-outline btn-sm",

        attributes: {
            type: "button",
            "data-watchlist-remove": movie.movie_id,
            "aria-label":
                `Remove ${formatMovieTitle(movie)} from watchlist`,
            disabled:
                layout.pendingRemovals.has(movie.movie_id),
        },

        children: [
            createIcon("bookmark", {
                size: 17,
                filled: true,
            }),

            "Remove",
        ],
    });

    button.addEventListener("click", () => {
        void handleRemoveMovie(
            movie,
            button,
            layout,
            context
        );
    });

    return createElement("div", {
        className: "library-item-actions",

        children: [
            createElement("small", {
                className: "form-help",
                text: `Added ${formatDate(entry.savedAt)}`,
            }),

            button,
        ],
    });
}

/* ============================================================
   PAGINATION RENDERING
   ============================================================ */

function renderPagination(layout, context) {
    const total = layout.entries.length;

    const metadata = {
        limit: PAGE_SIZE,

        offset: layout.offset,

        returned_count: Math.min(
            PAGE_SIZE,
            Math.max(0, total - layout.offset)
        ),

        has_more:
            layout.offset + PAGE_SIZE < total,
    };

    replaceContent(layout.pagination);

    if (!shouldShowPagination(metadata)) {
        return;
    }

    replaceContent(
        layout.pagination,

        createPagination(metadata, {
            signal: context.signal ?? null,

            onPageChange: async ({ offset }) => {
                if (
                    layout.loading
                    || layout.pendingRemovals.size > 0
                ) {
                    return;
                }

                layout.toolbar.search.value = "";

                await loadWatchlistPage(
                    layout,
                    context,
                    offset
                );

                if (isPageCurrent(context, layout)) {
                    layout.toolbar.element.scrollIntoView({
                        block: "start",
                        behavior: "instant",
                    });
                }
            },
        })
    );
}

/* ============================================================
   WATCHLIST RENDERING
   ============================================================ */

function renderWatchlist(layout, context) {
    if (!isPageCurrent(context, layout)) {
        return;
    }

    destroyMovieCollections(layout.results);

    layout.count.textContent = formatCount(
        layout.entries.length,
        "saved movie"
    );

    layout.toolbar.element.hidden =
        layout.entries.length === 0;

    if (!layout.entries.length) {
        replaceContent(
            layout.results,
            createEmptyWatchlistState()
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
                    "Your watchlist is saved, but movie "
                    + "details could not be loaded.",
            })
        );

        renderPagination(layout, context);

        return;
    }

    const filtered = filterMovies(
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

                    renderWatchlist(layout, context);
                },
            })
        );

        renderPagination(layout, context);

        return;
    }

    const collection = createMovieGrid(
        filtered.map(entry => entry.movie),

        {
            title: "Your watchlist",
            showFavorite: true,
            loadArtwork: true,
            signal: context.signal ?? null,
        }
    );

    const header = collection.querySelector(
        ".section-header"
    );

    if (header) {
        header.hidden = true;
    }

    const entriesById = new Map(
        filtered.map(entry => [
            entry.movie.movie_id,
            entry,
        ])
    );

    for (const card of collection.querySelectorAll(
        ".movie-card"
    )) {
        const movieId = Number(card.dataset.movieId);

        const entry = entriesById.get(movieId);

        if (entry) {
            card.appendChild(
                createWatchlistActions(
                    entry,
                    layout,
                    context
                )
            );
        }
    }

    replaceContent(
        layout.results,
        collection
    );

    activateMovieCollections(layout.results);

    renderPagination(layout, context);
}

/* ============================================================
   WATCHLIST PAGE LOADING
   ============================================================ */

async function loadWatchlistPage(
    layout,
    context,
    offset = 0
) {
    if (!isPageCurrent(context, layout)) {
        return;
    }

    const requestVersion =
        ++layout.requestVersion;

    layout.loading = true;

    layout.toolbar.search.disabled = true;

    layout.toolbar.sort.disabled = true;

    layout.offset = offset;

    setBusy(layout.results, true);

    destroyMovieCollections(layout.results);

    replaceContent(layout.pagination);

    replaceContent(
        layout.results,

        createMovieCollectionSkeleton({
            count: 8,
            label: "Loading saved movies",
        })
    );

    try {
        const entries = getSortedEntries(layout)
            .slice(offset, offset + PAGE_SIZE);

        const result = await loadMovieBatch(
            entries,
            layout,
            context
        );

        if (
            !isPageCurrent(context, layout)
            || requestVersion !== layout.requestVersion
        ) {
            return;
        }

        layout.items = result.items;

        const notices = [];

        if (layout.entries.length > PAGE_SIZE) {
            notices.push(
                createAlert({
                    variant: "info",

                    title: "Watchlist browsing",

                    message:
                        "Browse your complete watchlist using pagination. "
                        + "Title search, rating and year sorting "
                        + "apply to the current page.",
                })
            );
        }

        if (result.failedCount > 0) {
            notices.push(
                createAlert({
                    variant: "warning",

                    title: "Some movies could not be loaded",

                    message:
                        "Your saved movies have not been deleted. "
                        + "Reload the page to try again.",
                })
            );
        }

        replaceContent(layout.notice, notices);

        renderWatchlist(layout, context);

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout)
            || requestVersion !== layout.requestVersion
        ) {
            return;
        }

        replaceContent(
            layout.results,

            createAPIErrorState(error, {
                onRetry: refreshRoute,
            })
        );

    } finally {
        if (
            isPageCurrent(context, layout)
            && requestVersion === layout.requestVersion
        ) {
            layout.loading = false;

            layout.toolbar.search.disabled = false;

            layout.toolbar.sort.disabled = false;

            setBusy(layout.results, false);
        }
    }
}

/* ============================================================
   PAGE EVENTS
   ============================================================ */

function registerPageEvents(layout, context) {
    layout.toolbar.search.addEventListener(
        "input",

        () => {
            if (
                !layout.loading
                && !layout.pendingRemovals.size
            ) {
                renderWatchlist(layout, context);
            }
        }
    );

    layout.toolbar.sort.addEventListener(
        "change",

        () => {
            if (
                layout.loading
                || layout.pendingRemovals.size
            ) {
                return;
            }

            const sort = layout.toolbar.sort.value;

            if (sort === "recent" || sort === "oldest") {
                void loadWatchlistPage(
                    layout,
                    context,
                    0
                );

            } else {
                renderWatchlist(layout, context);
            }
        }
    );
}

/* ============================================================
   PUBLIC WATCHLIST PAGE HANDLER
   ============================================================ */

export async function renderWatchlistPage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    destroyMovieCollections(main);

    if (!state.isAuthenticated()) {
        replaceContent(
            main,

            createAuthenticationRequiredState({
                message:
                    "Sign in to access your personal watchlist.",
            })
        );

        setBusy(main, false);

        return null;
    }

    const expectedToken = state.getSessionToken();

    const layout = createWatchlistLayout(
        expectedToken
    );

    setBusy(main, true);

    replaceContent(main, layout.page);

    try {
        const response = await getWatchlist({
            signal: context.signal ?? null,
        });

        if (!isPageCurrent(context, layout)) {
            return null;
        }

        layout.entries = response.items;

        registerPageEvents(layout, context);

        await loadWatchlistPage(
            layout,
            context,
            0
        );

        return layout.page;

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout)
        ) {
            return null;
        }

        layout.count.textContent =
            "Watchlist unavailable";

        replaceContent(
            layout.results,

            createAPIErrorState(error, {
                onRetry: refreshRoute,
            })
        );

        return null;

    } finally {
        if (isPageCurrent(context, layout)) {
            setBusy(main, false);
        }
    }
}

/* ============================================================
   PUBLIC WATCHLIST PAGE MODULE
   ============================================================ */

export const watchlistPage = Object.freeze({
    render: renderWatchlistPage,
});

export default watchlistPage;
