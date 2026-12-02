/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    IMAGE_CONFIG,
    MOVIE_CONFIG,
} from "../core/config.js";

import * as state from "../core/state.js";

import {
    buildRoute,
    buildMovieRoute,
    navigate,
    refreshRoute,
} from "../core/router.js";

import {
    getAPIErrorMessage,
} from "../core/api.js";

import {
    getMovieDetails,
    getMovieRatingDistribution,
} from "../services/movieService.js";

import {
    getContentRecommendations,
} from "../services/recommendationService.js";

import {
    getOptionalMovieMetadata,
    getMovieArtwork,
    getMovieOverview,
    getMovieRuntime,
    getMovieDirectors,
    getMovieTrailerUrl,
} from "../services/tmdbService.js";

import * as userService from "../services/userService.js";

import {
    createElement,
    createImage,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatMovieTitle,
    formatReleaseYear,
    formatGenres,
    formatRating,
    formatRatingCount,
    formatRuntime,
    formatNumber,
} from "../utils/formatters.js";

import {
    createMovieRow,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createMovieDetailsSkeleton,
    createMovieCollectionSkeleton,
    setButtonLoading,
} from "../components/loading.js";

import {
    createRatingInput,
    getRatingValue,
    setRatingValue,
    setRatingDisabled,
} from "../components/rating.js";

import {
    createAPIErrorState,
    createNotFoundState,
    createUnavailableState,
    createAlert,
} from "../components/states.js";

import {
    showSuccess,
    showError,
    showWarning,
} from "../components/toast.js";

import { confirmDanger } from "../components/modal.js";

/* ============================================================
   PAGE HELPERS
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

function parseMovieId(value) {
    if (!/^\d+$/.test(String(value ?? ""))) {
        return null;
    }

    const movieId = Number(value);

    return Number.isSafeInteger(movieId) && movieId > 0
        ? movieId
        : null;
}

function redirectToLogin(movieId) {
    navigate(ROUTES.LOGIN, {
        query: {
            redirect: buildMovieRoute(movieId).slice(1),
        },
    });
}

/* ============================================================
   BUTTON AND LINK HELPERS
   ============================================================ */

function createActionButton(label, icon, variant = "secondary") {
    return createElement("button", {
        className: `btn btn-${variant}`,
        attributes: {
            type: "button",
        },
        children: [
            createIcon(icon, { size: 19 }),
            createElement("span", { text: label }),
        ],
    });
}

function createBackLink() {
    return createElement("a", {
        className: "text-link movie-details-back",
        attributes: {
            href: buildRoute(ROUTES.EXPLORE),
        },
        children: [
            createIcon("arrowLeft", { size: 18 }),
            "Back to explore",
        ],
    });
}

function createPanel(title, ...children) {
    return createElement("section", {
        className: "panel",
        children: [
            createElement("h2", {
                className: "panel-title",
                text: title,
            }),
            ...children,
        ],
    });
}

/* ============================================================
   MOVIE GENRES
   ============================================================ */

function createMovieGenres(movie) {
    const genres = Array.isArray(movie.genres)
        ? movie.genres
        : [];

    return createElement("div", {
        className: "movie-details-genres chip-group",
        children: genres.map(genre =>
            createElement("a", {
                className: "chip",
                text: genre,
                attributes: {
                    href: buildRoute(
                        ROUTES.EXPLORE,
                        {},
                        { genre }
                    ),
                },
            })
        ),
    });
}

/* ============================================================
   MOVIE METADATA
   ============================================================ */

function createMovieMetadata(movie) {
    const rating = formatRating(
        movie.average_rating,
        {
            includeScale: true,
            fallback: "Not rated",
        }
    );

    const runtime = formatRuntime(
        getMovieRuntime(movie),
        ""
    );

    return createElement("div", {
        className: "movie-details-meta",
        children: [
            createElement("span", {
                className: "hero-rating",
                children: [
                    createIcon("star", {
                        size: 20,
                        filled: true,
                    }),
                    rating,
                ],
            }),

            createElement("span", {
                text: formatRatingCount(movie.rating_count),
            }),

            createElement("span", {
                text: formatReleaseYear(movie.release_year),
            }),

            runtime
                ? createElement("span", {
                    children: [
                        createIcon("clock", { size: 17 }),
                        runtime,
                    ],
                })
                : null,
        ],
    });
}

