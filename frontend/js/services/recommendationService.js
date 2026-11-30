
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    API_CONFIG,
    API_ENDPOINTS,
    MOVIE_CONFIG,
    LIBRARY_CONFIG,
} from "../core/config.js";

import {
    apiGet,
    apiPost,
    APIError,
} from "../core/api.js";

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
            "Invalid recommendation limit."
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
            "Invalid recommendation offset."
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

function validateMinimumSupport(minSupport) {

    if (
        !Number.isSafeInteger(minSupport)
        || minSupport < 1
    ) {
        throw new TypeError(
            "Minimum support must be a positive integer."
        );
    }

    return minSupport;
}

function validateSimilarity(similarity) {

    if (
        typeof similarity !== "number"
        || !Number.isFinite(similarity)
        || similarity < 0
        || similarity > 1
    ) {
        throw new TypeError(
            "Similarity must be between 0 and 1."
        );
    }

    return similarity;
}

function normalizeGenre(genre) {

    if (
        genre === null
        || genre === undefined
    ) {
        return undefined;
    }

    if (typeof genre !== "string") {

        throw new TypeError(
            "Genre must be a string."
        );
    }

    const normalized = genre.trim();

    if (normalized.length > 100) {

        throw new TypeError(
            "Genre exceeds the maximum allowed length."
        );
    }

    return normalized || undefined;
}

function validateRating(rating) {

    if (
        typeof rating !== "number"
        || !Number.isFinite(rating)
        || rating < MOVIE_CONFIG.minimumRating
        || rating > MOVIE_CONFIG.maximumRating
        || !Number.isInteger(rating * 2)
    ) {
        throw new TypeError(
            "Ratings must be between 0.5 and 5 in half-star increments."
        );
    }

    return rating;
}

/* ============================================================
   RATING PROFILE GENERATION
   ============================================================ */

export function buildRatingProfile(ratings) {

    if (
        !Array.isArray(ratings)
        || ratings.length === 0
    ) {
        throw new TypeError(
            "At least one movie rating is required."
        );
    }

    if (
        ratings.length > LIBRARY_CONFIG.maximumRatings
    ) {
        throw new TypeError(
            "The rating profile exceeds the maximum allowed size."
        );
    }

    const movieIds = new Set();

    const normalizedRatings = ratings.map(
        entry => {

            if (
                entry === null
                || typeof entry !== "object"
                || Array.isArray(entry)
            ) {
                throw new TypeError(
                    "Invalid movie rating entry."
                );
            }

            const movieId = validateMovieId(
                entry.movie_id
            );

            if (movieIds.has(movieId)) {

                throw new TypeError(
                    "Duplicate movie rating."
                );
            }

            movieIds.add(movieId);

            return {

                movie_id: movieId,

                rating: validateRating(
                    entry.rating
                ),

            };
        }
    );

    return {
        ratings: normalizedRatings,
    };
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

function validateRecommendationMovie(movie) {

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
            "The server returned an invalid recommended movie."
        );
    }

    return movie;
}

function validateRecommendationPage(response) {

    if (
        !isObject(response)
        || !Array.isArray(response.items)
        || !isObject(response.pagination)
    ) {
        throw invalidResponse(
            "The server returned an invalid recommendation collection."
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
            "The server returned invalid recommendation pagination."
        );
    }

    const movieIds = new Set();

    for (const movie of response.items) {

        validateRecommendationMovie(movie);

        if (movieIds.has(movie.movie_id)) {

            throw invalidResponse(
                "The server returned duplicate recommendations."
            );
        }

        movieIds.add(movie.movie_id);
    }

    return response;
}

/* ============================================================
   POPULARITY RECOMMENDATIONS
   ============================================================ */

