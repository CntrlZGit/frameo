
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "./config.js";

/* Initial authentication state */

function createAuthState() {

    return {
        isAuthenticated: false,
        user: null,
        token: null,
        expiresAt: null,
    };
}

/* Initial user library */

function createLibraryState() {

    return {
        favorites: [],
        watchlist: [],
        ratings: [],
        preferences: null,
        isLoaded: false,
    };
}

/* Initial application state */

function createInitialState() {

    return {

        auth: createAuthState(),

        library: createLibraryState(),

        navigation: {
            currentRoute: ROUTES.HOME,
            previousRoute: null,
            params: {},
            query: {},
        },

        search: {
            query: "",
        },

        catalog: {
            genres: [],
            statistics: null,
            isLoaded: false,
        },

        assistant: {
            messages: [],
            resultMovies: [],
            resultMovieIds: [],
            resultVersion: null,
            isLoading: false,
        },

        ui: {
            isInitialized: false,
            isOnline: navigator.onLine,
            isLoading: false,
            activeModal: null,
        },

    };
}

/* State storage */

let state = createInitialState();
let assistantResultSequence = 0;

const listeners = new Set();

/* Internal state helpers */

function clone(value) {

    return structuredClone(value);
}

function validateObject(value, name) {

    if (
        value === null
        || typeof value !== "object"
        || Array.isArray(value)
    ) {
        throw new TypeError(
            `${name} must be an object.`
        );
    }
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
}

function validateCollection(items, name) {

    if (!Array.isArray(items)) {

        throw new TypeError(
            `${name} must be an array.`
        );
    }

    const identifiers = new Set();

    for (const item of items) {

        validateObject(item, "Collection item");
        validateMovieId(item.movie_id);

        if (identifiers.has(item.movie_id)) {

            throw new TypeError(
                `${name} contains duplicate movie IDs.`
            );
        }

        identifiers.add(item.movie_id);
    }
}

/* State notifications */

function notifyListeners(section) {

    for (const listener of [...listeners]) {

        try {

            listener(getState(), section);

        } catch (error) {

            console.error(
                "[FRAMEO] State listener failed."
            );
        }
    }
}

/* Section updates */

function updateSection(section, changes) {

    if (!Object.hasOwn(state, section)) {

        throw new Error(
            `Unknown state section: ${section}`
        );
    }

    validateObject(changes, "State changes");

    state = {
        ...state,
        [section]: {
            ...state[section],
            ...clone(changes),
        },
    };

    notifyListeners(section);
}

/* Public state access */

export function getState() {

    const snapshot = clone(state);

    // Session tokens are excluded from public snapshots.

    delete snapshot.auth.token;

    return snapshot;
}

export function subscribe(listener) {

    if (typeof listener !== "function") {

        throw new TypeError(
            "State listener must be a function."
        );
    }

    listeners.add(listener);

    return function unsubscribe() {

        listeners.delete(listener);
    };
}

/* ============================================================
   AUTHENTICATION STATE
   ============================================================ */

export function isAuthenticated() {

    if (
        !state.auth.isAuthenticated
        || !state.auth.token
        || !state.auth.user
    ) {
        return false;
    }

    const currentTime = Math.floor(
        Date.now() / 1000
    );

    return state.auth.expiresAt > currentTime;
}

export function getCurrentUser() {

    return isAuthenticated()
        ? clone(state.auth.user)
        : null;
}

export function getSessionToken() {

    return isAuthenticated()
        ? state.auth.token
        : null;
}

export function getSessionExpiration() {

    return isAuthenticated()
        ? state.auth.expiresAt
        : null;
}

export function setSession(session) {

    validateObject(session, "Session");
    validateObject(session.user, "Session user");

    const {
        user,
        token,
        expires_at: expiresAt,
    } = session;

    if (
        typeof token !== "string"
        || !/^[A-Za-z0-9_-]{43}$/.test(token)
    ) {
        throw new TypeError(
            "Invalid session token."
        );
    }

    if (
        !Number.isSafeInteger(user.user_id)
        || user.user_id < 1
    ) {
        throw new TypeError(
            "Invalid session user."
        );
    }

    const currentTime = Math.floor(
        Date.now() / 1000
    );

    if (
        !Number.isSafeInteger(expiresAt)
        || expiresAt <= currentTime
    ) {
        throw new TypeError(
            "Invalid session expiration."
        );
    }

    // Reset private data when establishing a new session.

    state = {

        ...state,

        auth: {
            isAuthenticated: true,
            user: clone(user),
            token,
            expiresAt,
        },

        library: createLibraryState(),

        assistant: {
            messages: [],
            resultMovies: [],
            resultMovieIds: [],
            resultVersion: null,
            isLoading: false,
        },
    };

    notifyListeners("auth");
}