/* ============================================================
   LIBRARY ACTIONS
   ============================================================ */

function createLibraryActions(movie, context) {
    const favoriteButton = createActionButton(
        "Add to favorites",
        "heart"
    );

    const watchlistButton = createActionButton(
        "Add to watchlist",
        "bookmark"
    );

    const pending = new Set();

    function updateButton(button, saved, label, icon) {
        button.classList.toggle("is-active", saved);

        button.setAttribute(
            "aria-pressed",
            String(saved)
        );

        replaceContent(
            button,
            createIcon(icon, {
                size: 19,
                filled: saved,
            }),
            createElement("span", { text: label })
        );
    }

    function synchronize() {
        const authenticated = state.isAuthenticated();

        const favorite = authenticated
            && state.isFavorite(movie.movie_id);

        const watchlist = authenticated
            && state.isInWatchlist(movie.movie_id);

        updateButton(
            favoriteButton,
            favorite,
            favorite ? "In favorites" : "Add to favorites",
            "heart"
        );

        updateButton(
            watchlistButton,
            watchlist,
            watchlist ? "In watchlist" : "Add to watchlist",
            "bookmark"
        );

        favoriteButton.disabled =
            pending.has("favorites");

        watchlistButton.disabled =
            pending.has("watchlist");
    }

    async function executeAction(collection, button, handler) {
        if (
            context.signal?.aborted
            || pending.has(collection)
        ) {
            return;
        }

        if (!state.isAuthenticated()) {
            redirectToLogin(movie.movie_id);
            return;
        }

        const expectedToken = state.getSessionToken();

        pending.add(collection);

        button.disabled = true;

        button.setAttribute("aria-busy", "true");

        try {
            const result = await handler(
                movie.movie_id,
                {
                    signal: context.signal ?? null,
                }
            );

            if (
                context.signal?.aborted
                || state.getSessionToken() !== expectedToken
            ) {
                return;
            }

            const title = formatMovieTitle(movie);

            showSuccess(
                result.isSaved
                    ? `${title} has been added to your ${collection}.`
                    : `${title} has been removed from your ${collection}.`
            );

        } catch (error) {
            if (
                error?.name !== "AbortError"
                && !context.signal?.aborted
                && state.getSessionToken() === expectedToken
            ) {
                showError(getAPIErrorMessage(error));
            }

        } finally {
            pending.delete(collection);

            button.removeAttribute("aria-busy");

            if (!context.signal?.aborted) {
                synchronize();
            }
        }
    }

    favoriteButton.addEventListener("click", () => {
        void executeAction(
            "favorites",
            favoriteButton,
            userService.toggleFavorite
        );
    });

    watchlistButton.addEventListener("click", () => {
        void executeAction(
            "watchlist",
            watchlistButton,
            userService.toggleWatchlistMovie
        );
    });

    const container = createElement("div", {
        className: "movie-details-actions btn-group",
        children: [
            favoriteButton,
            watchlistButton,
        ],
    });

    synchronize();

    const unsubscribe = state.subscribe(
        (snapshot, section) => {
            if (
                section === "auth"
                || section === "library"
            ) {
                synchronize();
            }
        }
    );

    context.signal?.addEventListener(
        "abort",
        unsubscribe,
        { once: true }
    );

    return container;
}

/* ============================================================
   MOVIE HEADER
   ============================================================ */

