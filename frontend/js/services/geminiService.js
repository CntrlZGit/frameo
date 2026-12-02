
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    APP_CONFIG,
    API_CONFIG,
    API_ENDPOINTS,
} from "../core/config.js";

import {
    apiGet,
    apiPost,
    APIError,
} from "../core/api.js";

import { isAuthenticated } from "../core/state.js";

/* ============================================================
   AI SERVICE CONFIGURATION
   ============================================================ */

const DEFAULT_LANGUAGE = "en-US";

const MAX_QUERY_LENGTH = 500;

const MAX_HISTORY_MESSAGES = 10;

const MAX_HISTORY_MESSAGE_LENGTH = 2000;

const MAX_CONTEXT_MOVIES = 10;

const MIN_REQUEST_INTERVAL = 3000;

const DEFAULT_COOLDOWN = 60;

const MAX_CONCURRENT_REQUESTS = 1;

/* ============================================================
   REQUEST STATE
   ============================================================ */

let activeRequests = 0;

let lastRequestTime = 0;

let blockedUntil = 0;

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

function validateLanguage(language) {

    if (
        typeof language !== "string"
        || !/^[a-z]{2}-[A-Z]{2}$/.test(language)
    ) {
        throw new TypeError(
            "Invalid AI response language."
        );
    }

    return language;
}

function validateBoolean(value, name) {

    if (typeof value !== "boolean") {

        throw new TypeError(
            `${name} must be a boolean.`
        );
    }

    return value;
}

export function validateQuery(query) {

    if (typeof query !== "string") {

        throw new TypeError(
            "The query must be a string."
        );
    }

    const normalized = query.trim();

    if (!normalized) {

        throw new TypeError(
            "Please enter a movie-related question."
        );
    }

    if (
        [...normalized].length
        > MAX_QUERY_LENGTH
    ) {
        throw new TypeError(
            `Your message cannot exceed ${MAX_QUERY_LENGTH} characters.`
        );
    }

    return normalized;
}

function validateSignal(signal) {

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {
        throw new TypeError(
            "Invalid cancellation signal."
        );
    }

    signal?.throwIfAborted();
}

/* ============================================================
   CONVERSATION HISTORY
   ============================================================ */

export function buildConversationHistory(
    messages = []
) {

    if (!Array.isArray(messages)) {

        throw new TypeError(
            "Conversation history must be an array."
        );
    }

    return messages

        .slice(-MAX_HISTORY_MESSAGES)

        .map(message => {

            if (
                !isObject(message)
                || !["user", "assistant"].includes(
                    message.role
                )
                || typeof message.content !== "string"
                || !message.content.trim()
            ) {
                throw new TypeError(
                    "Invalid conversation message."
                );
            }

            return {

                role: message.role,

                content: [...message.content.trim()]

                    .slice(
                        0,
                        MAX_HISTORY_MESSAGE_LENGTH
                    )

                    .join(""),

            };
        });
}

/* ============================================================
   MOVIE CONTEXT
   ============================================================ */

export function buildMovieContext(
    movieIds = []
) {

    if (!Array.isArray(movieIds)) {

        throw new TypeError(
            "Movie context must be an array."
        );
    }

    const identifiers = new Set();

    for (const movieId of movieIds) {

        identifiers.add(
            validateMovieId(movieId)
        );
    }

    if (
        identifiers.size
        > MAX_CONTEXT_MOVIES
    ) {
        throw new TypeError(
            "The movie context exceeds the maximum allowed size."
        );
    }

    return [...identifiers];
}

/* ============================================================
   PREFERENCE CONTEXT
   ============================================================ */

function buildPreferenceContext(preferences) {

    if (
        preferences === null
        || preferences === undefined
    ) {

        return undefined;
    }

    if (!isObject(preferences)) {

        throw new TypeError(
            "Invalid movie preference context."
        );
    }

    // Only forward movie discovery preferences.
    // Never forward credentials or account information.

    const allowedFields = [

        "favorite_genres",

        "excluded_genres",

        "year_from",

        "year_to",

        "min_rating",

    ];

    const context = {};

    for (const field of allowedFields) {

        if (Object.hasOwn(preferences, field)) {

            context[field] =
                structuredClone(preferences[field]);
        }
    }

    return context;
}

/* ============================================================
   AI RESPONSE VALIDATION
   ============================================================ */

function invalidResponse(message) {

    return new APIError(
        message,
        {
            code: "invalid_response",
        }
    );
}

function validateAIResponse(response) {

    if (!isObject(response)) {

        throw invalidResponse(
            "The AI service returned an invalid response."
        );
    }

    return response;
}

