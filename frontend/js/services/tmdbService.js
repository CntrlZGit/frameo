
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    API_ENDPOINTS,
    IMAGE_CONFIG,
} from "../core/config.js";

import {
    apiGet,
    APIError,
} from "../core/api.js";

/* ============================================================
   TMDB CONFIGURATION
   ============================================================ */

const METADATA_TIMEOUT = 30000;
const CACHE_DURATION = 24 * 60 * 60 * 1000;
const UNAVAILABLE_CACHE_DURATION = 60 * 1000;
const MAX_CACHE_ENTRIES = 300;

const STORAGE_KEY = "frameo:tmdb:metadata:v1";
const MAX_STORAGE_LENGTH = 1000000;

const MAX_CONCURRENT_REQUESTS = 1;
const REQUEST_WINDOW = 60000;
const MAX_REQUESTS_PER_WINDOW = 8;

const DEFAULT_LANGUAGE = "en-US";

const ATTRIBUTION_NOTICE =
    "This product uses the TMDB API but is not endorsed or certified by TMDB.";

/* ============================================================
   CACHE AND REQUEST STORAGE
   ============================================================ */

const metadataCache = new Map();
const pendingRequests = new Map();
const requestTimestamps = [];

let activeRequests = 0;
let blockedUntil = 0;
let cacheVersion = 0;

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
            "Invalid metadata language."
        );
    }

    return language;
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
}

function invalidResponse(message) {
    return new APIError(message, {
        code: "invalid_response",
    });
}

/* ============================================================
   IMAGE URL GENERATION
   ============================================================ */

const ALLOWED_IMAGE_SIZES = new Set([
    "w92",
    "w154",
    "w185",
    "w300",
    "w342",
    "w500",
    "w780",
    "w1280",
    "original",
]);

export function isValidImagePath(path) {
    return (
        typeof path === "string"
        && /^\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)$/i.test(
            path
        )
    );
}

export function buildImageUrl(
    path,
    size = IMAGE_CONFIG.posterSize
) {
    if (!isValidImagePath(path)) {
        return null;
    }

    if (!ALLOWED_IMAGE_SIZES.has(size)) {
        throw new TypeError(
            "Unsupported TMDB image size."
        );
    }

    const baseUrl = IMAGE_CONFIG.baseUrl.replace(
        /\/+$/,
        ""
    );

    return `${baseUrl}/${size}${path}`;
}

/* Poster images */

export function getPosterUrl(
    metadata,
    {
        large = false,
        fallback = true,
    } = {}
) {
    const size = large
        ? IMAGE_CONFIG.posterLargeSize
        : IMAGE_CONFIG.posterSize;

    const url = buildImageUrl(
        metadata?.poster_path,
        size
    );

    return url ?? (
        fallback
            ? IMAGE_CONFIG.placeholderPath
            : null
    );
}

/* Backdrop images */

export function getBackdropUrl(
    metadata,
    {
        large = false,
        fallback = true,
    } = {}
) {
    const size = large
        ? IMAGE_CONFIG.backdropLargeSize
        : IMAGE_CONFIG.backdropSize;

    const url = buildImageUrl(
        metadata?.backdrop_path,
        size
    );

    return url ?? (
        fallback
            ? IMAGE_CONFIG.backdropPlaceholderPath
            : null
    );
}

/* ============================================================
   METADATA RESPONSE VALIDATION
   ============================================================ */

function validateMetadataResponse(response, movieId) {
    if (
        !isObject(response)
        || response.movie_id !== movieId
        || typeof response.tmdb_metadata_available !== "boolean"
        || typeof response.tmdb_enrichment_status !== "string"
    ) {
        throw invalidResponse(
            "The server returned invalid movie metadata."
        );
    }

    if (
        response.tmdb_metadata_available
        && !isObject(response.tmdb_metadata)
    ) {
        throw invalidResponse(
            "The server returned incomplete movie metadata."
        );
    }

    return response;
}

/* ============================================================
   METADATA CACHE
   ============================================================ */

function buildCacheKey(movieId, language) {
    return `${movieId}:${language}`;
}

/* ============================================================
   PERSISTENT METADATA CACHE
   ============================================================ */