function createMovieHeader(movie, context) {
    const title = formatMovieTitle(movie);

    const artwork = getMovieArtwork(movie, {
        large: true,
    });

    const poster = createImage({
        src: artwork.posterUrl,
        fallback: IMAGE_CONFIG.placeholderPath,
        alt: `Poster for ${title}`,
        className: "movie-poster-image",
        lazy: false,
    });

    const backdrop = createImage({
        src: getMovieArtwork(movie).backdropUrl,
        fallback: IMAGE_CONFIG.backdropPlaceholderPath,
        alt: "",
        className: "hero-backdrop-image",
        lazy: false,
    });

    const originalTitle =
        typeof movie.original_title === "string"
            ? movie.original_title.trim()
            : "";

    const description = createElement("p", {
        className: "movie-details-overview",
        text: getMovieOverview(movie)
            ?? "A cinematic overview is not currently available.",
    });

    const metadata = createMovieMetadata(movie);

    const trailerContainer = createElement("div");

    const hero = createElement("section", {
        className: "movie-details-hero",
        children: [
            createElement("div", {
                className: "hero-backdrop",
                attributes: {
                    "aria-hidden": "true",
                },
                children: [backdrop],
            }),

            createElement("div", {
                className: "movie-details-header",
                children: [
                    createElement("div", {
                        className: "movie-details-poster",
                        children: [poster],
                    }),

                    createElement("div", {
                        className: "movie-details-info",
                        children: [
                            createElement("span", {
                                className: "page-eyebrow",
                                text: "Movie details",
                            }),

                            createElement("h1", {
                                className: "movie-details-title",
                                text: title,
                            }),

                            originalTitle && originalTitle !== title
                                ? createElement("p", {
                                    className: "movie-details-original-title",
                                    text: originalTitle,
                                })
                                : null,

                            metadata,

                            createMovieGenres(movie),

                            description,

                            createLibraryActions(
                                movie,
                                context
                            ),

                            trailerContainer,
                        ],
                    }),
                ],
            }),
        ],
    });

    return {
        element: hero,
        poster,
        backdrop,
        description,
        metadata,
        trailerContainer,
    };
}

/* ============================================================
   MOVIE FACTS
   ============================================================ */

function createMovieFact(label, value) {
    return createElement("div", {
        className: "movie-fact",
        children: [
            createElement("dt", {
                className: "movie-fact-label",
                text: label,
            }),

            createElement("dd", {
                className: "movie-fact-value",
                text: value,
            }),
        ],
    });
}

function createMovieFacts(movie) {
    const directors = getMovieDirectors(movie);

    return createPanel(
        "Movie information",

        createElement("dl", {
            className: "movie-facts",
            children: [
                createMovieFact(
                    "Release year",
                    formatReleaseYear(movie.release_year)
                ),

                createMovieFact(
                    "Genres",
                    formatGenres(movie.genres, {
                        limit: 19,
                        separator: ", ",
                    })
                ),

                createMovieFact(
                    "Runtime",
                    formatRuntime(getMovieRuntime(movie))
                ),

                createMovieFact(
                    "Director",
                    directors.join(", ") || "Not available"
                ),

                createMovieFact(
                    "Average rating",
                    formatRating(movie.average_rating, {
                        includeScale: true,
                    })
                ),

                createMovieFact(
                    "Total ratings",
                    formatNumber(movie.rating_count)
                ),

                createMovieFact(
                    "MovieLens ID",
                    String(movie.movie_id)
                ),
            ],
        })
    );
}

/* ============================================================
   MOVIE TAGS
   ============================================================ */

function createMovieTags(movie) {
    const tags = Array.isArray(movie.tags)
        ? movie.tags.filter(
            entry => typeof entry?.tag === "string"
                && entry.tag.trim()
        )
        : [];

    return createPanel(
        "Community tags",

        tags.length
            ? createElement("div", {
                className: "movie-tags",
                children: tags.map(entry =>
                    createElement("span", {
                        className: "movie-tag",
                        text: entry.tag,
                        attributes: {
                            title: Number.isSafeInteger(entry.frequency)
                                ? `${entry.frequency} occurrences`
                                : entry.tag,
                        },
                    })
                ),
            })

            : createElement("p", {
                className: "panel-description",
                text: "No community tags available.",
            })
    );
}

/* ============================================================
   RATING DISTRIBUTION
   ============================================================ */