function validateMovieSearchResponse(response) {

    validateAIResponse(response);

    if (
        !Array.isArray(response.movies)
        || !Number.isInteger(response.result_count)
        || response.result_count
            !== response.movies.length
    ) {
        throw invalidResponse(
            "The AI service returned invalid movie search results."
        );
    }

    const movieIds = new Set();

    for (const movie of response.movies) {

        if (
            !isObject(movie)
            || !Number.isSafeInteger(movie.movie_id)
            || movie.movie_id < 1
            || typeof movie.title !== "string"
        ) {
            throw invalidResponse(
                "The AI service returned invalid movie information."
            );
        }

        if (movieIds.has(movie.movie_id)) {

            throw invalidResponse(
                "The AI service returned duplicate movies."
            );
        }

        movieIds.add(movie.movie_id);
    }

    return response;
}

/* ============================================================
   REQUEST THROTTLING
   ============================================================ */

function reserveRequest() {

    const now = Date.now();

    if (blockedUntil > now) {

        throw new APIError(
            "The AI service is temporarily rate limited.",
            {
                status: 429,

                code: "ai_cooldown",

                retryAfter: Math.ceil(
                    (blockedUntil - now) / 1000
                ),
            }
        );
    }

    if (
        activeRequests >= MAX_CONCURRENT_REQUESTS
    ) {
        throw new APIError(
            "An AI request is already in progress.",
            {
                code: "ai_request_in_progress",
            }
        );
    }

    const elapsed =
        now - lastRequestTime;

    if (elapsed < MIN_REQUEST_INTERVAL) {

        throw new APIError(
            "Please wait before sending another AI request.",
            {
                status: 429,

                code: "ai_request_interval",

                retryAfter: Math.ceil(

                    (MIN_REQUEST_INTERVAL - elapsed)
                        / 1000
                ),
            }
        );
    }

    activeRequests += 1;

    lastRequestTime = now;
}

function releaseRequest() {

    activeRequests = Math.max(

        0,

        activeRequests - 1
    );
}

function handleRateLimit(error) {

    if (
        error instanceof APIError
        && error.status === 429
    ) {

        const retryAfter =
            error.retryAfter ?? DEFAULT_COOLDOWN;

        blockedUntil = Math.max(

            blockedUntil,

            Date.now()
                + Math.max(1, retryAfter) * 1000
        );
    }
}

/* ============================================================
   CORE AI REQUEST
   ============================================================ */

async function executeAIRequest(

    endpoint,

    body,

    {

        params = {},

        signal = null,

    } = {}

) {

    validateSignal(signal);

    const requiresSession = !APP_CONFIG.isDevelopment;
    if (requiresSession && !isAuthenticated()) {
        throw new APIError("Please sign in to use FRAMEO AI.", {
            status: 401,
            code: "authentication_required",
        });
    }

    reserveRequest();

    try {

        const response = await apiPost(

            endpoint,

            body,

            {

                params,

                authenticated: requiresSession,

                timeout:
                    API_CONFIG.aiTimeout,

                signal,

            }
        );

        signal?.throwIfAborted();

        return validateAIResponse(response);

    } catch (error) {

        handleRateLimit(error);

        throw error;

    } finally {

        releaseRequest();
    }
}

/* ============================================================
   AI DISCLOSURE
   ============================================================ */

export async function getAIDisclosure({

    signal = null,

} = {}) {

    validateSignal(signal);

    const response = await apiGet(

        API_ENDPOINTS.AI_DISCLOSURE,

        {
            signal,
        }
    );

    return validateAIResponse(response);
}

/* ============================================================
   AI-GENERATED MOVIE SYNOPSIS
   ============================================================ */

export async function generateSynopsis(

    movieId,

    {

        language = DEFAULT_LANGUAGE,

        spoilerFree = true,

        forceRefresh = false,

        signal = null,

    } = {}

) {

    return executeAIRequest(

        API_ENDPOINTS.AI_SYNOPSIS,

        {

            language:
                validateLanguage(language),

            spoiler_free:
                validateBoolean(
                    spoilerFree,
                    "Spoiler-free mode"
                ),

            force_refresh:
                validateBoolean(
                    forceRefresh,
                    "Force refresh"
                ),

        },

        {

            params: {

                movieId:
                    validateMovieId(movieId),

            },

            signal,

        }
    );
}

/* ============================================================
   NATURAL LANGUAGE MOVIE SEARCH
   ============================================================ */

export async function searchMoviesWithAI(

    query,

    {

        language = DEFAULT_LANGUAGE,

        signal = null,

    } = {}

) {

    const response = await executeAIRequest(

        API_ENDPOINTS.AI_SEARCH,

        {

            query:
                validateQuery(query),

            language:
                validateLanguage(language),

        },

        {
            signal,
        }
    );

    return validateMovieSearchResponse(response);
}

/* ============================================================
   AI RECOMMENDATION EXPLANATIONS
   ============================================================ */

