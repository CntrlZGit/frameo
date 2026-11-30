
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    API_ENDPOINTS,
    MOVIE_CONFIG,
    LIBRARY_CONFIG,
} from "../core/config.js";

import {
    apiGet,
    apiPut,
    apiDelete,
    APIError,
} from "../core/api.js";

import * as state from "../core/state.js";

/* ============================================================
   VALIDATION CONSTANTS
   ============================================================ */

const MAX_GENRES = 19;

const MAX_GENRE_LENGTH = 100;

const MIN_RELEASE_YEAR = 1800;

const MAX_RELEASE_YEAR = 2100;

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function isObject(value) {

    return (
        value !== null
        && typeof value === "object"
        && !Array.isArray(value)
    );
}

function validateMovieId(movieId) {

    if (
        !Number.isSafeInteger(movieId)
        || movieId < 1
    ) {
        throw new TypeError(
            "Movie ID must be a positive safe integer."
        );
    }

    return movieId;
}

function validateRating(
    rating,
    halfStar = true
) {

    if (
        typeof rating !== "number"
        || !Number.isFinite(rating)
        || rating < MOVIE_CONFIG.minimumRating
        || rating > MOVIE_CONFIG.maximumRating
    ) {
        throw new TypeError(
            "Rating must be between 0.5 and 5."
        );
    }

    if (
        halfStar
        && !Number.isInteger(rating * 2)
    ) {
        throw new TypeError(
            "Rating must use half-star increments."
        );
    }

    return rating;
}

function validateOptionalYear(year) {

    if (
        year === null
        || year === undefined
    ) {
        return null;
    }

    if (
        !Number.isInteger(year)
        || year < MIN_RELEASE_YEAR
        || year > MAX_RELEASE_YEAR
    ) {
        throw new TypeError(
            "Invalid release year."
        );
    }

    return year;
}

function normalizeGenres(genres) {

    if (
        !Array.isArray(genres)
        || genres.length > MAX_GENRES
    ) {
        throw new TypeError(
            "Invalid genre collection."
        );
    }

    const normalizedGenres = [];

    const seenGenres = new Set();

    for (const genre of genres) {

        if (typeof genre !== "string") {

            throw new TypeError(
                "Genre must be a string."
            );
        }

        const normalized = genre.trim();

        if (
            !normalized
            || [...normalized].length > MAX_GENRE_LENGTH
            || /[\p{C}\p{Zl}\p{Zp}]/u.test(normalized)
        ) {
            throw new TypeError(
                "Invalid genre name."
            );
        }

        const identifier =
            normalized.toLowerCase();

        if (seenGenres.has(identifier)) {

            throw new TypeError(
                "Duplicate genre."
            );
        }

        seenGenres.add(identifier);

        normalizedGenres.push(normalized);
    }

    return normalizedGenres;
}

/* ============================================================
   SESSION PROTECTION
   ============================================================ */

function requireSession() {

    const token =
        state.getSessionToken();

    const user =
        state.getCurrentUser();

    if (!token || !user) {

        throw new APIError(
            "Please sign in to continue.",
            {
                status: 401,
                code: "authentication_required",
            }
        );
    }

    return {
        token,
        userId: user.user_id,
    };
}

function ensureCurrentSession(
    session,
    signal = null
) {

    signal?.throwIfAborted();

    if (
        state.getSessionToken() !== session.token
        || state.getCurrentUser()?.user_id
            !== session.userId
    ) {
        throw new DOMException(
            "The user session has changed.",
            "AbortError"
        );
    }
}

/* ============================================================
   RESPONSE VALIDATION
   ============================================================ */

function invalidResponse(message) {

    return new APIError(
        message,
        {
            code: "invalid_response",
        }
    );
}

function validateMovieEntry(
    entry,
    userId,
    expectedMovieId = null
) {

    if (
        !isObject(entry)
        || entry.user_id !== userId
        || !Number.isSafeInteger(entry.movie_id)
        || entry.movie_id < 1
        || typeof entry.created_at !== "string"
        || (
            expectedMovieId !== null
            && entry.movie_id !== expectedMovieId
        )
    ) {
        throw invalidResponse(
            "The server returned an invalid library entry."
        );
    }

    return entry;
}

