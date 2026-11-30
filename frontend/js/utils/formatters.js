
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { APP_CONFIG } from "../core/config.js";

/* ============================================================
   FORMATTING CONFIGURATION
   ============================================================ */

const DEFAULT_LOCALE = APP_CONFIG.language;

const UNKNOWN_VALUE = "Not available";

const numberFormatter = new Intl.NumberFormat(
    DEFAULT_LOCALE
);

const compactNumberFormatter = new Intl.NumberFormat(

    DEFAULT_LOCALE,

    {

        notation: "compact",

        maximumFractionDigits: 1,

    }
);

const dateFormatter = new Intl.DateTimeFormat(

    DEFAULT_LOCALE,

    {

        year: "numeric",

        month: "short",

        day: "numeric",

    }
);

const percentageFormatter = new Intl.NumberFormat(

    DEFAULT_LOCALE,

    {

        style: "percent",

        maximumFractionDigits: 1,

    }
);

const relativeTimeFormatter = new Intl.RelativeTimeFormat(

    DEFAULT_LOCALE,

    {
        numeric: "auto",
    }
);

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function isFiniteNumber(value) {

    return (
        typeof value === "number"
        && Number.isFinite(value)
    );
}

function isValidDate(value) {

    return (
        value instanceof Date
        && !Number.isNaN(value.getTime())
    );
}

function normalizeText(value) {

    return typeof value === "string"

        ? value.trim()

        : "";
}

/* ============================================================
   NUMBER FORMATTING
   ============================================================ */

export function formatNumber(

    value,

    fallback = UNKNOWN_VALUE

) {

    if (!isFiniteNumber(value)) {

        return fallback;
    }

    return numberFormatter.format(value);
}

export function formatCompactNumber(

    value,

    fallback = UNKNOWN_VALUE

) {

    if (!isFiniteNumber(value)) {

        return fallback;
    }

    return compactNumberFormatter.format(value);
}

export function formatDecimal(

    value,

    digits = 2,

    fallback = UNKNOWN_VALUE

) {

    if (!isFiniteNumber(value)) {

        return fallback;
    }

    if (
        !Number.isInteger(digits)
        || digits < 0
        || digits > 10
    ) {

        throw new TypeError(
            "Invalid number of decimal places."
        );
    }

    return new Intl.NumberFormat(

        DEFAULT_LOCALE,

        {

            minimumFractionDigits: digits,

            maximumFractionDigits: digits,

        }

    ).format(value);
}

/* ============================================================
   PERCENTAGE FORMATTING
   ============================================================ */

export function formatPercentage(

    value,

    fallback = UNKNOWN_VALUE

) {

    if (
        !isFiniteNumber(value)
        || value < 0
        || value > 1
    ) {

        return fallback;
    }

    return percentageFormatter.format(value);
}

/* ============================================================
   MOVIE TITLE FORMATTING
   ============================================================ */

export function formatMovieTitle(movie) {

    const title = normalizeText(movie?.title);

    const originalTitle = normalizeText(
        movie?.original_title
    );

    let selectedTitle = title || originalTitle;

    if (!selectedTitle) {
        return "Untitled movie";
    }

    // Remove the redundant release year.

    const releaseYear = movie?.release_year;

    if (
        Number.isInteger(releaseYear)
        && releaseYear >= 1800
        && releaseYear <= 2100
    ) {
        const yearPattern = new RegExp(
            `\\s*\\(${releaseYear}\\)\\s*$`
        );

        selectedTitle = selectedTitle
            .replace(yearPattern, "")
            .trim() || selectedTitle;
    }

    // Restore leading English articles.

    selectedTitle = selectedTitle.replace(
        /^(.+),\s*(The|An|A)$/i,
        "$2 $1"
    );

    return selectedTitle;
}

/* ============================================================
   RELEASE YEAR FORMATTING
   ============================================================ */

export function formatReleaseYear(

    year,

    fallback = "Unknown year"

) {

    if (
        !Number.isInteger(year)
        || year < 1800
        || year > 2100
    ) {

        return fallback;
    }

    return String(year);
}

/* ============================================================
   GENRE FORMATTING
   ============================================================ */

export function normalizeGenreList(genres) {

    if (!Array.isArray(genres)) {

        return [];
    }

    const normalizedGenres = [];

    const seenGenres = new Set();

    for (const genre of genres) {

        const normalized =
            normalizeText(genre);

        if (!normalized) {

            continue;
        }

        const identifier =
            normalized.toLowerCase();

        if (seenGenres.has(identifier)) {

            continue;
        }

        seenGenres.add(identifier);

        normalizedGenres.push(normalized);
    }

    return normalizedGenres;
}