export async function explainRecommendation(

    movieId,

    recommendation,

    {

        preferences = undefined,

        language = DEFAULT_LANGUAGE,

        signal = null,

    } = {}

) {

    const validatedMovieId =
        validateMovieId(movieId);

    if (
        !isObject(recommendation)
        || recommendation.movie_id !== validatedMovieId
    ) {
        throw new TypeError(
            "Invalid recommendation context."
        );
    }

    // Forward only local recommendation information.
    // Do not forward external TMDB metadata.

    const allowedFields = [

        "movie_id",

        "title",

        "release_year",

        "genres",

        "average_rating",

        "rating_count",

        "recommendation_type",

        "hybrid_score",

        "similarity_score",

        "predicted_rating",

        "weighted_rating",

        "shared_genres",

        "recommendation_reason",

    ];

    const context = {};

    for (const field of allowedFields) {

        if (Object.hasOwn(recommendation, field)) {

            context[field] =
                structuredClone(
                    recommendation[field]
                );
        }
    }

    return executeAIRequest(

        API_ENDPOINTS.AI_EXPLANATION,

        {

            recommendation:
                context,

            preferences:
                buildPreferenceContext(preferences),

            language:
                validateLanguage(language),

        },

        {

            params: {

                movieId:
                    validatedMovieId,

            },

            signal,

        }
    );
}

/* ============================================================
   CINEMATIC AI ASSISTANT
   ============================================================ */

/* ============================================================
   BILINGUAL LANGUAGE DETECTION
   Developed by CntrlZ
   ============================================================ */

function identifyMessageLanguage(message) {

    const text = message
        .toLowerCase()
        .normalize("NFC");

    const spanishWords = new Set([
        "hola", "pelicula", "peliculas", "película", "películas",
        "recomienda", "recomiendame", "recomiéndame",
        "recomendar", "recomendaciones", "quiero",
        "busco", "busca", "buscar", "dime", "dame",
        "necesito", "gustaria", "gustaría", "gusta",
        "gustan", "ver", "mirar", "parecida", "parecidas",
        "similares", "mejor", "mejores", "buenas",
        "buena", "algo", "otra", "otras", "otros",
        "mas", "más", "menos", "ciencia", "ficcion",
        "ficción", "accion", "acción", "comedia",
        "terror", "suspenso", "aventura", "animación",
        "romanticas", "románticas", "romance",
        "valoradas", "valoraciones", "puntuacion",
        "puntuación", "gracias", "español", "castellano",
        "que", "qué", "cual", "cuál", "cuales", "cuáles",
        "como", "cómo", "cuando", "cuándo",
        "donde", "dónde", "porque", "por", "para",
        "las", "los", "una", "unas", "unos", "del",
        "con", "sin", "sobre", "entre", "pero",
        "tambien", "también", "favor", "años",
        "historia", "historias", "director", "actores",
        "final", "explica", "trata", "cuentame",
        "cuéntame", "argumento", "sinopsis"
    ]);

    const englishWords = new Set([
        "hello", "hi", "hey", "movie", "movies",
        "film", "films", "recommend", "recommendation",
        "recommendations", "suggest", "suggestions",
        "find", "search", "want", "need", "watch",
        "watching", "looking", "like", "love",
        "similar", "rated", "rating", "ratings",
        "highly", "best", "good", "great", "more",
        "another", "other", "something", "anything",
        "science", "fiction", "action", "comedy",
        "horror", "thriller", "adventure", "animation",
        "romantic", "please", "thanks", "thank",
        "english", "what", "which", "who", "when",
        "where", "why", "how", "could", "would",
        "should", "give", "show", "tell", "with",
        "without", "about", "the", "and", "but",
        "from", "for", "after", "before", "between",
        "years", "story", "stories", "ending", "plot",
        "explain", "synopsis", "actors"
    ]);

    const words = text.match(/\p{L}+/gu) ?? [];

    let spanishScore = 0;
    let englishScore = 0;

    for (const word of words) {

        const isSpanish = spanishWords.has(word);
        const isEnglish = englishWords.has(word);

        if (isSpanish && !isEnglish) {
            spanishScore += 1;
        }

        if (isEnglish && !isSpanish) {
            englishScore += 1;
        }
    }

    if (/[¿¡ñáéíóúü]/u.test(text)) {
        spanishScore += 2;
    }

    if (spanishScore > englishScore) {
        return "es-ES";
    }

    if (englishScore > spanishScore) {
        return "en-US";
    }

    return null;
}

export function detectAssistantLanguage(
    query,
    history = []
) {

    const normalizedQuery = validateQuery(query);

    const detectedLanguage =
        identifyMessageLanguage(normalizedQuery);

    if (detectedLanguage) {
        return detectedLanguage;
    }

    const previousMessages = Array.isArray(history)
        ? history.slice().reverse()
        : [];

    for (const message of previousMessages) {

        if (
            message?.role !== "user"
            || typeof message.content !== "string"
        ) {
            continue;
        }

        const previousLanguage =
            identifyMessageLanguage(message.content);

        if (previousLanguage) {
            return previousLanguage;
        }
    }

    return DEFAULT_LANGUAGE;
}