function validateRatingEntry(
    entry,
    userId,
    expectedMovieId = null
) {

    validateMovieEntry(
        entry,
        userId,
        expectedMovieId
    );

    if (
        typeof entry.updated_at !== "string"
    ) {
        throw invalidResponse(
            "The server returned an invalid rating entry."
        );
    }

    try {

        validateRating(entry.rating);

    } catch {

        throw invalidResponse(
            "The server returned an invalid movie rating."
        );
    }

    return entry;
}

function validateCollectionResponse(
    response,
    validator,
    maximumSize
) {

    if (
        !isObject(response)
        || !Array.isArray(response.items)
        || !Number.isInteger(response.count)
        || response.count !== response.items.length
        || response.count > maximumSize
    ) {
        throw invalidResponse(
            "The server returned an invalid user collection."
        );
    }

    const movieIds = new Set();

    for (const item of response.items) {

        validator(item);

        if (movieIds.has(item.movie_id)) {

            throw invalidResponse(
                "The server returned duplicate library entries."
            );
        }

        movieIds.add(item.movie_id);
    }

    return response;
}

function validateOperationResponse(response) {

    if (
        !isObject(response)
        || response.success !== true
        || typeof response.message !== "string"
    ) {
        throw invalidResponse(
            "The server returned an invalid operation response."
        );
    }

    return response;
}

/* ============================================================
   PREFERENCES VALIDATION
   ============================================================ */

export function buildPreferences({

    favoriteGenres = [],

    excludedGenres = [],

    yearFrom = null,

    yearTo = null,

    minRating = null,

} = {}) {

    const favorites =
        normalizeGenres(favoriteGenres);

    const excluded =
        normalizeGenres(excludedGenres);

    const excludedIdentifiers = new Set(
        excluded.map(
            genre => genre.toLowerCase()
        )
    );

    for (const genre of favorites) {

        if (
            excludedIdentifiers.has(
                genre.toLowerCase()
            )
        ) {
            throw new TypeError(
                "A genre cannot be both preferred and excluded."
            );
        }
    }

    const validatedYearFrom =
        validateOptionalYear(yearFrom);

    const validatedYearTo =
        validateOptionalYear(yearTo);

    if (
        validatedYearFrom !== null
        && validatedYearTo !== null
        && validatedYearFrom > validatedYearTo
    ) {
        throw new TypeError(
            "The starting year cannot exceed the ending year."
        );
    }

    const validatedMinimumRating =
        minRating === null
        || minRating === undefined

            ? null

            : validateRating(
                minRating,
                false
            );

    return {

        favorite_genres: favorites,

        excluded_genres: excluded,

        year_from: validatedYearFrom,

        year_to: validatedYearTo,

        min_rating: validatedMinimumRating,

    };
}

function validatePreferencesResponse(response) {

    if (
        !isObject(response)
        || !Array.isArray(response.favorite_genres)
        || !Array.isArray(response.excluded_genres)
        || !Object.hasOwn(response, "year_from")
        || !Object.hasOwn(response, "year_to")
        || !Object.hasOwn(response, "min_rating")
    ) {
        throw invalidResponse(
            "The server returned invalid user preferences."
        );
    }

    try {

        return buildPreferences({

            favoriteGenres:
                response.favorite_genres,

            excludedGenres:
                response.excluded_genres,

            yearFrom:
                response.year_from,

            yearTo:
                response.year_to,

            minRating:
                response.min_rating,

        });

    } catch {

        throw invalidResponse(
            "The server returned invalid user preferences."
        );
    }
}

/* ============================================================
   USER PREFERENCES
   ============================================================ */