function createRatingDistribution(response) {
    // Accept the distribution collection from the API.
    const entries = response.distribution
        ?? response.rating_distribution
        ?? response.items;

    if (!Array.isArray(entries)) {
        throw new TypeError(
            "Invalid rating distribution response."
        );
    }

    const counts = new Map();

    for (const entry of entries) {
        if (
            typeof entry?.rating === "number"
            && Number.isInteger(entry.rating * 2)
            && entry.rating >= 0.5
            && entry.rating <= 5
            && Number.isSafeInteger(entry.frequency)
            && entry.frequency >= 0
        ) {
            counts.set(entry.rating, entry.frequency);
        }
    }

    const total = [...counts.values()].reduce(
        (sum, frequency) => sum + frequency,
        0
    );

    const rows = Array.from(
        { length: 10 },

        (_, index) => {
            const rating = 5 - index * 0.5;

            const frequency = counts.get(rating) ?? 0;

            const percentage = total > 0
                ? frequency / total * 100
                : 0;

            const fill = createElement("div", {
                className: "rating-distribution-fill",
            });

            fill.style.width = `${percentage}%`;

            return createElement("div", {
                className: "rating-distribution-row",
                attributes: {
                    "aria-label":
                        `${rating} stars: ${frequency} ratings`,
                },
                children: [
                    createElement("span", {
                        className: "rating-distribution-label",
                        text: `${rating.toFixed(1)} ★`,
                    }),

                    createElement("div", {
                        className: "rating-distribution-track",
                        attributes: {
                            "aria-hidden": "true",
                        },
                        children: [fill],
                    }),

                    createElement("span", {
                        className: "rating-distribution-count",
                        text: formatNumber(frequency),
                    }),
                ],
            });
        }
    );

    return createPanel(
        "Rating distribution",

        createElement("p", {
            className: "panel-description",
            text: formatRatingCount(total),
        }),

        createElement("div", {
            className: "rating-distribution",
            children: rows,
        })
    );
}

/* ============================================================
   PERSONAL RATING PANEL
   ============================================================ */

function createPersonalRatingPanel(movie, context) {
    const container = createElement("div", {
        className: "personal-rating-panel",
    });

    if (!state.isAuthenticated()) {
        const signIn = createActionButton(
            "Sign in to rate",
            "login",
            "primary"
        );

        signIn.addEventListener("click", () => {
            redirectToLogin(movie.movie_id);
        });

        replaceContent(
            container,
            createPanel(
                "Your rating",

                createElement("p", {
                    className: "panel-description",
                    text: "Sign in to rate this movie and improve your recommendations.",
                }),

                signIn
            )
        );

        return container;
    }

    const existingRating =
        state.getMovieRating(movie.movie_id);

    const ratingInput = createRatingInput({
        value: existingRating?.rating ?? null,
        signal: context.signal ?? null,
    });

    const saveButton = createActionButton(
        "Save rating",
        "star",
        "primary"
    );

    const removeButton = createActionButton(
        "Remove rating",
        "trash",
        "danger"
    );

    const status = createElement("p", {
        className: "form-help",
        attributes: {
            "aria-live": "polite",
        },
    });

    let pending = false;

    function synchronizeSavedRating(resetInput = false) {
        const saved =
            state.getMovieRating(movie.movie_id);

        removeButton.hidden = !saved;

        status.textContent = saved
            ? `Saved rating: ${formatRating(saved.rating)} / 5`
            : "You have not rated this movie yet.";

        if (resetInput) {
            setRatingValue(
                ratingInput,
                saved?.rating ?? null
            );
        }
    }

    function setPending(value) {
        pending = value;

        setRatingDisabled(ratingInput, value);

        saveButton.disabled = value;

        removeButton.disabled = value;
    }

    saveButton.addEventListener("click", async () => {
        if (pending || context.signal?.aborted) {
            return;
        }

        const rating = getRatingValue(ratingInput);

        if (rating === null) {
            showWarning("Select a rating first.");
            return;
        }

        const expectedToken = state.getSessionToken();

        setPending(true);

        setButtonLoading(saveButton, true, {
            label: "Saving...",
        });

        try {
            await userService.setMovieRating(
                movie.movie_id,
                rating,
                {
                    signal: context.signal ?? null,
                }
            );

            if (
                context.signal?.aborted
                || state.getSessionToken() !== expectedToken
            ) {
                return;
            }

            synchronizeSavedRating(true);

            showSuccess("Your movie rating has been saved.");

        } catch (error) {
            if (
                error?.name !== "AbortError"
                && !context.signal?.aborted
                && state.getSessionToken() === expectedToken
            ) {
                showError(getAPIErrorMessage(error));
            }

        } finally {
            setButtonLoading(saveButton, false);
            setPending(false);
        }
    });

    removeButton.addEventListener("click", async () => {
        if (pending || context.signal?.aborted) {
            return;
        }

        const expectedToken = state.getSessionToken();

        setPending(true);

        try {
            const confirmed = await confirmDanger({
                title: "Remove rating",
                message: "Do you want to remove your rating for this movie?",
                confirmLabel: "Remove rating",
                signal: context.signal ?? null,
            });

            if (
                !confirmed
                || context.signal?.aborted
                || state.getSessionToken() !== expectedToken
            ) {
                return;
            }

            setButtonLoading(removeButton, true, {
                label: "Removing...",
            });

            await userService.deleteMovieRating(
                movie.movie_id,
                {
                    signal: context.signal ?? null,
                }
            );

            if (
                context.signal?.aborted
                || state.getSessionToken() !== expectedToken
            ) {
                return;
            }

            synchronizeSavedRating(true);

            showSuccess("Your movie rating has been removed.");

        } catch (error) {
            if (
                error?.name !== "AbortError"
                && !context.signal?.aborted
                && state.getSessionToken() === expectedToken
            ) {
                showError(getAPIErrorMessage(error));
            }

        } finally {
            setButtonLoading(removeButton, false);
            setPending(false);
        }
    });

    synchronizeSavedRating();

    replaceContent(
        container,

        createPanel(
            "Your rating",

            status,

            ratingInput,

            createElement("div", {
                className: "personal-rating-actions btn-group",
                children: [
                    saveButton,
                    removeButton,
                ],
            })
        )
    );

    return container;
}

