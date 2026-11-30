
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    IMAGE_CONFIG,
    MOVIE_CONFIG,
} from "../core/config.js";

import {
    isAuthenticated,
    isInWatchlist,
    getSessionToken,
    subscribe,
} from "../core/state.js";

import {
    buildMovieRoute,
    navigate,
} from "../core/router.js";

import {
    getAPIErrorMessage,
} from "../core/api.js";

import {
    toggleWatchlistMovie,
} from "../services/userService.js";

import {
    getMovieArtwork,
    getMovieOverview,
    getMovieRuntime,
    getOptionalMovieMetadata,
} from "../services/tmdbService.js";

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
    formatRuntime,
} from "../utils/formatters.js";

import {
    showSuccess,
    showError,
} from "./toast.js";

/* ============================================================
   HERO CONFIGURATION
   ============================================================ */

const MAX_FEATURED_MOVIES =
    MOVIE_CONFIG.featuredMoviesLimit;

const DEFAULT_DESCRIPTION =
    "Discover this movie and explore its ratings, "
    + "cinematic details and related recommendations.";

/* ============================================================
   COMPONENT STATE
   ============================================================ */

const heroRegistry = new WeakMap();

const activeHeroes = new Set();

/* ============================================================
   MOVIE VALIDATION
   ============================================================ */

function normalizeMovies(movies) {

    if (!Array.isArray(movies)) {

        throw new TypeError(
            "Featured movies must be an array."
        );
    }

    const identifiers = new Set();

    const result = [];

    for (const movie of movies) {

        if (
            !movie
            || typeof movie !== "object"
            || !Number.isSafeInteger(movie.movie_id)
            || movie.movie_id < 1
            || typeof movie.title !== "string"
        ) {

            throw new TypeError(
                "Invalid featured movie."
            );
        }

        if (identifiers.has(movie.movie_id)) {

            continue;
        }

        identifiers.add(movie.movie_id);

        result.push(movie);

        if (result.length >= MAX_FEATURED_MOVIES) {

            break;
        }
    }

    return result;
}

/* ============================================================
   HERO BACKDROP
   ============================================================ */

function createHeroBackdrop(movie) {

    const artwork = getMovieArtwork(movie);

    return createElement(

        "div",

        {

            className: "hero-backdrop",

            attributes: {

                "aria-hidden": "true",

            },

            children: [

                createImage({

                    src: artwork.backdropUrl,

                    fallback:
                        IMAGE_CONFIG.backdropPlaceholderPath,

                    alt: "",

                    className: "hero-backdrop-image",

                    lazy: false,

                }),

            ],

        }
    );
}

/* ============================================================
   HERO LABEL
   ============================================================ */

function createHeroLabel() {

    return createElement(

        "span",

        {

            className: "hero-label",

            children: [

                createIcon(

                    "sparkles",

                    {
                        size: 18,
                    }
                ),

                createElement(

                    "span",

                    {
                        text: "Featured discovery",
                    }
                ),

            ],

        }
    );
}

/* ============================================================
   HERO RATING
   ============================================================ */