export async function getPreferences({

    signal = null,

    synchronize = true,

} = {}) {

    const session = requireSession();

    const response = await apiGet(

        API_ENDPOINTS.USER_PREFERENCES,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const preferences =
        validatePreferencesResponse(response);

    if (synchronize) {

        state.setPreferences(preferences);
    }

    return preferences;
}

export async function updatePreferences({

    favoriteGenres = [],

    excludedGenres = [],

    yearFrom = null,

    yearTo = null,

    minRating = null,

    signal = null,

} = {}) {

    const session = requireSession();

    const preferences = buildPreferences({

        favoriteGenres,

        excludedGenres,

        yearFrom,

        yearTo,

        minRating,

    });

    const response = await apiPut(

        API_ENDPOINTS.USER_PREFERENCES,

        preferences,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const result =
        validatePreferencesResponse(response);

    state.setPreferences(result);

    return result;
}

export function resetPreferences({

    signal = null,

} = {}) {

    return updatePreferences({
        signal,
    });
}

/* ============================================================
   PERSONAL RATINGS
   ============================================================ */

export async function getRatings({

    signal = null,

    synchronize = true,

} = {}) {

    const session = requireSession();

    const response = await apiGet(

        API_ENDPOINTS.USER_RATINGS,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const collection =
        validateCollectionResponse(

            response,

            entry => validateRatingEntry(
                entry,
                session.userId
            ),

            LIBRARY_CONFIG.maximumRatings
        );

    if (synchronize) {

        state.setRatings(collection.items);
    }

    return collection;
}

export async function getMovieRating(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    try {

        const response = await apiGet(

            API_ENDPOINTS.USER_MOVIE_RATING,

            {

                params: {
                    movieId: validatedMovieId,
                },

                authenticated: true,

                signal,

            }
        );

        ensureCurrentSession(
            session,
            signal
        );

        const rating = validateRatingEntry(

            response,

            session.userId,

            validatedMovieId
        );

        state.setMovieRating(rating);

        return rating;

    } catch (error) {

        if (
            error instanceof APIError
            && error.status === 404
            && error.code === "user_rating_not_found"
        ) {

            ensureCurrentSession(
                session,
                signal
            );

            state.removeMovieRating(
                validatedMovieId
            );

            return null;
        }

        throw error;
    }
}

export async function setMovieRating(

    movieId,

    rating,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const validatedRating =
        validateRating(rating);

    const response = await apiPut(

        API_ENDPOINTS.USER_MOVIE_RATING,

        {
            rating: validatedRating,
        },

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const result = validateRatingEntry(

        response,

        session.userId,

        validatedMovieId
    );

    state.setMovieRating(result);

    return result;
}

export async function deleteMovieRating(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const response = await apiDelete(

        API_ENDPOINTS.USER_MOVIE_RATING,

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const result =
        validateOperationResponse(response);

    state.removeMovieRating(
        validatedMovieId
    );

    return result;
}

/* ============================================================
   FAVORITE MOVIES
   ============================================================ */

export async function getFavorites({

    signal = null,

    synchronize = true,

} = {}) {

    const session = requireSession();

    const response = await apiGet(

        API_ENDPOINTS.USER_FAVORITES,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const collection =
        validateCollectionResponse(

            response,

            entry => validateMovieEntry(
                entry,
                session.userId
            ),

            LIBRARY_CONFIG.maximumFavorites
        );

    if (synchronize) {

        state.setFavorites(collection.items);
    }

    return collection;
}

export async function addFavorite(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const response = await apiPut(

        API_ENDPOINTS.USER_FAVORITE_MOVIE,

        undefined,

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const entry = validateMovieEntry(

        response,

        session.userId,

        validatedMovieId
    );

    state.addFavorite(entry);

    return entry;
}

export async function removeFavorite(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const response = await apiDelete(

        API_ENDPOINTS.USER_FAVORITE_MOVIE,

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const result =
        validateOperationResponse(response);

    state.removeFavorite(
        validatedMovieId
    );

    return result;
}

/* ============================================================
   WATCHLIST MOVIES
   ============================================================ */

export async function getWatchlist({

    signal = null,

    synchronize = true,

} = {}) {

    const session = requireSession();

    const response = await apiGet(

        API_ENDPOINTS.USER_WATCHLIST,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const collection =
        validateCollectionResponse(

            response,

            entry => validateMovieEntry(
                entry,
                session.userId
            ),

            LIBRARY_CONFIG.maximumWatchlistMovies
        );

    if (synchronize) {

        state.setWatchlist(collection.items);
    }

    return collection;
}

export async function addWatchlistMovie(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const response = await apiPut(

        API_ENDPOINTS.USER_WATCHLIST_MOVIE,

        undefined,

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const entry = validateMovieEntry(

        response,

        session.userId,

        validatedMovieId
    );

    state.addWatchlistMovie(entry);

    return entry;
}

export async function removeWatchlistMovie(

    movieId,

    {
        signal = null,
    } = {}
) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const response = await apiDelete(

        API_ENDPOINTS.USER_WATCHLIST_MOVIE,

        {

            params: {
                movieId: validatedMovieId,
            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        session,
        signal
    );

    const result =
        validateOperationResponse(response);

    state.removeWatchlistMovie(
        validatedMovieId
    );

    return result;
}

/* ============================================================
   COMPLETE LIBRARY SYNCHRONIZATION
   ============================================================ */

export async function loadUserLibrary({

    signal = null,

} = {}) {

    const session = requireSession();

    // Request independent collections without updating
    // the global state until all requests succeed.

    const [

        favorites,

        watchlist,

        ratings,

        preferences,

    ] = await Promise.all([

        getFavorites({

            signal,

            synchronize: false,

        }),

        getWatchlist({

            signal,

            synchronize: false,

        }),

        getRatings({

            signal,

            synchronize: false,

        }),

        getPreferences({

            signal,

            synchronize: false,

        }),

    ]);

    ensureCurrentSession(
        session,
        signal
    );

    const library = {

        favorites: favorites.items,

        watchlist: watchlist.items,

        ratings: ratings.items,

        preferences,

    };

    state.setLibrary(library);

    return state.getLibrary();
}

export async function ensureLibraryLoaded({

    signal = null,

} = {}) {

    const session = requireSession();

    ensureCurrentSession(
        session,
        signal
    );

    const library =
        state.getLibrary();

    if (library.isLoaded) {

        return library;
    }

    return loadUserLibrary({
        signal,
    });
}

/* ============================================================
   FAVORITE AND WATCHLIST TOGGLES
   ============================================================ */

const pendingActions = new Set();

async function executeCollectionToggle({

    collection,

    movieId,

    checkMembership,

    add,

    remove,

    signal,

}) {

    const session = requireSession();

    const validatedMovieId =
        validateMovieId(movieId);

    const actionKey =
        `${session.token}:${collection}:${validatedMovieId}`;

    if (pendingActions.has(actionKey)) {

        throw new APIError(
            "This action is already in progress.",
            {
                code: "action_in_progress",
            }
        );
    }

    pendingActions.add(actionKey);

    try {

        await ensureLibraryLoaded({
            signal,
        });

        ensureCurrentSession(
            session,
            signal
        );

        const exists = checkMembership(
            validatedMovieId
        );

        if (exists) {

            await remove(
                validatedMovieId,
                { signal }
            );

        } else {

            await add(
                validatedMovieId,
                { signal }
            );
        }

        ensureCurrentSession(
            session,
            signal
        );

        return {

            movieId: validatedMovieId,

            isSaved: !exists,

        };

    } finally {

        pendingActions.delete(actionKey);
    }
}

export function toggleFavorite(

    movieId,

    {
        signal = null,
    } = {}
) {

    return executeCollectionToggle({

        collection: "favorites",

        movieId,

        checkMembership:
            state.isFavorite,

        add:
            addFavorite,

        remove:
            removeFavorite,

        signal,

    });
}

export function toggleWatchlistMovie(

    movieId,

    {
        signal = null,
    } = {}
) {

    return executeCollectionToggle({

        collection: "watchlist",

        movieId,

        checkMembership:
            state.isInWatchlist,

        add:
            addWatchlistMovie,

        remove:
            removeWatchlistMovie,

        signal,

    });
}

/* ============================================================
   USER LIBRARY STATISTICS
   ============================================================ */

export function getLibraryStatistics() {

    const library =
        state.getLibrary();

    const ratingCount =
        library.ratings.length;

    const ratingSum =
        library.ratings.reduce(

            (total, entry) =>
                total + entry.rating,

            0
        );

    const averageRating =
        ratingCount > 0

            ? Number(
                (ratingSum / ratingCount)
                    .toFixed(2)
            )

            : null;

    return {

        favorites:
            library.favorites.length,

        watchlist:
            library.watchlist.length,

        ratings:
            ratingCount,

        averageRating,

        isLoaded:
            library.isLoaded,

    };
}

/* ============================================================
   PUBLIC USER SERVICE
   ============================================================ */

export const userService = Object.freeze({

    buildPreferences,

    getPreferences,

    updatePreferences,

    resetPreferences,

    getRatings,

    getMovieRating,

    setMovieRating,

    deleteMovieRating,

    getFavorites,

    addFavorite,

    removeFavorite,

    toggleFavorite,

    getWatchlist,

    addWatchlistMovie,

    removeWatchlistMovie,

    toggleWatchlistMovie,

    loadUserLibrary,

    ensureLibraryLoaded,

    getLibraryStatistics,

});

export default userService;