/* ============================================================
   EXTERNAL MOVIE METADATA
   ============================================================ */

async function loadMovieMetadata(layout, movie, context) {
    if (movie.tmdb_id === null || movie.tmdb_id === undefined) {
        return;
    }

    try {
        const metadata = await getOptionalMovieMetadata(
            movie.movie_id,
            {
                signal: context.signal ?? null,
            }
        );

        if (
            !isPageCurrent(context, layout.page)
            || !metadata.tmdb_metadata_available
        ) {
            return;
        }

        const enrichedMovie = {
            ...movie,
            ...metadata,
        };

        const artwork = getMovieArtwork(enrichedMovie, {
            large: true,
        });

        if (artwork.hasPoster) {
            layout.header.poster.src = artwork.posterUrl;
        }

        if (artwork.hasBackdrop) {
            layout.header.backdrop.src =
                getMovieArtwork(enrichedMovie).backdropUrl;
        }

        const overview = getMovieOverview(enrichedMovie);

        if (overview) {
            layout.header.description.textContent = overview;
        }

        const metadataElement =
            createMovieMetadata(enrichedMovie);

        layout.header.metadata.replaceWith(metadataElement);

        layout.header.metadata = metadataElement;

        replaceContent(
            layout.facts,
            createMovieFacts(enrichedMovie)
        );

        const trailerUrl = getMovieTrailerUrl(enrichedMovie);

        if (trailerUrl) {
            replaceContent(
                layout.header.trailerContainer,

                createElement("a", {
                    className: "btn btn-outline",
                    attributes: {
                        href: trailerUrl,
                        target: "_blank",
                        rel: "noopener noreferrer",
                    },
                    children: [
                        createIcon("play", { size: 18 }),
                        "Watch trailer",
                        createIcon("externalLink", { size: 15 }),
                    ],
                })
            );
        }

    } catch {
        // External artwork is optional.
        // Preserve the local catalog information.
    }
}

/* ============================================================
   RATING DISTRIBUTION LOADING
   ============================================================ */

async function loadRatingDistribution(layout, movie, context) {
    try {
        const response = await getMovieRatingDistribution(
            movie.movie_id,
            {
                signal: context.signal ?? null,
            }
        );

        if (!isPageCurrent(context, layout.page)) {
            return;
        }

        replaceContent(
            layout.distribution,
            createRatingDistribution(response)
        );

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
        ) {
            return;
        }

        replaceContent(
            layout.distribution,

            createPanel(
                "Rating distribution",

                createAlert({
                    variant: "warning",
                    message: "Rating distribution is currently unavailable.",
                })
            )
        );
    }
}

/* ============================================================
   PERSONAL LIBRARY LOADING
   ============================================================ */

async function loadPersonalRating(layout, movie, context) {
    const expectedToken = state.getSessionToken();

    try {
        if (state.isAuthenticated()) {
            await userService.ensureLibraryLoaded({
                signal: context.signal ?? null,
            });
        }

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        replaceContent(
            layout.personalRating,
            createPersonalRatingPanel(movie, context)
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
            layout.personalRating,

            createUnavailableState({
                title: "Personal ratings unavailable",
                message: "Your personal movie data could not be loaded.",
                onRetry: refreshRoute,
            })
        );
    }
}

