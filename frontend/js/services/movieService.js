
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    API_ENDPOINTS,
    API_CONFIG,
    MOVIE_CONFIG,
    SEARCH_CONFIG,
} from "../core/config.js";

import {
    apiGet,
    APIError,
} from "../core/api.js";

/* ============================================================
   VALIDATION CONSTANTS
   ============================================================ */

const MIN_RELEASE_YEAR = 1800;

const MAX_RELEASE_YEAR = 2100;

const SORT_OPTIONS = new Set([
    "title",
    "year",
    "rating",
    "popularity",
]);

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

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

function validateLimit(limit) {

    if (
        !Number.isInteger(limit)
        || limit < 1
        || limit > API_CONFIG.maxPageSize
    ) {
        throw new TypeError(
            `Limit must be between 1 and ${API_CONFIG.maxPageSize}.`
        );
    }

    return limit;
}

function validateOffset(offset) {

    if (
        !Number.isInteger(offset)
        || offset < 0
        || offset > API_CONFIG.maxOffset
    ) {
        throw new TypeError(
            "Invalid pagination offset."
        );
    }

    return offset;
}

function validateMinimumVotes(minVotes) {

    if (
        !Number.isSafeInteger(minVotes)
        || minVotes < 0
    ) {
        throw new TypeError(
            "Minimum votes must be a non-negative integer."
        );
    }

    return minVotes;
}

function normalizeOptionalString(
    value,
    name,
    maxLength
) {

    if (
        value === null
        || value === undefined
    ) {
        return undefined;
    }

    if (typeof value !== "string") {

        throw new TypeError(
            `${name} must be a string.`
        );
    }

    const normalized = value.trim();

    if (normalized.length > maxLength) {

        throw new TypeError(
            `${name} exceeds the maximum allowed length.`
        );
    }

    return normalized || undefined;
}