function restoreMetadataCache() {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);

        if (
            !raw
            || raw.length > MAX_STORAGE_LENGTH
        ) {
            return;
        }

        const entries = JSON.parse(raw);

        if (!Array.isArray(entries)) {
            return;
        }

        const now = Date.now();

        for (
            const pair of entries.slice(-MAX_CACHE_ENTRIES)
        ) {
            if (
                !Array.isArray(pair)
                || pair.length !== 2
            ) {
                continue;
            }

            const [key, entry] = pair;

            if (
                typeof key !== "string"
                || !isObject(entry)
            ) {
                continue;
            }

            const match =
                /^(\d+):([a-z]{2}-[A-Z]{2})$/.exec(key);

            if (!match) {
                continue;
            }

            const movieId = Number(match[1]);

            if (
                !Number.isSafeInteger(movieId)
                || movieId < 1
            ) {
                continue;
            }

            if (
                !Number.isFinite(entry.expiresAt)
                || entry.expiresAt <= now
                || entry.expiresAt > now + CACHE_DURATION
            ) {
                continue;
            }

            try {
                const data = validateMetadataResponse(
                    entry.data,
                    movieId
                );

                if (
                    data.tmdb_metadata_available !== true
                ) {
                    continue;
                }

                metadataCache.set(key, {
                    data,
                    expiresAt: entry.expiresAt,
                });

            } catch {
                // Ignore malformed stored entries.
            }
        }

    } catch {
        // Continue with memory-only caching.
    }
}

function persistMetadataCache() {
    try {
        const now = Date.now();

        const entries = [...metadataCache].filter(
            ([, entry]) =>
                entry.expiresAt > now
                && entry.data.tmdb_metadata_available === true
        );

        let payload = JSON.stringify(entries);

        while (
            payload.length > MAX_STORAGE_LENGTH
            && entries.length
        ) {
            entries.shift();

            payload = JSON.stringify(entries);
        }

        localStorage.setItem(
            STORAGE_KEY,
            payload
        );

    } catch {
        // Storage may be disabled or full.
        // Memory cache remains usable.
    }
}

restoreMetadataCache();

/* ============================================================
   CACHE OPERATIONS
   ============================================================ */

function getCachedMetadata(key) {
    const entry = metadataCache.get(key);

    if (!entry) {
        return null;
    }

    if (entry.expiresAt <= Date.now()) {
        metadataCache.delete(key);

        persistMetadataCache();

        return null;
    }

    // Move accessed entries to the end of the cache.

    metadataCache.delete(key);
    metadataCache.set(key, entry);

    return structuredClone(entry.data);
}

function setCachedMetadata(key, data) {
    const duration =
        data.tmdb_metadata_available
            ? CACHE_DURATION
            : UNAVAILABLE_CACHE_DURATION;

    metadataCache.delete(key);

    metadataCache.set(key, {
        data: structuredClone(data),
        expiresAt: Date.now() + duration,
    });

    while (
        metadataCache.size > MAX_CACHE_ENTRIES
    ) {
        const oldestKey =
            metadataCache.keys().next().value;

        metadataCache.delete(oldestKey);
    }

    persistMetadataCache();
}

export function clearMetadataCache() {
    cacheVersion += 1;

    metadataCache.clear();

    try {
        localStorage.removeItem(STORAGE_KEY);

    } catch {
        // Persistent storage is optional.
    }
}

/* ============================================================
   REQUEST BUDGET
   ============================================================ */

function pruneRequestTimestamps() {
    const cutoff =
        Date.now() - REQUEST_WINDOW;

    while (
        requestTimestamps.length
        && requestTimestamps[0] <= cutoff
    ) {
        requestTimestamps.shift();
    }
}

