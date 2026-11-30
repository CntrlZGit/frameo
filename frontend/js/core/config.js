
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

/* Environment detection */

const LOCAL_HOSTS = new Set([
    "localhost",
    "127.0.0.1",
    "[::1]",
]);

const IS_DEVELOPMENT = LOCAL_HOSTS.has(
    window.location.hostname
);

/* API configuration */

const API_BASE_URL = IS_DEVELOPMENT
    ? "http://127.0.0.1:8000/api/v1"
    : new URL("/api/v1", window.location.origin).href;

/* Application configuration */

export const APP_CONFIG = Object.freeze({

    name: "FRAMEO",

    version: "0.1.0",

    description: "Intelligent Movie Discovery Platform",

    tagline: "Your next favorite movie.",

    developer: "CntrlZ",

    language: "en",

    environment: IS_DEVELOPMENT
        ? "development"
        : "production",

    isDevelopment: IS_DEVELOPMENT,

});

/* API settings */

export const API_CONFIG = Object.freeze({

    baseUrl: API_BASE_URL,

    timeout: 15000,

    recommendationTimeout: 60000,

    aiTimeout: 90000,

    defaultPageSize: 20,

    maxPageSize: 100,

    maxOffset: 100000,

});

/* Movie discovery settings */

export const MOVIE_CONFIG = Object.freeze({

    homeCollectionSize: 12,

    catalogPageSize: 20,

    recommendationPageSize: 20,

    similarMoviesLimit: 12,

    featuredMoviesLimit: 5,

    minimumRecommendationVotes: 10,

    minimumTopRatedVotes: 50,

    minimumRating: 0.5,

    maximumRating: 5,

    ratingStep: 0.5,

});

/* TMDB image configuration */

export const IMAGE_CONFIG = Object.freeze({

    baseUrl: "https://image.tmdb.org/t/p",

    posterSize: "w342",

    posterLargeSize: "w500",

    backdropSize: "w1280",

    backdropLargeSize: "original",

    placeholderPath:
        "./assets/images/poster-placeholder.svg",

    backdropPlaceholderPath:
        "./assets/images/backdrop-placeholder.svg",

});

/* Search configuration */

export const SEARCH_CONFIG = Object.freeze({

    minimumQueryLength: 1,

    maximumQueryLength: 200,

    debounceDelay: 350,

});

/* Authentication configuration */

export const AUTH_CONFIG = Object.freeze({

    usernameMinLength: 3,

    usernameMaxLength: 32,

    passwordMinLength: 12,

    passwordMaxLength: 128,

    displayNameMaxLength: 80,

    tokenType: "Bearer",

    sessionExpirationTolerance: 0,

});

/* User library configuration */

export const LIBRARY_CONFIG = Object.freeze({

    maximumRatings: 500,

    maximumFavorites: 500,

    maximumWatchlistMovies: 500,

});

/* Interface configuration */

export const UI_CONFIG = Object.freeze({

    toastDuration: 4000,

    errorToastDuration: 7000,

    animationDuration: 250,

    skeletonCount: 8,

    mobileBreakpoint: 640,

    tabletBreakpoint: 1024,

    minimumTouchTarget: 44,

});

/* Client-side application routes */

export const ROUTES = Object.freeze({

    HOME: "/",

    EXPLORE: "/explore",

    MOVIE_DETAILS: "/movies/:movieId",

    FOR_YOU: "/for-you",

    ASSISTANT: "/assistant",

    FAVORITES: "/favorites",

    WATCHLIST: "/watchlist",

    PROFILE: "/profile",

    LOGIN: "/login",

    REGISTER: "/register",

    NOT_FOUND: "/404",

});

/* API endpoints */

export const API_ENDPOINTS = Object.freeze({

    HEALTH: "/health",

    HEALTH_LIVE: "/health/live",

    HEALTH_READY: "/health/ready",

    MOVIES: "/movies",

    POPULAR_MOVIES: "/movies/popular",

    TOP_RATED_MOVIES: "/movies/top-rated",

    GENRES: "/movies/genres",

    CATALOG_STATS: "/movies/stats",

    MOVIE_DETAILS: "/movies/:movieId",

    MOVIE_RATINGS: "/movies/:movieId/ratings",

    POPULARITY_RECOMMENDATIONS:
        "/recommendations/popularity",

    CONTENT_RECOMMENDATIONS:
        "/recommendations/content/:movieId",

    MOVIE_SIMILARITY:
        "/recommendations/similarity/:movieId/:targetMovieId",

    COLLABORATIVE_RECOMMENDATIONS:
        "/recommendations/collaborative",

    HYBRID_RECOMMENDATIONS:
        "/recommendations/hybrid",

    COLD_START_RECOMMENDATIONS:
        "/recommendations/cold-start",

    TMDB_ATTRIBUTION:
        "/tmdb/attribution",

    TMDB_MOVIE:
        "/tmdb/movies/:movieId",

    AI_DISCLOSURE:
        "/gemini/disclosure",

    AI_SYNOPSIS:
        "/gemini/synopsis/:movieId",

    AI_SEARCH:
        "/gemini/search",

    AI_EXPLANATION:
        "/gemini/explanation/:movieId",

    AI_ASSISTANT:
        "/gemini/assistant",

    USER_REGISTER: "/users/register",

    USER_LOGIN: "/users/login",

    USER_LOGOUT: "/users/logout",

    USER_LOGOUT_ALL: "/users/logout-all",

    USER_PROFILE: "/users/me",

    USER_PASSWORD: "/users/me/password",

    USER_PREFERENCES: "/users/me/preferences",

    USER_RATINGS: "/users/me/ratings",

    USER_MOVIE_RATING:
        "/users/me/ratings/:movieId",

    USER_FAVORITES: "/users/me/favorites",

    USER_FAVORITE_MOVIE:
        "/users/me/favorites/:movieId",

    USER_WATCHLIST: "/users/me/watchlist",

    USER_WATCHLIST_MOVIE:
        "/users/me/watchlist/:movieId",

    USER_RECOMMENDATIONS:
        "/users/me/recommendations",

});

/* Public configuration export */

export const CONFIG = Object.freeze({

    app: APP_CONFIG,

    api: API_CONFIG,

    movies: MOVIE_CONFIG,

    images: IMAGE_CONFIG,

    search: SEARCH_CONFIG,

    auth: AUTH_CONFIG,

    library: LIBRARY_CONFIG,

    ui: UI_CONFIG,

    routes: ROUTES,

    endpoints: API_ENDPOINTS,

});

export default CONFIG;