export function formatGenres(

    genres,

    {

        limit = 2,

        separator = " · ",

        fallback = "Unknown genre",

    } = {}

) {

    if (
        !Number.isInteger(limit)
        || limit < 1
    ) {

        throw new TypeError(
            "Genre limit must be a positive integer."
        );
    }

    const normalizedGenres =
        normalizeGenreList(genres);

    if (!normalizedGenres.length) {

        return fallback;
    }

    return normalizedGenres

        .slice(0, limit)

        .join(separator);
}

/* ============================================================
   MOVIE RATING FORMATTING
   ============================================================ */

export function formatRating(

    rating,

    {

        includeScale = false,

        fallback = "Not rated",

    } = {}

) {

    if (
        !isFiniteNumber(rating)
        || rating < 0.5
        || rating > 5
    ) {

        return fallback;
    }

    const formatted =
        rating.toFixed(1);

    return includeScale

        ? `${formatted} / 5`

        : formatted;
}

export function formatRatingCount(

    count,

    {
        compact = false,
    } = {}

) {

    if (
        !Number.isSafeInteger(count)
        || count < 0
    ) {

        return "Rating count unavailable";
    }

    const formatted = compact

        ? formatCompactNumber(count)

        : formatNumber(count);

    const label = count === 1

        ? "rating"

        : "ratings";

    return `${formatted} ${label}`;
}

/* ============================================================
   MOVIE RUNTIME FORMATTING
   ============================================================ */

export function formatRuntime(

    minutes,

    fallback = UNKNOWN_VALUE

) {

    if (
        !Number.isSafeInteger(minutes)
        || minutes < 1
    ) {

        return fallback;
    }

    const hours =
        Math.floor(minutes / 60);

    const remainingMinutes =
        minutes % 60;

    if (hours === 0) {

        return `${remainingMinutes}m`;
    }

    if (remainingMinutes === 0) {

        return `${hours}h`;
    }

    return `${hours}h ${remainingMinutes}m`;
}

/* ============================================================
   MOVIE METADATA FORMATTING
   ============================================================ */

export function formatMovieMetadata(

    movie,

    {

        genreLimit = 2,

        includeRating = false,

        separator = " · ",

    } = {}

) {

    if (
        !movie
        || typeof movie !== "object"
    ) {

        return UNKNOWN_VALUE;
    }

    const year = formatReleaseYear(

        movie.release_year,

        ""
    );

    const genres = formatGenres(

        movie.genres,

        {

            limit: genreLimit,

            fallback: "",

        }
    );

    const metadata = [

        year,

        genres,

    ];

    if (includeRating) {

        const rating = formatRating(

            movie.average_rating,

            {

                includeScale: true,

                fallback: "",

            }
        );

        if (rating) {

            metadata.push(rating);
        }
    }

    return metadata

        .filter(Boolean)

        .join(separator)

        || UNKNOWN_VALUE;
}

/* ============================================================
   DATE FORMATTING
   ============================================================ */

function parseDate(value) {

    if (value instanceof Date) {

        return new Date(
            value.getTime()
        );
    }

    if (
        typeof value !== "string"
        || !value.trim()
    ) {

        return null;
    }

    const date = new Date(value);

    return isValidDate(date)

        ? date

        : null;
}

export function formatDate(

    value,

    fallback = UNKNOWN_VALUE

) {

    const date = parseDate(value);

    if (!isValidDate(date)) {

        return fallback;
    }

    return dateFormatter.format(date);
}

/* ============================================================
   UNIX TIMESTAMP FORMATTING
   ============================================================ */

export function formatTimestamp(

    timestamp,

    fallback = UNKNOWN_VALUE

) {

    if (
        !Number.isSafeInteger(timestamp)
        || timestamp < 0
    ) {

        return fallback;
    }

    const date = new Date(
        timestamp * 1000
    );

    return formatDate(

        date,

        fallback
    );
}

/* ============================================================
   RELATIVE TIME FORMATTING
   ============================================================ */

export function formatRelativeTime(

    value,

    fallback = UNKNOWN_VALUE

) {

    const date = parseDate(value);

    if (!isValidDate(date)) {

        return fallback;
    }

    const differenceSeconds =

        (date.getTime() - Date.now())
        / 1000;

    const absoluteSeconds =
        Math.abs(differenceSeconds);

    if (absoluteSeconds < 60) {

        return relativeTimeFormatter.format(

            Math.trunc(differenceSeconds),

            "second"
        );
    }

    if (absoluteSeconds < 3600) {

        return relativeTimeFormatter.format(

            Math.trunc(differenceSeconds / 60),

            "minute"
        );
    }

    if (absoluteSeconds < 86400) {

        return relativeTimeFormatter.format(

            Math.trunc(differenceSeconds / 3600),

            "hour"
        );
    }

    if (absoluteSeconds < 604800) {

        return relativeTimeFormatter.format(

            Math.trunc(differenceSeconds / 86400),

            "day"
        );
    }

    // Display an exact date for older entries.

    return formatDate(date, fallback);
}

/* ============================================================
   SESSION DURATION FORMATTING
   ============================================================ */