function createHeroRating(movie) {

    const rating = formatRating(

        movie.average_rating,

        {

            includeScale: true,

            fallback: "",

        }
    );

    if (!rating) {

        return null;
    }

    return createElement(

        "span",

        {

            className: "hero-rating",

            attributes: {

                "aria-label":
                    `Audience rating: ${rating}`,

            },

            children: [

                createIcon(

                    "star",

                    {

                        size: 20,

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
   HERO METADATA
   ============================================================ */

function createHeroMetadata(movie) {

    const year = formatReleaseYear(

        movie.release_year,

        ""
    );

    const genres = formatGenres(

        movie.genres,

        {

            limit: 3,

            fallback: "",

        }
    );

    const runtime = formatRuntime(

        getMovieRuntime(movie),

        ""
    );

    return createElement(

        "div",

        {

            className: "hero-metadata",

            children: [

                createHeroRating(movie),

                year

                    ? createElement(

                        "span",

                        {
                            text: year,
                        }
                    )

                    : null,

                genres

                    ? createElement(

                        "span",

                        {
                            text: genres,
                        }
                    )

                    : null,

                runtime

                    ? createElement(

                        "span",

                        {
                            text: runtime,
                        }
                    )

                    : null,

            ],

        }
    );
}

/* ============================================================
   MOVIE DETAILS ACTION
   ============================================================ */

function createDetailsAction(movie) {

    return createElement(

        "a",

        {

            className: "btn btn-primary btn-lg",

            attributes: {

                href: buildMovieRoute(
                    movie.movie_id
                ),

            },

            children: [

                createIcon(

                    "film",

                    {
                        size: 20,
                    }
                ),

                createElement(

                    "span",

                    {
                        text: "Movie details",
                    }
                ),

            ],

        }
    );
}

/* ============================================================
   WATCHLIST BUTTON STATE
   ============================================================ */

function updateWatchlistButton(
    button,
    movie
) {

    const saved =

        isAuthenticated()

        && isInWatchlist(movie.movie_id);

    const title =
        formatMovieTitle(movie);

    button.setAttribute(

        "aria-pressed",

        String(saved)
    );

    button.setAttribute(

        "aria-label",

        saved

            ? `Remove ${title} from watchlist`

            : `Add ${title} to watchlist`
    );

    button.classList.toggle(

        "is-active",

        saved
    );

    replaceContent(

        button,

        createIcon(

            saved ? "check" : "plus",

            {
                size: 20,
            }
        ),

        createElement(

            "span",

            {

                text: saved

                    ? "In watchlist"

                    : "Watchlist",

            }
        )
    );
}

/* ============================================================
   WATCHLIST ACTION
   ============================================================ */

async function handleWatchlistAction(

    entry,

    movie,

    button

) {

    const signal =
        entry.controller.signal;

    if (
        signal.aborted
        || entry.pendingWatchlist.has(movie.movie_id)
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

    entry.pendingWatchlist.add(movie.movie_id);

    button.disabled = true;

    button.setAttribute(
        "aria-busy",
        "true"
    );

    try {

        const result =
            await toggleWatchlistMovie(

                movie.movie_id,

                {
                    signal,
                }
            );

        if (
            signal.aborted
            || getSessionToken() !== expectedToken
        ) {

            return;
        }

        const title =
            formatMovieTitle(movie);

        showSuccess(

            result.isSaved

                ? `${title} has been added to your watchlist.`

                : `${title} has been removed from your watchlist.`

        );

    } catch (error) {

        if (
            error?.name !== "AbortError"
            && !signal.aborted
            && getSessionToken() === expectedToken
        ) {

            showError(
                getAPIErrorMessage(error)
            );
        }

    } finally {

        entry.pendingWatchlist.delete(
            movie.movie_id
        );

        if (!signal.aborted) {

            refreshHeroWatchlist(entry);
        }
    }
}

/* ============================================================
   WATCHLIST BUTTON
   ============================================================ */

function createWatchlistAction(
    entry,
    movie
) {

    const button = createElement(

        "button",

        {

            className: "btn btn-secondary btn-lg",

            attributes: {

                type: "button",

                "data-hero-watchlist": movie.movie_id,

            },

        }
    );

    updateWatchlistButton(

        button,

        movie
    );

    button.disabled =
        entry.pendingWatchlist.has(movie.movie_id);

    if (button.disabled) {

        button.setAttribute(
            "aria-busy",
            "true"
        );
    }

    button.addEventListener(

        "click",

        () => {

            void handleWatchlistAction(

                entry,

                movie,

                button
            );
        }
    );

    return button;
}

/* ============================================================
   HERO CONTENT
   ============================================================ */

function createHeroContent(
    entry,
    movie
) {

    return createElement(

        "div",

        {

            className: "hero-content",

            children: [

                createHeroLabel(),

                createElement(

                    "h2",

                    {

                        className: "hero-title",

                        text: formatMovieTitle(movie),

                    }
                ),

                createHeroMetadata(movie),

                createElement(

                    "p",

                    {

                        className: "hero-description",

                        text:
                            getMovieOverview(movie)
                            ?? DEFAULT_DESCRIPTION,

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "hero-actions",

                        children: [

                            createDetailsAction(movie),

                            createWatchlistAction(

                                entry,

                                movie
                            ),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   HERO NAVIGATION BUTTONS
   ============================================================ */

function createHeroControl(
    entry,
    direction
) {

    const previous =
        direction === "previous";

    const label = previous

        ? "Previous featured movie"

        : "Next featured movie";

    const button = createElement(

        "button",

        {

            className: "hero-control-btn",

            attributes: {

                type: "button",

                title: label,

                "aria-label": label,

            },

            children: [

                createIcon(

                    previous

                        ? "chevronLeft"

                        : "chevronRight",

                    {
                        size: 22,
                    }
                ),

            ],

        }
    );

    button.addEventListener(

        "click",

        () => {

            changeHeroSlide(

                entry.element,

                entry.index + (previous ? -1 : 1)
            );
        }
    );

    return button;
}

/* ============================================================
   SLIDE INDICATORS
   ============================================================ */

function createHeroIndicators(entry) {

    const indicators =
        entry.movies.map(

            (movie, index) => {

                const active =
                    index === entry.index;

                const label =
                    `Show ${formatMovieTitle(movie)}`;

                const button = createElement(

                    "button",

                    {

                        className:
                            "hero-indicator"
                            + (active ? " is-active" : ""),

                        attributes: {

                            type: "button",

                            title: label,

                            "aria-label": label,

                            "aria-current":
                                active ? "true" : null,

                        },

                    }
                );

                button.addEventListener(

                    "click",

                    () => changeHeroSlide(

                        entry.element,

                        index
                    )
                );

                return button;
            }
        );

    return createElement(

        "div",

        {

            className: "hero-indicators",

            attributes: {

                role: "group",

                "aria-label": "Select featured movie",

            },

            children: indicators,

        }
    );
}

/* ============================================================
   HERO CONTROLS
   ============================================================ */

function createHeroControls(entry) {

    if (entry.movies.length < 2) {

        return null;
    }

    return createElement(

        "div",

        {

            className: "hero-controls",

            children: [

                createHeroControl(
                    entry,
                    "previous"
                ),

                createHeroIndicators(entry),

                createHeroControl(
                    entry,
                    "next"
                ),

            ],

        }
    );
}

/* ============================================================
   HERO SLIDE RENDERING
   ============================================================ */

function renderHero(entry) {

    if (entry.controller.signal.aborted) {

        return;
    }

    const movie =
        entry.movies[entry.index];

    replaceContent(

        entry.backdropContainer,

        createHeroBackdrop(movie)
    );

    replaceContent(

        entry.contentContainer,

        createHeroContent(entry, movie)
    );

    entry.element.setAttribute(

        "aria-label",

        `Featured movie ${entry.index + 1} `
        + `of ${entry.movies.length}: `
        + formatMovieTitle(movie)
    );

    const indicators =
        entry.element.querySelectorAll(
            ".hero-indicator"
        );

    indicators.forEach(

        (indicator, index) => {

            const active =
                index === entry.index;

            indicator.classList.toggle(

                "is-active",

                active
            );

            if (active) {

                indicator.setAttribute(
                    "aria-current",
                    "true"
                );

            } else {

                indicator.removeAttribute(
                    "aria-current"
                );
            }
        }
    );
}

/* ============================================================
   PROGRESSIVE HERO ENRICHMENT
   ============================================================ */

async function enrichCurrentSlide(entry) {

    const signal =
        entry.controller.signal;

    const movie =
        entry.movies[entry.index];

    const movieId =
        movie.movie_id;

    if (
        signal.aborted
        || !entry.element.isConnected
        || movie.tmdb_id === null
        || movie.tmdb_id === undefined
        || movie.tmdb_metadata_available === true
        || entry.attemptedMovies.has(movieId)
    ) {

        return;
    }

    entry.attemptedMovies.add(movieId);

    try {

        const metadata =
            await getOptionalMovieMetadata(

                movieId,

                {
                    signal,
                }
            );

        if (signal.aborted) {

            return;
        }

        const index = entry.movies.findIndex(

            item => item.movie_id === movieId
        );

        if (index === -1) {

            return;
        }

        const enrichedMovie = {

            ...entry.movies[index],

            ...metadata,

        };

        entry.movies[index] = enrichedMovie;

        // Never overwrite a different active slide.

        if (
            entry.index !== index
            || !entry.element.isConnected
            || !metadata.tmdb_metadata_available
        ) {

            return;
        }

        const artwork =
            getMovieArtwork(enrichedMovie);

        if (artwork.hasBackdrop) {

            replaceContent(

                entry.backdropContainer,

                createHeroBackdrop(enrichedMovie)
            );
        }

        const description =
            entry.contentContainer.querySelector(
                ".hero-description"
            );

        if (description) {

            description.textContent =

                getMovieOverview(enrichedMovie)
                ?? DEFAULT_DESCRIPTION;
        }

        const metadataElement =
            entry.contentContainer.querySelector(
                ".hero-metadata"
            );

        metadataElement?.replaceWith(

            createHeroMetadata(enrichedMovie)
        );

    } catch {

        // Keep the original catalog information
        // and local backdrop when enrichment fails.
    }
}

/* ============================================================
   SLIDE NAVIGATION
   ============================================================ */

export function changeHeroSlide(
    hero,
    index
) {

    const entry =
        heroRegistry.get(hero);

    if (
        !entry
        || entry.controller.signal.aborted
        || !Number.isInteger(index)
    ) {

        return false;
    }

    const count =
        entry.movies.length;

    const nextIndex =

        ((index % count) + count) % count;

    if (nextIndex === entry.index) {

        return false;
    }

    entry.index = nextIndex;

    renderHero(entry);

    void enrichCurrentSlide(entry);

    return true;
}

export function nextHeroSlide(hero) {

    const entry =
        heroRegistry.get(hero);

    return entry

        ? changeHeroSlide(
            hero,
            entry.index + 1
        )

        : false;
}

export function previousHeroSlide(hero) {

    const entry =
        heroRegistry.get(hero);

    return entry

        ? changeHeroSlide(
            hero,
            entry.index - 1
        )

        : false;
}

/* ============================================================
   WATCHLIST SYNCHRONIZATION
   ============================================================ */

function refreshHeroWatchlist(entry) {

    const movie =
        entry.movies[entry.index];

    const button =
        entry.element.querySelector(
            "[data-hero-watchlist]"
        );

    if (!button) {

        return;
    }

    updateWatchlistButton(

        button,

        movie
    );

    const pending =
        entry.pendingWatchlist.has(movie.movie_id);

    button.disabled = pending;

    if (pending) {

        button.setAttribute(
            "aria-busy",
            "true"
        );

    } else {

        button.removeAttribute("aria-busy");
    }
}

/* ============================================================
   HERO COMPONENT CREATION
   ============================================================ */

export function createHero(

    movies,

    {

        signal = null,

    } = {}

) {

    const featuredMovies =
        normalizeMovies(movies);

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {

        throw new TypeError(
            "Invalid hero cancellation signal."
        );
    }

    signal?.throwIfAborted();

    if (!featuredMovies.length) {

        return null;
    }

    const controller =
        new AbortController();

    const backdropContainer =
        createElement("div");

    const contentContainer =
        createElement("div");

    const hero = createElement(

        "section",

        {

            className: "featured-hero",

            attributes: {

                "aria-roledescription": "carousel",

                "aria-label": "Featured movies",

            },

            children: [

                backdropContainer,

                contentContainer,

            ],

        }
    );

    // Preserve the existing hero layout and CSS.

    backdropContainer.style.display = "contents";

    contentContainer.style.display = "contents";

    const entry = {

        element: hero,

        movies: featuredMovies,

        index: 0,

        controller,

        externalSignal: signal,

        backdropContainer,

        contentContainer,

        attemptedMovies: new Set(),

        pendingWatchlist: new Set(),

        unsubscribeState: null,

        abortHandler: null,

        activated: false,

    };

    entry.abortHandler = () => {

        destroyHero(hero);
    };

    heroRegistry.set(hero, entry);

    activeHeroes.add(hero);

    const controls =
        createHeroControls(entry);

    if (controls) {

        hero.appendChild(controls);
    }

    renderHero(entry);

    signal?.addEventListener(

        "abort",

        entry.abortHandler,

        {
            once: true,
        }
    );

    return hero;
}

/* ============================================================
   HERO ACTIVATION
   ============================================================ */

export function activateHero(hero) {

    const entry =
        heroRegistry.get(hero);

    if (
        !entry
        || !hero.isConnected
        || entry.controller.signal.aborted
    ) {

        return false;
    }

    if (entry.activated) {

        return true;
    }

    entry.activated = true;

    entry.unsubscribeState = subscribe(

        (snapshot, section) => {

            if (
                section === "auth"
                || section === "library"
            ) {

                refreshHeroWatchlist(entry);
            }
        }
    );

    refreshHeroWatchlist(entry);

    void enrichCurrentSlide(entry);

    return true;
}

/* ============================================================
   HERO CLEANUP
   ============================================================ */

export function destroyHero(hero) {

    const entry =
        heroRegistry.get(hero);

    if (!entry) {

        return false;
    }

    heroRegistry.delete(hero);

    activeHeroes.delete(hero);

    entry.externalSignal?.removeEventListener(

        "abort",

        entry.abortHandler
    );

    entry.unsubscribeState?.();

    entry.controller.abort();

    return true;
}

export function destroyHeroes(root = null) {

    for (const hero of [...activeHeroes]) {

        if (
            root === null
            || root === hero
            || root.contains(hero)
            || !hero.isConnected
        ) {

            destroyHero(hero);
        }
    }
}

/* ============================================================
   PUBLIC HERO COMPONENT
   ============================================================ */

export const hero = Object.freeze({

    createHero,

    activateHero,

    changeHeroSlide,

    nextHeroSlide,

    previousHeroSlide,

    destroyHero,

    destroyHeroes,

});

export default hero;