function validateYear(year) {

    if (
        year === null
        || year === undefined
    ) {
        return undefined;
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

function validateMinimumRating(rating) {

    if (
        rating === null
        || rating === undefined
    ) {
        return undefined;
    }

    if (
        typeof rating !== "number"
        || !Number.isFinite(rating)
        || rating < MOVIE_CONFIG.minimumRating
        || rating > MOVIE_CONFIG.maximumRating
    ) {
        throw new TypeError(
            "Minimum rating must be between 0.5 and 5."
        );
    }

    return rating;
}

function validateSortOption(sortBy) {

    if (!SORT_OPTIONS.has(sortBy)) {

        throw new TypeError(
            "Invalid movie sorting option."
        );
    }

    return sortBy;
}

/* ============================================================
   RESPONSE VALIDATION
   ============================================================ */

function isObject(value) {

    return (
        value !== null
        && typeof value === "object"
        && !Array.isArray(value)
    );
}

function invalidResponse(message) {

    return new APIError(
        message,
        {
            code: "invalid_response",
        }
    );
}

function validateMovieResponse(movie) {

    if (
        !isObject(movie)
        || !Number.isSafeInteger(movie.movie_id)
        || movie.movie_id < 1
        || typeof movie.title !== "string"
        || !Array.isArray(movie.genres)
        || !movie.genres.every(
            genre => typeof genre === "string"
        )
    ) {
        throw invalidResponse(
            "The server returned invalid movie information."
        );
    }

    return movie;
}

function validateMoviePage(response) {

    if (
        !isObject(response)
        || !Array.isArray(response.items)
        || !isObject(response.pagination)
    ) {
        throw invalidResponse(
            "The server returned an invalid movie collection."
        );
    }

    const {
        limit,
        offset,
        returned_count: returnedCount,
        has_more: hasMore,
    } = response.pagination;

    if (
        !Number.isInteger(limit)
        || limit < 1
        || limit > API_CONFIG.maxPageSize
        || !Number.isInteger(offset)
        || offset < 0
        || offset > API_CONFIG.maxOffset
        || !Number.isInteger(returnedCount)
        || returnedCount !== response.items.length
        || returnedCount > limit
        || typeof hasMore !== "boolean"
    ) {
        throw invalidResponse(
            "The server returned invalid pagination information."
        );
    }

    response.items.forEach(
        validateMovieResponse
    );

    return response;
}

function validateCollectionResponse(response) {

    if (
        !isObject(response)
        || !Array.isArray(response.items)
        || !Number.isInteger(response.count)
        || response.count !== response.items.length
    ) {
        throw invalidResponse(
            "The server returned an invalid collection."
        );
    }

    return response;
}

/* ============================================================
   MOVIE SEARCH
   ============================================================ */

export async function searchMovies({

    title = undefined,

    genre = undefined,

    yearFrom = undefined,

    yearTo = undefined,

    minRating = undefined,

    minVotes = 0,

    sortBy = "title",

    limit = MOVIE_CONFIG.catalogPageSize,

    offset = 0,

    signal = null,

} = {}) {

    const normalizedTitle =
        normalizeOptionalString(
            title,
            "Movie title",
            SEARCH_CONFIG.maximumQueryLength
        );

    const normalizedGenre =
        normalizeOptionalString(
            genre,
            "Genre",
            100
        );

    const validatedYearFrom =
        validateYear(yearFrom);

    const validatedYearTo =
        validateYear(yearTo);

    if (
        validatedYearFrom !== undefined
        && validatedYearTo !== undefined
        && validatedYearFrom > validatedYearTo
    ) {
        throw new TypeError(
            "The starting year cannot exceed the ending year."
        );
    }

    const response = await apiGet(

        API_ENDPOINTS.MOVIES,

        {
            query: {

                title: normalizedTitle,

                genre: normalizedGenre,

                year_from: validatedYearFrom,

                year_to: validatedYearTo,

                min_rating:
                    validateMinimumRating(minRating),

                min_votes:
                    validateMinimumVotes(minVotes),

                sort_by:
                    validateSortOption(sortBy),

                limit:
                    validateLimit(limit),

                offset:
                    validateOffset(offset),

            },

            signal,
        }
    );

    return validateMoviePage(response);
}

/* ============================================================
   POPULAR MOVIES
   ============================================================ */

export async function getPopularMovies({

    genre = undefined,

    limit = MOVIE_CONFIG.homeCollectionSize,

    offset = 0,

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.POPULAR_MOVIES,

        {
            query: {

                genre:
                    normalizeOptionalString(
                        genre,
                        "Genre",
                        100
                    ),

                limit:
                    validateLimit(limit),

                offset:
                    validateOffset(offset),

            },

            signal,
        }
    );

    return validateMoviePage(response);
}

/* ============================================================
   TOP RATED MOVIES
   ============================================================ */

export async function getTopRatedMovies({

    genre = undefined,

    minVotes = MOVIE_CONFIG.minimumTopRatedVotes,

    limit = MOVIE_CONFIG.homeCollectionSize,

    offset = 0,

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.TOP_RATED_MOVIES,

        {
            query: {

                genre:
                    normalizeOptionalString(
                        genre,
                        "Genre",
                        100
                    ),

                min_votes:
                    validateMinimumVotes(minVotes),

                limit:
                    validateLimit(limit),

                offset:
                    validateOffset(offset),

            },

            signal,
        }
    );

    return validateMoviePage(response);
}

/* ============================================================
   MOVIE DETAILS
   ============================================================ */

export async function getMovieDetails(
    movieId,
    {
        signal = null,
    } = {}
) {

    const response = await apiGet(

        API_ENDPOINTS.MOVIE_DETAILS,

        {
            params: {
                movieId:
                    validateMovieId(movieId),
            },

            signal,
        }
    );

    const movie = validateMovieResponse(
        response
    );

    if (movie.movie_id !== movieId) {

        throw invalidResponse(
            "The server returned a different movie."
        );
    }

    return movie;
}

/* ============================================================
   MOVIE RATING DISTRIBUTION
   ============================================================ */

export async function getMovieRatingDistribution(
    movieId,
    {
        signal = null,
    } = {}
) {

    const response = await apiGet(

        API_ENDPOINTS.MOVIE_RATINGS,

        {
            params: {
                movieId:
                    validateMovieId(movieId),
            },

            signal,
        }
    );

    if (!isObject(response)) {

        throw invalidResponse(
            "The server returned an invalid rating distribution."
        );
    }

    return response;
}

/* ============================================================
   MOVIE GENRES
   ============================================================ */

export async function getGenres({

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.GENRES,

        {
            signal,
        }
    );

    const collection =
        validateCollectionResponse(response);

    for (const genre of collection.items) {

        if (
            !isObject(genre)
            || !Number.isSafeInteger(genre.genre_id)
            || genre.genre_id < 1
            || typeof genre.name !== "string"
            || !Number.isSafeInteger(genre.movie_count)
            || genre.movie_count < 0
        ) {
            throw invalidResponse(
                "The server returned invalid genre information."
            );
        }
    }

    return collection;
}

/* ============================================================
   CATALOG STATISTICS
   ============================================================ */

export async function getCatalogStatistics({

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.CATALOG_STATS,

        {
            signal,
        }
    );

    if (!isObject(response)) {

        throw invalidResponse(
            "The server returned invalid catalog statistics."
        );
    }

    return response;
}

/* ============================================================
   FEATURED MOVIES
   ============================================================ */

export async function getFeaturedMovies({

    limit = MOVIE_CONFIG.featuredMoviesLimit,

    signal = null,

} = {}) {

    const response = await getTopRatedMovies({

        limit,

        minVotes:
            MOVIE_CONFIG.minimumTopRatedVotes,

        offset: 0,

        signal,

    });

    return response.items;
}

/* ============================================================
   HOME PAGE COLLECTIONS
   ============================================================ */

export async function getHomeCollections({

    limit = MOVIE_CONFIG.homeCollectionSize,

    signal = null,

} = {}) {

    const validatedLimit =
        validateLimit(limit);

    // Request independent catalog collections concurrently.

    const [
        popularResult,
        topRatedResult,
    ] = await Promise.allSettled([

        getPopularMovies({
            limit: validatedLimit,
            signal,
        }),

        getTopRatedMovies({
            limit: Math.max(
                validatedLimit,
                MOVIE_CONFIG.featuredMoviesLimit
            ),
            signal,
        }),

    ]);

    signal?.throwIfAborted();

    if (
        popularResult.status === "rejected"
        && topRatedResult.status === "rejected"
    ) {
        throw popularResult.reason;
    }

    const popular =
        popularResult.status === "fulfilled"

            ? popularResult.value.items.slice(
                0,
                validatedLimit
            )

            : [];

    const topRated =
        topRatedResult.status === "fulfilled"

            ? topRatedResult.value.items

            : [];

    const featuredSource = topRated.length

        ? topRated

        : popular;

    return {

        featured: featuredSource.slice(
            0,
            MOVIE_CONFIG.featuredMoviesLimit
        ),

        popular,

        topRated: topRated.slice(
            0,
            validatedLimit
        ),

        availability: {

            popular:
                popularResult.status === "fulfilled",

            topRated:
                topRatedResult.status === "fulfilled",

        },

    };
}

/* ============================================================
   PAGINATION UTILITIES
   ============================================================ */

export function getNextOffset(pagination) {

    if (
        !isObject(pagination)
        || typeof pagination.has_more !== "boolean"
    ) {
        throw new TypeError(
            "Invalid pagination metadata."
        );
    }

    const limit =
        validateLimit(pagination.limit);

    const offset =
        validateOffset(pagination.offset);

    if (!pagination.has_more) {

        return null;
    }

    const nextOffset = offset + limit;

    return nextOffset <= API_CONFIG.maxOffset

        ? nextOffset

        : null;
}

export function getPreviousOffset(pagination) {

    if (!isObject(pagination)) {

        throw new TypeError(
            "Invalid pagination metadata."
        );
    }

    const limit =
        validateLimit(pagination.limit);

    const offset =
        validateOffset(pagination.offset);

    if (offset === 0) {

        return null;
    }

    return Math.max(
        0,
        offset - limit
    );
}

/* ============================================================
   PUBLIC MOVIE SERVICE
   ============================================================ */

export const movieService = Object.freeze({

    searchMovies,

    getPopularMovies,

    getTopRatedMovies,

    getMovieDetails,

    getMovieRatingDistribution,

    getGenres,

    getCatalogStatistics,

    getFeaturedMovies,

    getHomeCollections,

    getNextOffset,

    getPreviousOffset,

});

export default movieService;