function reserveRequest() {
    pruneRequestTimestamps();

    const now = Date.now();

    if (blockedUntil > now) {
        throw new APIError(
            "Movie artwork is temporarily unavailable.",
            {
                status: 429,
                code: "metadata_cooldown",
                retryAfter: Math.ceil(
                    (blockedUntil - now) / 1000
                ),
            }
        );
    }

    if (
        requestTimestamps.length
        >= MAX_REQUESTS_PER_WINDOW
    ) {
        const nextAvailableTime =
            requestTimestamps[0] + REQUEST_WINDOW;

        throw new APIError(
            "The movie metadata request limit has been reached.",
            {
                status: 429,
                code: "metadata_request_limit",
                retryAfter: Math.max(
                    1,
                    Math.ceil(
                        (nextAvailableTime - now) / 1000
                    )
                ),
            }
        );
    }

    if (
        activeRequests >= MAX_CONCURRENT_REQUESTS
    ) {
        throw new APIError(
            "Movie metadata requests are currently busy.",
            {
                status: 429,
                code: "metadata_busy",
            }
        );
    }

    requestTimestamps.push(now);

    activeRequests += 1;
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
            error.retryAfter ?? 60;

        blockedUntil = Math.max(
            blockedUntil,
            Date.now()
                + Math.max(1, retryAfter) * 1000
        );
    }
}

/* ============================================================
   UNAVAILABLE METADATA
   ============================================================ */

function buildUnavailableMetadata(
    movieId,
    status = "temporarily_unavailable"
) {
    return {
        movie_id: movieId,
        tmdb_metadata: null,
        tmdb_metadata_available: false,
        tmdb_metadata_source: null,
        tmdb_enrichment_status: status,
        tmdb_identity_validation: null,
        tmdb_cache_saved: false,
        tmdb_error: null,
        tmdb_directors: [],
        tmdb_trailer_url: null,
    };
}

/* ============================================================
   CANCELLABLE SHARED REQUESTS
   ============================================================ */

function waitForRequest(promise, signal) {
    if (!signal) {
        return promise.then(
            result => structuredClone(result)
        );
    }

    signal.throwIfAborted();

    return new Promise((resolve, reject) => {
        const abort = () => {
            signal.removeEventListener(
                "abort",
                abort
            );

            reject(
                new DOMException(
                    "Metadata request cancelled.",
                    "AbortError"
                )
            );
        };

        signal.addEventListener(
            "abort",
            abort,
            { once: true }
        );

        promise.then(
            result => {
                signal.removeEventListener(
                    "abort",
                    abort
                );

                if (signal.aborted) {
                    abort();
                    return;
                }

                resolve(
                    structuredClone(result)
                );
            },

            error => {
                signal.removeEventListener(
                    "abort",
                    abort
                );

                reject(error);
            }
        );
    });
}

/* ============================================================
   SINGLE MOVIE METADATA
   ============================================================ */

export async function getMovieMetadata(
    movieId,
    {
        language = DEFAULT_LANGUAGE,
        forceRefresh = false,
        signal = null,
    } = {}
) {
    const validatedMovieId =
        validateMovieId(movieId);

    const validatedLanguage =
        validateLanguage(language);

    validateSignal(signal);

    signal?.throwIfAborted();

    if (typeof forceRefresh !== "boolean") {
        throw new TypeError(
            "Force refresh must be a boolean."
        );
    }

    const cacheKey = buildCacheKey(
        validatedMovieId,
        validatedLanguage
    );

    if (!forceRefresh) {
        const cached =
            getCachedMetadata(cacheKey);

        if (cached) {
            return cached;
        }
    }

    // Reuse identical requests already in progress.

    const requestKey =
        `${cacheKey}:${forceRefresh}`;

    if (pendingRequests.has(requestKey)) {
        return waitForRequest(
            pendingRequests.get(requestKey),
            signal
        );
    }

    reserveRequest();

    const currentCacheVersion =
        cacheVersion;

    const request = (async () => {
        try {
            const response = await apiGet(
                API_ENDPOINTS.TMDB_MOVIE,
                {
                    params: {
                        movieId: validatedMovieId,
                    },

                    query: {
                        language: validatedLanguage,
                        force_refresh: forceRefresh,
                    },

                    timeout: METADATA_TIMEOUT,
                }
            );

            const result = validateMetadataResponse(
                response,
                validatedMovieId
            );

            if (
                currentCacheVersion === cacheVersion
            ) {
                setCachedMetadata(
                    cacheKey,
                    result
                );
            }

            return result;

        } catch (error) {
            handleRateLimit(error);

            throw error;

        } finally {
            releaseRequest();

            pendingRequests.delete(requestKey);
        }
    })();

    pendingRequests.set(
        requestKey,
        request
    );

    return waitForRequest(
        request,
        signal
    );
}