/* ============================================================
   SIMILAR MOVIE RECOMMENDATIONS
   ============================================================ */

async function loadSimilarMovies(layout, movie, context) {
    try {
        const response = await getContentRecommendations(
            movie.movie_id,
            {
                limit: MOVIE_CONFIG.similarMoviesLimit,
                signal: context.signal ?? null,
            }
        );

        if (!isPageCurrent(context, layout.page)) {
            return;
        }

        const movies = response.items.filter(
            item => item.movie_id !== movie.movie_id
        );

        // Clean up old collections before registering the new one.
        destroyMovieCollections(layout.similar);

        const collection = createMovieRow(movies, {
            title: "Similar movies",
            showRecommendation: true,
            signal: context.signal ?? null,
        });

        replaceContent(layout.similar, collection);

        activateMovieCollections(layout.similar);

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
        ) {
            return;
        }

        replaceContent(
            layout.similar,

            createUnavailableState({
                title: "Similar movies unavailable",
                message: "Related recommendations could not be loaded.",
                onRetry: refreshRoute,
            })
        );
    }
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createDetailsLayout(movie, context) {
    const header = createMovieHeader(movie, context);

    const facts = createElement("div", {
        children: [createMovieFacts(movie)],
    });

    const distribution = createElement("div", {
        children: [
            createPanel(
                "Rating distribution",

                createElement("p", {
                    className: "panel-description",
                    text: "Loading audience ratings...",
                })
            ),
        ],
    });

    const personalRating = createElement("div", {
        children: [
            createPanel(
                "Your rating",

                createElement("p", {
                    className: "panel-description",
                    text: "Loading personal rating...",
                })
            ),
        ],
    });

    const similar = createElement("div", {
        children: [
            createMovieCollectionSkeleton({
                count: 6,
                horizontal: true,
                label: "Loading similar movies",
            }),
        ],
    });

    const page = createElement("div", {
        className: "page-container movie-details-page page-enter",
        children: [
            createBackLink(),

            header.element,

            createElement("div", {
                className: "movie-information-grid",
                children: [
                    facts,
                    distribution,
                ],
            }),

            personalRating,

            createMovieTags(movie),

            similar,
        ],
    });

    return {
        page,
        header,
        facts,
        distribution,
        personalRating,
        similar,
    };
}

/* ============================================================
   PUBLIC MOVIE DETAILS PAGE HANDLER
   ============================================================ */

export async function renderMovieDetailsPage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    const movieId = parseMovieId(
        context.params?.movieId
    );

    destroyMovieCollections(main);

    if (movieId === null) {
        replaceContent(
            main,

            createNotFoundState({
                title: "Movie not found",
                message: "The requested movie identifier is invalid.",
            })
        );

        setBusy(main, false);

        return null;
    }

    setBusy(main, true);

    replaceContent(
        main,
        createMovieDetailsSkeleton()
    );

    let layout = null;

    try {
        const movie = await getMovieDetails(
            movieId,
            {
                signal: context.signal ?? null,
            }
        );

        context.signal?.throwIfAborted();

        if (
            typeof context.isCurrent === "function"
            && !context.isCurrent()
        ) {
            return null;
        }

        layout = createDetailsLayout(movie, context);

        replaceContent(main, layout.page);

        // Display core catalog data before optional enrichment.

        setBusy(main, false);

        await Promise.all([
            loadMovieMetadata(layout, movie, context),

            loadRatingDistribution(layout, movie, context),

            loadPersonalRating(layout, movie, context),

            loadSimilarMovies(layout, movie, context),
        ]);

        return layout.page;

    } catch (error) {
        if (
            error?.name === "AbortError"
            || context.signal?.aborted
            || (
                typeof context.isCurrent === "function"
                && !context.isCurrent()
            )
        ) {
            return null;
        }

        replaceContent(
            main,

            createAPIErrorState(error, {
                onRetry: refreshRoute,
            })
        );

        return null;

    } finally {
        if (
            !context.signal?.aborted
            && (
                typeof context.isCurrent !== "function"
                || context.isCurrent()
            )
        ) {
            setBusy(main, false);
        }
    }
}

/* ============================================================
   PUBLIC MOVIE DETAILS PAGE MODULE
   ============================================================ */

export const movieDetailsPage = Object.freeze({
    render: renderMovieDetailsPage,
});

export default movieDetailsPage;
