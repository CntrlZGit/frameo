
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    IMAGE_CONFIG,
    ROUTES,
} from "../core/config.js";

import {
    isAuthenticated,
    isFavorite,
    getSessionToken,
} from "../core/state.js";

import {
    buildMovieRoute,
    navigate,
} from "../core/router.js";

import {
    getAPIErrorMessage,
} from "../core/api.js";

import {
    toggleFavorite,
} from "../services/userService.js";

import {
    getMovieArtwork,
    getOptionalMovieMetadata,
} from "../services/tmdbService.js";

import {
    getRecommendationScore,
    getRecommendationReason,
} from "../services/recommendationService.js";

import {
    createElement,
    createImage,
    replaceContent,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatMovieTitle,
    formatReleaseYear,
    formatGenres,
    formatRating,
    formatRecommendationScore,
} from "../utils/formatters.js";

import {
    showSuccess,
    showError,
} from "./toast.js";

/* ============================================================
   COMPONENT STATE
   ============================================================ */

const cardRegistry = new WeakMap();

const pendingFavorites = new Set();

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateMovie(movie) {

    if (
        !movie
        || typeof movie !== "object"
        || !Number.isSafeInteger(movie.movie_id)
        || movie.movie_id < 1
        || typeof movie.title !== "string"
    ) {

        throw new TypeError(
            "Invalid movie card information."
        );
    }

    return movie;
}

/* ============================================================
   MOVIE POSTER
   ============================================================ */

function createMoviePoster(movie) {

    const artwork =
        getMovieArtwork(movie);

    return createImage({

        src: artwork.posterUrl,

        fallback:
            IMAGE_CONFIG.placeholderPath,

        alt: `Poster for ${formatMovieTitle(movie)}`,

        className: "movie-poster-image",

        lazy: true,

    });
}

/* ============================================================
   RATING BADGE
   ============================================================ */

function createRatingBadge(movie) {

    const rating = formatRating(

        movie.average_rating,

        {
            fallback: "",
        }
    );

    if (!rating) {

        return null;
    }

    return createElement(

        "span",

        {

            className: "movie-rating-badge",

            attributes: {

                title:
                    `Average audience rating: ${rating} out of 5`,

                "aria-label":
                    `Rated ${rating} out of 5`,

            },

            children: [

                createIcon(

                    "star",

                    {

                        size: 14,

                        filled: true,

                    }
                ),

                createElement(

                    "span",

                    {
                        text: rating,
                    }
                ),

            ],

        }
    );
}

/* ============================================================
   POSTER CONTAINER
   ============================================================ */

function createPosterContainer(movie) {

    return createElement(

        "div",

        {

            className: "movie-poster",

            children: [

                createMoviePoster(movie),

                createRatingBadge(movie),

            ],

        }
    );
}

/* ============================================================
   MOVIE METADATA
   ============================================================ */

function createMovieMetadata(movie) {

    const year = formatReleaseYear(

        movie.release_year,

        ""
    );

    const genres = formatGenres(

        movie.genres,

        {

            limit: 2,

            fallback: "",

        }
    );

    return createElement(

        "div",

        {

            className: "movie-card-meta",

            children: [

                year

                    ? createElement(

                        "span",

                        {

                            className: "movie-card-year",

                            text: year,

                        }
                    )

                    : null,

                year && genres

                    ? createElement(

                        "span",

                        {

                            className: "meta-separator",

                            text: "·",

                            attributes: {

                                "aria-hidden": "true",

                            },

                        }
                    )

                    : null,

                genres

                    ? createElement(

                        "span",

                        {

                            className: "movie-card-genres",

                            text: genres,

                            attributes: {

                                title: formatGenres(

                                    movie.genres,

                                    {
                                        limit: 19,
                                    }
                                ),

                            },

                        }
                    )

                    : null,

            ],

        }
    );
}

/* ============================================================
   RECOMMENDATION LABEL
   ============================================================ */