export function formatDuration(seconds) {

    if (
        !isFiniteNumber(seconds)
        || seconds < 0
    ) {

        return UNKNOWN_VALUE;
    }

    const totalSeconds =
        Math.floor(seconds);

    const days =
        Math.floor(totalSeconds / 86400);

    const hours =
        Math.floor(
            (totalSeconds % 86400) / 3600
        );

    const minutes =
        Math.floor(
            (totalSeconds % 3600) / 60
        );

    const remainingSeconds =
        totalSeconds % 60;

    if (days > 0) {

        return `${days}d ${hours}h`;
    }

    if (hours > 0) {

        return `${hours}h ${minutes}m`;
    }

    if (minutes > 0) {

        return `${minutes}m ${remainingSeconds}s`;
    }

    return `${remainingSeconds}s`;
}

/* ============================================================
   TEXT FORMATTING
   ============================================================ */

export function truncateText(

    value,

    maximumLength = 160

) {

    if (
        !Number.isInteger(maximumLength)
        || maximumLength < 1
    ) {

        throw new TypeError(
            "Maximum length must be a positive integer."
        );
    }

    const text = normalizeText(value);

    const characters = [...text];

    if (
        characters.length <= maximumLength
    ) {

        return text;
    }

    if (maximumLength === 1) {

        return "…";
    }

    return characters

        .slice(0, maximumLength - 1)

        .join("")

        .trimEnd()

        + "…";
}

/* ============================================================
   USER INITIALS
   ============================================================ */

export function formatInitials(

    displayName,

    fallback = "U"

) {

    const normalized =
        normalizeText(displayName);

    if (!normalized) {

        return fallback;
    }

    const words = normalized

        .split(/\s+/u)

        .filter(Boolean);

    if (words.length === 1) {

        return [...words[0]]

            .slice(0, 2)

            .join("")

            .toUpperCase();
    }

    const first =
        [...words[0]][0];

    const last =
        [...words.at(-1)][0];

    return `${first}${last}`
        .toUpperCase();
}

/* ============================================================
   PLURALIZATION
   ============================================================ */

export function formatCount(

    count,

    singular,

    plural = `${singular}s`

) {

    if (
        !Number.isSafeInteger(count)
        || count < 0
    ) {

        return UNKNOWN_VALUE;
    }

    const label = count === 1

        ? singular

        : plural;

    return `${formatNumber(count)} ${label}`;
}

/* ============================================================
   PAGINATION FORMATTING
   ============================================================ */

export function formatPaginationRange(
    pagination
) {

    if (
        !pagination
        || !Number.isSafeInteger(pagination.offset)
        || pagination.offset < 0
        || !Number.isSafeInteger(
            pagination.returned_count
        )
        || pagination.returned_count < 0
    ) {

        return "Results unavailable";
    }

    const count =
        pagination.returned_count;

    if (count === 0) {

        return "No results";
    }

    const first =
        pagination.offset + 1;

    const last =
        pagination.offset + count;

    return (
        `Showing ${formatNumber(first)}`
        + `–${formatNumber(last)}`
    );
}

/* ============================================================
   RECOMMENDATION SCORE FORMATTING
   ============================================================ */

export function formatRecommendationScore(score) {

    if (
        !score
        || typeof score !== "object"
    ) {

        return null;
    }

    switch (score.type) {

        case "hybrid":

            if (
                !isFiniteNumber(score.value)
                || score.value < 0
                || score.value > 1
            ) {

                return null;
            }

            return {

                label: "Recommendation score",

                value: formatDecimal(
                    score.value,
                    2
                ) + " / 1",

            };

        case "similarity":

            if (
                !isFiniteNumber(score.value)
                || score.value < 0
                || score.value > 1
            ) {

                return null;
            }

            return {

                label: "Content similarity",

                value: formatPercentage(
                    score.value
                ),

            };

        case "predicted_rating":

        case "weighted_rating":

            if (
                !isFiniteNumber(score.value)
                || score.value < 0.5
                || score.value > 5
            ) {

                return null;
            }

            return {

                label:
                    score.type === "predicted_rating"

                        ? "Predicted rating"

                        : "Weighted rating",

                value: formatRating(

                    score.value,

                    {
                        includeScale: true,
                    }
                ),

            };

        default:

            return null;
    }
}

/* ============================================================
   PUBLIC FORMATTING UTILITIES
   ============================================================ */

export const formatters = Object.freeze({

    formatNumber,

    formatCompactNumber,

    formatDecimal,

    formatPercentage,

    formatMovieTitle,

    formatReleaseYear,

    normalizeGenreList,

    formatGenres,

    formatRating,

    formatRatingCount,

    formatRuntime,

    formatMovieMetadata,

    formatDate,

    formatTimestamp,

    formatRelativeTime,

    formatDuration,

    truncateText,

    formatInitials,

    formatCount,

    formatPaginationRange,

    formatRecommendationScore,

});

export default formatters;