export function updateCurrentUser(user) {

    validateObject(user, "User");

    if (!isAuthenticated()) {

        throw new Error(
            "No active user session."
        );
    }

    if (user.user_id !== state.auth.user.user_id) {

        throw new Error(
            "User does not match the active session."
        );
    }

    updateSection("auth", {
        user,
    });
}

export function clearSession() {

    state = {

        ...state,

        auth: createAuthState(),

        library: createLibraryState(),

        assistant: {
            messages: [],
            resultMovies: [],
            resultMovieIds: [],
            resultVersion: null,
            isLoading: false,
        },
    };

    notifyListeners("auth");
}

/* ============================================================
   USER LIBRARY STATE
   ============================================================ */

function requireAuthenticatedUser() {

    if (!isAuthenticated()) {

        throw new Error(
            "An active user session is required."
        );
    }
}

export function getLibrary() {

    return isAuthenticated()
        ? clone(state.library)
        : createLibraryState();
}

export function setLibrary(library) {

    requireAuthenticatedUser();
    validateObject(library, "Library");

    const {
        favorites,
        watchlist,
        ratings,
        preferences,
    } = library;

    validateCollection(favorites, "Favorites");
    validateCollection(watchlist, "Watchlist");
    validateCollection(ratings, "Ratings");
    validateObject(preferences, "Preferences");

    for (const rating of ratings) {

        validateRating(rating.rating);
    }

    updateSection("library", {
        favorites,
        watchlist,
        ratings,
        preferences,
        isLoaded: true,
    });
}

/* Favorites */

export function getFavorites() {

    return getLibrary().favorites;
}

export function isFavorite(movieId) {

    validateMovieId(movieId);

    return getFavorites().some(
        item => item.movie_id === movieId
    );
}

export function setFavorites(favorites) {

    requireAuthenticatedUser();
    validateCollection(favorites, "Favorites");

    updateSection("library", {
        favorites,
    });
}

export function addFavorite(entry) {

    requireAuthenticatedUser();
    validateObject(entry, "Favorite entry");
    validateMovieId(entry.movie_id);

    const favorites = state.library.favorites.filter(
        item => item.movie_id !== entry.movie_id
    );

    setFavorites([
        entry,
        ...favorites,
    ]);
}

export function removeFavorite(movieId) {

    requireAuthenticatedUser();
    validateMovieId(movieId);

    setFavorites(
        state.library.favorites.filter(
            item => item.movie_id !== movieId
        )
    );
}

/* Watchlist */

export function getWatchlist() {

    return getLibrary().watchlist;
}

export function isInWatchlist(movieId) {

    validateMovieId(movieId);

    return getWatchlist().some(
        item => item.movie_id === movieId
    );
}

export function setWatchlist(watchlist) {

    requireAuthenticatedUser();
    validateCollection(watchlist, "Watchlist");

    updateSection("library", {
        watchlist,
    });
}

export function addWatchlistMovie(entry) {

    requireAuthenticatedUser();
    validateObject(entry, "Watchlist entry");
    validateMovieId(entry.movie_id);

    const watchlist = state.library.watchlist.filter(
        item => item.movie_id !== entry.movie_id
    );

    setWatchlist([
        entry,
        ...watchlist,
    ]);
}

export function removeWatchlistMovie(movieId) {

    requireAuthenticatedUser();
    validateMovieId(movieId);

    setWatchlist(
        state.library.watchlist.filter(
            item => item.movie_id !== movieId
        )
    );
}

/* Personal ratings */

function validateRating(rating) {

    if (
        typeof rating !== "number"
        || !Number.isFinite(rating)
        || rating < 0.5
        || rating > 5
        || !Number.isInteger(rating * 2)
    ) {
        throw new TypeError(
            "Rating must be between 0.5 and 5 in half-star increments."
        );
    }
}

export function getRatings() {

    return getLibrary().ratings;
}

export function getMovieRating(movieId) {

    validateMovieId(movieId);

    return getRatings().find(
        item => item.movie_id === movieId
    ) ?? null;
}

export function setRatings(ratings) {

    requireAuthenticatedUser();
    validateCollection(ratings, "Ratings");

    for (const rating of ratings) {

        validateRating(rating.rating);
    }

    updateSection("library", {
        ratings,
    });
}

export function setMovieRating(entry) {

    requireAuthenticatedUser();
    validateObject(entry, "Rating entry");
    validateMovieId(entry.movie_id);
    validateRating(entry.rating);

    const ratings = state.library.ratings.filter(
        item => item.movie_id !== entry.movie_id
    );

    setRatings([
        entry,
        ...ratings,
    ]);
}

export function removeMovieRating(movieId) {

    requireAuthenticatedUser();
    validateMovieId(movieId);

    setRatings(
        state.library.ratings.filter(
            item => item.movie_id !== movieId
        )
    );
}

/* User preferences */