function createRecommendationLabel(movie) {

    const score =
        getRecommendationScore(movie);

    const formattedScore =
        formatRecommendationScore(score);

    if (!formattedScore) {

        return null;
    }

    const reason =
        getRecommendationReason(movie);

    return createElement(

        "span",

        {

            className: "recommendation-label",

            attributes: {

                title:
                    reason || formattedScore.label,

            },

            children: [

                createIcon(

                    "sparkles",

                    {
                        size: 14,
                    }
                ),

                createElement(

                    "span",

                    {

                        text:
                            `${formattedScore.label}: `
                            + formattedScore.value,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   MOVIE INFORMATION
   ============================================================ */

function createMovieInformation(

    movie,

    showRecommendation

) {

    const title =
        formatMovieTitle(movie);

    return createElement(

        "div",

        {

            className: "movie-card-info",

            children: [

                createElement(

                    "h3",

                    {

                        className: "movie-card-title",

                        text: title,

                        attributes: {

                            title,

                        },

                    }
                ),

                createMovieMetadata(movie),

                showRecommendation

                    ? createRecommendationLabel(movie)

                    : null,

            ],

        }
    );
}

/* ============================================================
   FAVORITE BUTTON STATE
   ============================================================ */

function updateFavoriteButton(

    button,

    movie

) {

    const saved =
        isAuthenticated()
        && isFavorite(movie.movie_id);

    const title =
        formatMovieTitle(movie);

    const actionLabel = saved

        ? `Remove ${title} from favorites`

        : `Add ${title} to favorites`;

    button.classList.toggle(

        "is-active",

        saved
    );

    button.setAttribute(

        "aria-pressed",

        String(saved)
    );

    button.setAttribute(

        "aria-label",

        actionLabel
    );

    button.setAttribute(

        "title",

        actionLabel
    );

    replaceContent(

        button,

        createIcon(

            "heart",

            {

                size: 20,

                filled: saved,

            }
        )
    );
}

/* ============================================================
   FAVORITE BUTTON ACTION
   ============================================================ */

async function handleFavoriteClick(

    button,

    movie,

    {

        signal = null,

        onFavoriteChange = null,

    } = {}

) {

    if (
        signal?.aborted
        || button.disabled
    ) {

        return;
    }

    if (!isAuthenticated()) {

        navigate(

            ROUTES.LOGIN,

            {

                query: {

                    redirect:
                        buildMovieRoute(movie.movie_id)
                            .slice(1),

                },

            }
        );

        return;
    }

    const expectedToken =
        getSessionToken();

    const actionKey =
        `${expectedToken}:${movie.movie_id}`;

    if (pendingFavorites.has(actionKey)) {

        return;
    }

    pendingFavorites.add(actionKey);

    button.disabled = true;

    button.setAttribute(
        "aria-busy",
        "true"
    );

    try {

        const result = await toggleFavorite(

            movie.movie_id,

            {
                signal,
            }
        );

        if (
            signal?.aborted
            || getSessionToken() !== expectedToken
        ) {

            return;
        }

        updateFavoriteButton(

            button,

            movie
        );

        const title =
            formatMovieTitle(movie);

        showSuccess(

            result.isSaved

                ? `${title} has been added to your favorites.`

                : `${title} has been removed from your favorites.`,

            {

                title: result.isSaved

                    ? "Added to favorites"

                    : "Removed from favorites",

            }
        );

        if (
            typeof onFavoriteChange === "function"
        ) {

            await onFavoriteChange(

                result,

                movie
            );
        }

    } catch (error) {

        if (
            error?.name !== "AbortError"
            && !signal?.aborted
            && getSessionToken() === expectedToken
        ) {

            showError(
                getAPIErrorMessage(error)
            );
        }

    } finally {

        pendingFavorites.delete(actionKey);

        button.disabled = false;

        button.removeAttribute("aria-busy");

        if (
            button.isConnected
            && !signal?.aborted
        ) {

            updateFavoriteButton(

                button,

                movie
            );
        }
    }
}

/* ============================================================
   FAVORITE BUTTON CREATION
   ============================================================ */

function createFavoriteButton(

    movie,

    options

) {

    const button = createElement(

        "button",

        {

            className: "movie-favorite-btn",

            attributes: {

                type: "button",

                "data-movie-id": movie.movie_id,

            },

        }
    );

    updateFavoriteButton(

        button,

        movie
    );

    button.addEventListener(

        "click",

        event => {

            event.preventDefault();

            event.stopPropagation();

            void handleFavoriteClick(

                button,

                movie,

                options
            );
        }
    );

    return button;
}

/* ============================================================
   MOVIE CARD CREATION
   ============================================================ */

export function createMovieCard(

    movie,

    {

        showFavorite = true,

        showRecommendation = false,

        onFavoriteChange = null,

        signal = null,

    } = {}

) {

    const validatedMovie =
        validateMovie(movie);

    const title =
        formatMovieTitle(validatedMovie);

    const poster =
        createPosterContainer(validatedMovie);

    const link = createElement(

        "a",

        {

            className: "movie-card-link",

            attributes: {

                href: buildMovieRoute(

                    validatedMovie.movie_id
                ),

                "aria-label":
                    `View details for ${title}`,

            },

            children: [

                poster,

                createMovieInformation(

                    validatedMovie,

                    showRecommendation
                ),

            ],

        }
    );

    const favoriteButton = showFavorite

        ? createFavoriteButton(

            validatedMovie,

            {

                signal,

                onFavoriteChange,

            }
        )

        : null;

    // Keep the favorite button outside the anchor element.

    const card = createElement(

        "article",

        {

            className: "movie-card",

            attributes: {

                "data-movie-id":
                    validatedMovie.movie_id,

            },

            children: [

                link,

                favoriteButton,

            ],

        }
    );

    cardRegistry.set(

        card,

        {

            movie: validatedMovie,

            poster,

            favoriteButton,

            signal,

        }
    );

    return card;
}

/* ============================================================
   MOVIE CARD ARTWORK UPDATE
   ============================================================ */

export function updateMovieCardArtwork(

    card,

    movie

) {

    const entry = cardRegistry.get(card);

    if (!entry) {

        return false;
    }

    validateMovie(movie);

    if (
        movie.movie_id !== entry.movie.movie_id
        || entry.signal?.aborted
    ) {

        return false;
    }

    const image =
        entry.poster.querySelector("img");

    if (!image) {

        return false;
    }

    const artwork =
        getMovieArtwork(movie);

    if (!artwork.hasPoster) {

        return false;
    }

    const newImage =
        createMoviePoster(movie);

    image.replaceWith(newImage);

    entry.movie = {

        ...entry.movie,

        ...movie,

    };

    return true;
}

/* ============================================================
   OPTIONAL ARTWORK ENRICHMENT
   ============================================================ */

export async function loadMovieCardArtwork(
    card,
    {
        signal = null,
    } = {}
) {

    const entry = cardRegistry.get(card);

    if (!entry) {
        return false;
    }

    const effectiveSignal =
        signal ?? entry.signal;

    effectiveSignal?.throwIfAborted();

    const movie = entry.movie;

    if (
        entry.signal?.aborted
        || !card.isConnected
    ) {
        return false;
    }

    // Reuse cached artwork before making any API request.

    const existingArtwork = getMovieArtwork(movie);

    if (existingArtwork.hasPoster) {

        return updateMovieCardArtwork(
            card,
            movie
        );
    }

    if (
        movie.tmdb_id === null
        || movie.tmdb_id === undefined
    ) {
        return false;
    }

    const metadata = await getOptionalMovieMetadata(
        movie.movie_id,
        {
            signal: effectiveSignal,
        }
    );

    effectiveSignal?.throwIfAborted();

    if (
        entry.signal?.aborted
        || !card.isConnected
    ) {
        return false;
    }

    return updateMovieCardArtwork(
        card,
        {
            ...movie,
            ...metadata,
        }
    );
}

/* ============================================================
   FAVORITE STATE SYNCHRONIZATION
   ============================================================ */

export function refreshMovieCardFavorite(card) {

    const entry = cardRegistry.get(card);

    if (!entry?.favoriteButton) {

        return false;
    }

    updateFavoriteButton(

        entry.favoriteButton,

        entry.movie
    );

    return true;
}

export function refreshMovieCardFavorites(

    root = document

) {

    const cards =
        root.querySelectorAll(".movie-card");

    for (const card of cards) {

        refreshMovieCardFavorite(card);
    }
}

/* ============================================================
   MOVIE CARD COLLECTION
   ============================================================ */

export function createMovieCards(

    movies,

    options = {}

) {

    if (!Array.isArray(movies)) {

        throw new TypeError(
            "Movies must be an array."
        );
    }

    const movieIds = new Set();

    const cards = [];

    for (const movie of movies) {

        validateMovie(movie);

        if (movieIds.has(movie.movie_id)) {

            continue;
        }

        movieIds.add(movie.movie_id);

        cards.push(

            createMovieCard(

                movie,

                options
            )
        );
    }

    return cards;
}

/* ============================================================
   PUBLIC MOVIE CARD COMPONENT
   ============================================================ */

export const movieCard = Object.freeze({

    createMovieCard,

    createMovieCards,

    updateMovieCardArtwork,

    loadMovieCardArtwork,

    refreshMovieCardFavorite,

    refreshMovieCardFavorites,

});

export default movieCard;