export async function askAssistant(

    query,

    {

        language = undefined,

        history = [],

        preferences = undefined,

        movieIds = [],

        spoilerFree = true,

        signal = null,

    } = {}

) {

    const normalizedQuery =
        validateQuery(query);

    const conversationHistory =
        buildConversationHistory(history);

    // Avoid forwarding the current user message twice.

    const lastMessage =
        conversationHistory.at(-1);

    if (
        lastMessage?.role === "user"
        && lastMessage.content === normalizedQuery
    ) {

        conversationHistory.pop();
    }

    const response = await executeAIRequest(

        API_ENDPOINTS.AI_ASSISTANT,

        {

            query:
                normalizedQuery,

            language:
                validateLanguage(language ?? detectAssistantLanguage(normalizedQuery, conversationHistory)),

            history:
                conversationHistory,

            preferences:
                buildPreferenceContext(preferences),

            movie_ids:
                movieIds.length > 0
                    ? buildMovieContext(movieIds)
                    : null,

            spoiler_free:
                validateBoolean(
                    spoilerFree,
                    "Spoiler-free mode"
                ),

        },

        {
            signal,
        }
    );

    return response;
}

/* ============================================================
   AI ERROR MESSAGES
   ============================================================ */

export function getAIErrorMessage(error) {

    if (error?.name === "AbortError") {

        return "The AI request was cancelled.";
    }

    if (!(error instanceof APIError)) {

        return "FRAMEO AI could not complete your request.";
    }

    if (
        error.code === "ai_request_in_progress"
    ) {

        return "Please wait for the current AI response.";
    }

    if (error.status === 429) {

        const seconds =
            error.retryAfter;

        if (
            Number.isFinite(seconds)
            && seconds > 0
        ) {

            return `The AI service is rate limited. Please try again in ${seconds} seconds.`;
        }

        return "The AI request limit has been reached. Please try again later.";
    }

    if (error.code === "authentication_required") {
        return "Please sign in to use FRAMEO AI.";
    }

    if (
        error.status === 401
        || error.status === 403
    ) {

        return "AI features are not currently available for this session.";
    }

    if (error.status === 422) {

        return "The AI request could not be processed. Try rephrasing your question.";
    }

    if (error.status === 503) {

        return "FRAMEO AI is temporarily unavailable. You can still explore the movie catalog.";
    }

    if (
        error.isTimeout
        || error.status === 504
    ) {

        return "The AI service took too long to respond. Please try again.";
    }

    if (error.isNetworkError) {

        return "Unable to connect to FRAMEO AI. Please check your connection.";
    }

    return "FRAMEO AI could not complete your request. Please try again later.";
}

/* ============================================================
   AI SERVICE STATUS
   ============================================================ */

export function getAIServiceStatus() {

    const now = Date.now();

    const cooldownRemaining = Math.max(

        0,

        blockedUntil - now
    );

    const intervalRemaining = Math.max(

        0,

        MIN_REQUEST_INTERVAL
            - (now - lastRequestTime)
    );

    const remainingTime = Math.max(

        cooldownRemaining,

        intervalRemaining
    );

    return {

        isBusy:
            activeRequests >= MAX_CONCURRENT_REQUESTS,

        isRateLimited:
            cooldownRemaining > 0,

        canRequest:
            activeRequests < MAX_CONCURRENT_REQUESTS
            && remainingTime === 0,

        retryAfter: Math.ceil(
            remainingTime / 1000
        ),

        maximumQueryLength:
            MAX_QUERY_LENGTH,

        maximumHistoryMessages:
            MAX_HISTORY_MESSAGES,

        maximumContextMovies:
            MAX_CONTEXT_MOVIES,

    };
}

/* ============================================================
   AI DISCLOSURE NOTICE
   ============================================================ */

export function getAIDisclosureNotice() {

    return (
        "FRAMEO AI uses Google Gemini to provide movie discovery assistance. "
        + "AI-generated responses may contain inaccuracies. "
        + "Avoid sharing personal or sensitive information."
    );
}

/* ============================================================
   PUBLIC GEMINI SERVICE
   ============================================================ */

export const geminiService = Object.freeze({

    validateQuery,

    buildConversationHistory,

    buildMovieContext,

    getAIDisclosure,

    generateSynopsis,

    searchMoviesWithAI,

    explainRecommendation,

    askAssistant,

    getAIErrorMessage,

    getAIServiceStatus,

    getAIDisclosureNotice,

});

export default geminiService;