export function getPreferences() {

    return getLibrary().preferences;
}

export function setPreferences(preferences) {

    requireAuthenticatedUser();
    validateObject(preferences, "Preferences");

    updateSection("library", {
        preferences,
    });
}

/* Library statistics */

export function getLibraryStatistics() {

    const library = getLibrary();

    return {
        favorites: library.favorites.length,
        watchlist: library.watchlist.length,
        ratings: library.ratings.length,
    };
}

/* ============================================================
   NAVIGATION STATE
   ============================================================ */

export function getNavigation() {

    return clone(state.navigation);
}

export function setNavigation(
    route,
    params = {},
    query = {}
) {

    if (
        typeof route !== "string"
        || !route.startsWith("/")
    ) {
        throw new TypeError(
            "Invalid application route."
        );
    }

    validateObject(params, "Route parameters");
    validateObject(query, "Query parameters");

    updateSection("navigation", {

        previousRoute:
            state.navigation.currentRoute,

        currentRoute: route,

        params,

        query,

    });
}

/* ============================================================
   SEARCH STATE
   ============================================================ */

export function getSearchQuery() {

    return state.search.query;
}

export function setSearchQuery(query) {

    if (typeof query !== "string") {

        throw new TypeError(
            "Search query must be a string."
        );
    }

    updateSection("search", {
        query: query.trim(),
    });
}

export function clearSearchQuery() {

    setSearchQuery("");
}

/* ============================================================
   CATALOG STATE
   ============================================================ */

export function getCatalog() {

    return clone(state.catalog);
}

export function setCatalogGenres(genres) {

    if (!Array.isArray(genres)) {

        throw new TypeError(
            "Catalog genres must be an array."
        );
    }

    updateSection("catalog", {
        genres,
    });
}

export function setCatalogStatistics(statistics) {

    validateObject(
        statistics,
        "Catalog statistics"
    );

    updateSection("catalog", {
        statistics,
    });
}

export function setCatalogLoaded(isLoaded = true) {

    updateSection("catalog", {
        isLoaded: Boolean(isLoaded),
    });
}

/* ============================================================
   AI ASSISTANT STATE
   ============================================================ */

export function getAssistantState() {

    return clone(state.assistant);
}

export function addAssistantMessage(message) {

    validateObject(message, "Assistant message");

    if (
        !["user", "assistant"].includes(message.role)
        || typeof message.content !== "string"
        || !message.content.trim()
    ) {
        throw new TypeError(
            "Invalid assistant message."
        );
    }

    const entry = {
        role: message.role,
        content: message.content,
        createdAt: new Date().toISOString(),
    };

    // Keep a bounded conversation history in memory.

    const messages = [
        ...state.assistant.messages,
        entry,
    ].slice(-50);

    const update = { messages };
    if (message.role === "assistant") {
        update.resultMovieIds = [...new Set(
            (message.resultMovieIds ?? []).filter(
                id => Number.isSafeInteger(id) && id > 0
            )
        )].slice(0, 8);
        update.resultMovies = [];
        update.resultVersion = ++assistantResultSequence;
    }
    updateSection("assistant", update);
    return update.resultVersion ?? null;
}

export function setAssistantResultMovies(version, movies) {
    if (version === null || state.assistant.resultVersion !== version) {
        return false;
    }
    const byId = new Map(
        movies.map(movie => [movie.movie_id, movie])
    );
    updateSection("assistant", {
        resultMovies: state.assistant.resultMovieIds
            .filter(id => byId.has(id))
            .map(id => byId.get(id)),
    });
    return true;
}

export function setAssistantLoading(isLoading) {

    updateSection("assistant", {
        isLoading: Boolean(isLoading),
    });
}

export function clearAssistantHistory() {

    updateSection("assistant", {
        messages: [],
        resultMovies: [],
        resultMovieIds: [],
        resultVersion: null,
        isLoading: false,
    });
}

/* ============================================================
   INTERFACE STATE
   ============================================================ */

export function getUIState() {

    return clone(state.ui);
}

export function setInitialized(isInitialized = true) {

    updateSection("ui", {
        isInitialized: Boolean(isInitialized),
    });
}

export function setOnlineStatus(isOnline) {

    updateSection("ui", {
        isOnline: Boolean(isOnline),
    });
}

export function setLoading(isLoading) {

    updateSection("ui", {
        isLoading: Boolean(isLoading),
    });
}

export function setActiveModal(modalId = null) {

    if (
        modalId !== null
        && typeof modalId !== "string"
    ) {
        throw new TypeError(
            "Modal ID must be a string or null."
        );
    }

    updateSection("ui", {
        activeModal: modalId,
    });
}

/* ============================================================
   GLOBAL RESET
   ============================================================ */

export function resetState() {

    state = createInitialState();

    notifyListeners("reset");
}