/* ============================================================
   OPTIONAL MOVIE ENRICHMENT
   ============================================================ */

export async function getOptionalMovieMetadata(
    movieId,
    options = {}
) {
    validateMovieId(movieId);

    try {
        return await getMovieMetadata(
            movieId,
            options
        );

    } catch (error) {
        if (error?.name === "AbortError") {
            throw error;
        }

        options.signal?.throwIfAborted();

        if (!(error instanceof APIError)) {
            throw error;
        }

        // Keep the local catalog usable when
        // external metadata is unavailable.

        return buildUnavailableMetadata(
            movieId,
            "temporarily_unavailable"
        );
    }
}

/* ============================================================
   BATCH MOVIE ENRICHMENT
   ============================================================ */

export async function enrichMovieCollection(
    movies,
    {
        language = DEFAULT_LANGUAGE,
        signal = null,
    } = {}
) {
    if (!Array.isArray(movies)) {
        throw new TypeError(
            "Movies must be an array."
        );
    }

    validateLanguage(language);
    validateSignal(signal);

    signal?.throwIfAborted();

    for (const movie of movies) {
        if (!isObject(movie)) {
            throw new TypeError(
                "Invalid movie entry."
            );
        }

        validateMovieId(movie.movie_id);
    }

    const results =
        new Array(movies.length);

    let nextIndex = 0;

    async function worker() {
        while (nextIndex < movies.length) {
            signal?.throwIfAborted();

            const index = nextIndex++;

            const movie = movies[index];

            let metadata;

            if (
                movie.tmdb_id === null
                || movie.tmdb_id === undefined
            ) {
                metadata = buildUnavailableMetadata(
                    movie.movie_id,
                    "missing_tmdb_id"
                );

            } else {
                metadata = await getOptionalMovieMetadata(
                    movie.movie_id,
                    {
                        language,
                        signal,
                    }
                );
            }

            signal?.throwIfAborted();

            results[index] = {
                ...movie,
                ...metadata,
            };
        }
    }

    const workerCount = Math.min(
        MAX_CONCURRENT_REQUESTS,
        movies.length
    );

    await Promise.all(
        Array.from(
            { length: workerCount },
            () => worker()
        )
    );

    return results;
}

/* ============================================================
   MOVIE ARTWORK HELPERS
   ============================================================ */

export function getMovieArtwork(
    movie,
    {
        large = false,
    } = {}
) {
    let metadata =
        movie?.tmdb_metadata_available === true
            ? movie.tmdb_metadata
            : null;

    // Reuse cached metadata without consuming API requests.

    if (
        !metadata
        && Number.isSafeInteger(movie?.movie_id)
        && movie.movie_id > 0
    ) {
        const cacheKey = buildCacheKey(
            movie.movie_id,
            DEFAULT_LANGUAGE
        );

        const cached =
            getCachedMetadata(cacheKey);

        if (
            cached?.tmdb_metadata_available === true
        ) {
            metadata = cached.tmdb_metadata;
        }
    }

    return {
        posterUrl: getPosterUrl(
            metadata,
            { large }
        ),

        backdropUrl: getBackdropUrl(
            metadata,
            { large }
        ),

        hasPoster: isValidImagePath(
            metadata?.poster_path
        ),

        hasBackdrop: isValidImagePath(
            metadata?.backdrop_path
        ),
    };
}

/* ============================================================
   MOVIE METADATA HELPERS
   ============================================================ */

export function getMovieOverview(movie) {
    if (
        movie?.tmdb_metadata_available !== true
    ) {
        return null;
    }

    const overview =
        movie.tmdb_metadata?.overview;

    return (
        typeof overview === "string"
        && overview.trim()
    )
        ? overview.trim()
        : null;
}

export function getMovieRuntime(movie) {
    if (
        movie?.tmdb_metadata_available !== true
    ) {
        return null;
    }

    const runtime =
        movie.tmdb_metadata?.runtime;

    return (
        Number.isSafeInteger(runtime)
        && runtime > 0
    )
        ? runtime
        : null;
}