export async function getPopularityRecommendations({

    limit = MOVIE_CONFIG.recommendationPageSize,

    offset = 0,

    minVotes = MOVIE_CONFIG.minimumRecommendationVotes,

    genre = undefined,

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.POPULARITY_RECOMMENDATIONS,

        {
            query: {

                limit: validateLimit(limit),

                offset: validateOffset(offset),

                min_votes:
                    validateMinimumVotes(minVotes),

                genre: normalizeGenre(genre),

            },

            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    return validateRecommendationPage(response);
}

/* ============================================================
   CONTENT-BASED RECOMMENDATIONS
   ============================================================ */

export async function getContentRecommendations(

    movieId,

    {

        limit = MOVIE_CONFIG.similarMoviesLimit,

        offset = 0,

        minSimilarity = 0.1,

        minVotes = 0,

        genre = undefined,

        signal = null,

    } = {}
) {

    const response = await apiGet(

        API_ENDPOINTS.CONTENT_RECOMMENDATIONS,

        {
            params: {

                movieId: validateMovieId(movieId),

            },

            query: {

                limit: validateLimit(limit),

                offset: validateOffset(offset),

                min_similarity:
                    validateSimilarity(minSimilarity),

                min_votes:
                    validateMinimumVotes(minVotes),

                genre: normalizeGenre(genre),

            },

            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    return validateRecommendationPage(response);
}

/* ============================================================
   MOVIE SIMILARITY
   ============================================================ */

export async function getMovieSimilarity(

    movieId,

    targetMovieId,

    {
        signal = null,
    } = {}
) {

    const response = await apiGet(

        API_ENDPOINTS.MOVIE_SIMILARITY,

        {
            params: {

                movieId:
                    validateMovieId(movieId),

                targetMovieId:
                    validateMovieId(targetMovieId),

            },

            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    if (!isObject(response)) {

        throw invalidResponse(
            "The server returned invalid movie similarity information."
        );
    }

    return response;
}

/* ============================================================
   COLLABORATIVE RECOMMENDATIONS
   ============================================================ */

export async function getCollaborativeRecommendations(

    ratings,

    {

        limit = MOVIE_CONFIG.recommendationPageSize,

        offset = 0,

        minSupport = 2,

        minVotes = 0,

        genre = undefined,

        signal = null,

    } = {}
) {

    const response = await apiPost(

        API_ENDPOINTS.COLLABORATIVE_RECOMMENDATIONS,

        {
            profile: buildRatingProfile(ratings),

            limit: validateLimit(limit),

            offset: validateOffset(offset),

            min_support:
                validateMinimumSupport(minSupport),

            min_votes:
                validateMinimumVotes(minVotes),

            genre: normalizeGenre(genre),

        },

        {
            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    return validateRecommendationPage(response);
}

/* ============================================================
   HYBRID RECOMMENDATIONS
   ============================================================ */

export async function getHybridRecommendations(

    ratings,

    {

        limit = MOVIE_CONFIG.recommendationPageSize,

        offset = 0,

        minSupport = 2,

        minVotes =
            MOVIE_CONFIG.minimumRecommendationVotes,

        genre = undefined,

        signal = null,

    } = {}
) {

    const response = await apiPost(

        API_ENDPOINTS.HYBRID_RECOMMENDATIONS,

        {
            profile: buildRatingProfile(ratings),

            limit: validateLimit(limit),

            offset: validateOffset(offset),

            min_support:
                validateMinimumSupport(minSupport),

            min_votes:
                validateMinimumVotes(minVotes),

            genre: normalizeGenre(genre),

        },

        {
            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    return validateRecommendationPage(response);
}

/* ============================================================
   COLD-START RECOMMENDATIONS
   ============================================================ */

export async function getColdStartRecommendations({

    limit = MOVIE_CONFIG.recommendationPageSize,

    offset = 0,

    minVotes = MOVIE_CONFIG.minimumRecommendationVotes,

    genre = undefined,

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.COLD_START_RECOMMENDATIONS,

        {
            query: {

                limit: validateLimit(limit),

                offset: validateOffset(offset),

                min_votes:
                    validateMinimumVotes(minVotes),

                genre: normalizeGenre(genre),

            },

            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    return validateRecommendationPage(response);
}

/* ============================================================
   PERSONALIZED RECOMMENDATIONS
   ============================================================ */

const PERSONALIZATION_STRATEGIES = new Set([

    "cold_start",

    "preference_based",

    "hybrid",

]);

export async function getPersonalizedRecommendations({

    limit = MOVIE_CONFIG.recommendationPageSize,

    offset = 0,

    minVotes = MOVIE_CONFIG.minimumRecommendationVotes,

    minSupport = 2,

    signal = null,

} = {}) {

    const response = await apiGet(

        API_ENDPOINTS.USER_RECOMMENDATIONS,

        {
            query: {

                limit: validateLimit(limit),

                offset: validateOffset(offset),

                min_votes:
                    validateMinimumVotes(minVotes),

                min_support:
                    validateMinimumSupport(minSupport),

            },

            authenticated: true,

            timeout:
                API_CONFIG.recommendationTimeout,

            signal,
        }
    );

    const result =
        validateRecommendationPage(response);

    if (
        !Number.isSafeInteger(result.user_id)
        || result.user_id < 1
        || !PERSONALIZATION_STRATEGIES.has(
            result.strategy
        )
        || !Number.isInteger(
            result.personal_rating_count
        )
        || result.personal_rating_count < 0
        || typeof result.preferences_applied !== "boolean"
    ) {
        throw invalidResponse(
            "The server returned invalid personalization information."
        );
    }

    return result;
}

/* ============================================================
   RECOMMENDATION PRESENTATION
   ============================================================ */

const STRATEGY_INFORMATION = Object.freeze({

    popularity: Object.freeze({

        label: "Popular discovery",

        description:
            "Movies recommended using audience ratings and popularity.",

    }),

    content_based: Object.freeze({

        label: "Similar movies",

        description:
            "Movies with similar genres and content characteristics.",

    }),

    collaborative: Object.freeze({

        label: "Collaborative discovery",

        description:
            "Recommendations based on similar movie rating patterns.",

    }),

    hybrid: Object.freeze({

        label: "Made for you",

        description:
            "Recommendations combining multiple discovery algorithms.",

    }),

    cold_start: Object.freeze({

        label: "Discover something new",

        description:
            "Popular recommendations to help you start exploring.",

    }),

    preference_based: Object.freeze({

        label: "Based on your interests",

        description:
            "Recommendations selected according to your movie preferences.",

    }),

});

const DEFAULT_STRATEGY_INFORMATION = Object.freeze({

    label: "Recommended",

    description:
        "Explore more movies with FRAMEO.",

});

export function getStrategyInformation(strategy) {

    return Object.hasOwn(
        STRATEGY_INFORMATION,
        strategy
    )

        ? STRATEGY_INFORMATION[strategy]

        : DEFAULT_STRATEGY_INFORMATION;
}

/* ============================================================
   RECOMMENDATION SCORE UTILITIES
   ============================================================ */

function isNormalizedScore(value) {

    return (
        typeof value === "number"
        && Number.isFinite(value)
        && value >= 0
        && value <= 1
    );
}

export function getRecommendationScore(movie) {

    if (!isObject(movie)) {

        return null;
    }

    if (isNormalizedScore(movie.hybrid_score)) {

        return {

            type: "hybrid",

            value: movie.hybrid_score,

            maximum: 1,

        };
    }

    if (isNormalizedScore(movie.similarity_score)) {

        return {

            type: "similarity",

            value: movie.similarity_score,

            maximum: 1,

        };
    }

    if (
        typeof movie.predicted_rating === "number"
        && Number.isFinite(movie.predicted_rating)
        && movie.predicted_rating >= 0.5
        && movie.predicted_rating <= 5
    ) {
        return {

            type: "predicted_rating",

            value: movie.predicted_rating,

            maximum: 5,

        };
    }

    if (
        typeof movie.weighted_rating === "number"
        && Number.isFinite(movie.weighted_rating)
        && movie.weighted_rating >= 0.5
        && movie.weighted_rating <= 5
    ) {
        return {

            type: "weighted_rating",

            value: movie.weighted_rating,

            maximum: 5,

        };
    }

    return null;
}

/* ============================================================
   RECOMMENDATION REASONS
   ============================================================ */

export function getRecommendationReason(movie) {

    if (!isObject(movie)) {

        return null;
    }

    if (
        typeof movie.recommendation_reason === "string"
        && movie.recommendation_reason.trim()
    ) {
        return movie.recommendation_reason.trim();
    }

    if (
        Array.isArray(movie.matching_preferred_genres)
        && movie.matching_preferred_genres.length
    ) {

        const genres =
            movie.matching_preferred_genres.filter(
                genre => (
                    typeof genre === "string"
                    && genre.trim()
                )
            );

        if (genres.length) {

            return `Matches your preferred genres: ${genres.join(", ")}.`;
        }
    }

    if (
        Array.isArray(movie.shared_genres)
        && movie.shared_genres.length
    ) {

        const genres = movie.shared_genres.filter(
            genre => (
                typeof genre === "string"
                && genre.trim()
            )
        );

        if (genres.length) {

            return `Shares similar genres: ${genres.join(", ")}.`;
        }
    }

    return null;
}

/* ============================================================
   PUBLIC RECOMMENDATION SERVICE
   ============================================================ */

export const recommendationService = Object.freeze({

    buildRatingProfile,

    getPopularityRecommendations,

    getContentRecommendations,

    getMovieSimilarity,

    getCollaborativeRecommendations,

    getHybridRecommendations,

    getColdStartRecommendations,

    getPersonalizedRecommendations,

    getStrategyInformation,

    getRecommendationScore,

    getRecommendationReason,

});

export default recommendationService;