export function formatRuntime(runtime) {
    if (
        !Number.isSafeInteger(runtime)
        || runtime < 1
    ) {
        return null;
    }

    const hours =
        Math.floor(runtime / 60);

    const minutes =
        runtime % 60;

    if (hours === 0) {
        return `${minutes}m`;
    }

    if (minutes === 0) {
        return `${hours}h`;
    }

    return `${hours}h ${minutes}m`;
}

export function getMovieDirectors(movie) {
    if (
        movie?.tmdb_metadata_available !== true
        || !Array.isArray(movie.tmdb_directors)
    ) {
        return [];
    }

    return movie.tmdb_directors.filter(
        director => (
            typeof director === "string"
            && director.trim()
        )
    );
}

/* ============================================================
   SAFE EXTERNAL TRAILER LINKS
   ============================================================ */

export function getMovieTrailerUrl(movie) {
    if (
        movie?.tmdb_metadata_available !== true
        || typeof movie.tmdb_trailer_url !== "string"
    ) {
        return null;
    }

    try {
        const url = new URL(
            movie.tmdb_trailer_url
        );

        if (
            url.protocol !== "https:"
            || url.username
            || url.password
            || url.port
        ) {
            return null;
        }

        const allowedHosts = new Set([
            "youtube.com",
            "www.youtube.com",
            "youtu.be",
        ]);

        if (!allowedHosts.has(url.hostname)) {
            return null;
        }

        let videoId;

        if (url.hostname === "youtu.be") {
            videoId =
                url.pathname.slice(1);

        } else if (url.pathname === "/watch") {
            videoId =
                url.searchParams.get("v");

        } else {
            return null;
        }

        if (
            typeof videoId !== "string"
            || !/^[A-Za-z0-9_-]{11}$/.test(videoId)
        ) {
            return null;
        }

        return `https://www.youtube.com/watch?v=${videoId}`;

    } catch {
        return null;
    }
}

/* ============================================================
   TMDB ATTRIBUTION
   ============================================================ */

export async function getAttribution({
    signal = null,
} = {}) {
    const response = await apiGet(
        API_ENDPOINTS.TMDB_ATTRIBUTION,
        {
            signal,
        }
    );

    if (!isObject(response)) {
        throw invalidResponse(
            "Invalid TMDB attribution response."
        );
    }

    return response;
}

export function getAttributionNotice() {
    return ATTRIBUTION_NOTICE;
}

/* ============================================================
   SERVICE STATISTICS
   ============================================================ */

export function getMetadataServiceStatistics() {
    pruneRequestTimestamps();

    const now = Date.now();

    for (
        const [key, entry]
        of metadataCache.entries()
    ) {
        if (entry.expiresAt <= now) {
            metadataCache.delete(key);
        }
    }

    return {
        cachedMovies:
            metadataCache.size,

        pendingRequests:
            pendingRequests.size,

        activeRequests,

        maximumConcurrentRequests:
            MAX_CONCURRENT_REQUESTS,

        requestsInCurrentWindow:
            requestTimestamps.length,

        remainingRequests: Math.max(
            0,
            MAX_REQUESTS_PER_WINDOW
                - requestTimestamps.length
        ),

        isRateLimited:
            blockedUntil > now,

        retryAfter: Math.max(
            0,
            Math.ceil(
                (blockedUntil - now) / 1000
            )
        ),
    };
}

/* ============================================================
   PUBLIC TMDB SERVICE
   ============================================================ */

export const tmdbService = Object.freeze({
    isValidImagePath,
    buildImageUrl,
    getPosterUrl,
    getBackdropUrl,
    getMovieMetadata,
    getOptionalMovieMetadata,
    enrichMovieCollection,
    getMovieArtwork,
    getMovieOverview,
    getMovieRuntime,
    formatRuntime,
    getMovieDirectors,
    getMovieTrailerUrl,
    getAttribution,
    getAttributionNotice,
    clearMetadataCache,
    getMetadataServiceStatistics,
});

export default tmdbService;
