
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { APP_CONFIG, ROUTES } from "./config.js";

import {
    isAuthenticated,
    setNavigation,
} from "./state.js";

/* Router storage */

const registeredRoutes = new Map();

let isStarted = false;
let activeRoute = null;
let activeController = null;
let navigationVersion = 0;

let beforeNavigationHandler = null;
let afterNavigationHandler = null;
let navigationErrorHandler = null;

/* ============================================================
   ROUTE VALIDATION
   ============================================================ */

function validateRoutePath(path) {

    if (
        typeof path !== "string"
        || !path.startsWith("/")
        || path.startsWith("//")
        || path.includes("\\")
        || path.includes("#")
        || path.includes("?")
    ) {
        throw new TypeError(
            "Invalid route path."
        );
    }
}

function normalizePath(path) {

    validateRoutePath(path);

    const normalized = path.replace(
        /\/+$/,
        ""
    );

    return normalized || "/";
}

function escapeRegularExpression(value) {

    return value.replace(
        /[.*+?^${}()|[\]\\]/g,
        "\\$&"
    );
}

/* ============================================================
   ROUTE PATTERN COMPILATION
   ============================================================ */

function compileRoutePattern(path) {

    const parameterNames = [];

    const segments = path
        .split("/")
        .filter(Boolean);

    const patternSegments = segments.map(
        segment => {

            if (segment.startsWith(":")) {

                const parameterName = segment.slice(1);

                if (
                    !/^[A-Za-z][A-Za-z0-9_]*$/.test(
                        parameterName
                    )
                ) {
                    throw new TypeError(
                        "Invalid route parameter."
                    );
                }

                if (
                    parameterNames.includes(parameterName)
                ) {
                    throw new TypeError(
                        "Duplicate route parameter."
                    );
                }

                parameterNames.push(parameterName);

                return "([^/]+)";
            }

            return escapeRegularExpression(segment);
        }
    );

    const pattern = new RegExp(
        `^/${patternSegments.join("/")}$`
    );

    return {
        pattern,
        parameterNames,
    };
}

/* ============================================================
   ROUTE REGISTRATION
   ============================================================ */

export function registerRoute(
    path,
    handler,
    options = {}
) {

    const normalizedPath = normalizePath(path);

    if (typeof handler !== "function") {

        throw new TypeError(
            "Route handler must be a function."
        );
    }

    if (registeredRoutes.has(normalizedPath)) {

        throw new Error(
            `Route already registered: ${normalizedPath}`
        );
    }

    const {
        title = APP_CONFIG.name,
        requiresAuth = false,
        guestOnly = false,
    } = options;

    if (requiresAuth && guestOnly) {

        throw new TypeError(
            "A route cannot require authentication and be guest-only."
        );
    }

    const {
        pattern,
        parameterNames,
    } = compileRoutePattern(normalizedPath);

    registeredRoutes.set(normalizedPath, {

        path: normalizedPath,

        handler,

        title,

        requiresAuth: Boolean(requiresAuth),

        guestOnly: Boolean(guestOnly),

        pattern,

        parameterNames,

    });
}

export function getRegisteredRoutes() {

    return [...registeredRoutes.values()].map(
        route => ({
            path: route.path,
            title: route.title,
            requiresAuth: route.requiresAuth,
            guestOnly: route.guestOnly,
        })
    );
}

/* ============================================================
   QUERY PARAMETERS
   ============================================================ */

function parseQuery(queryString = "") {

    const searchParams = new URLSearchParams(
        queryString
    );

    return Object.fromEntries(
        searchParams.entries()
    );
}

function buildQuery(query = {}) {

    if (
        query === null
        || typeof query !== "object"
        || Array.isArray(query)
    ) {
        throw new TypeError(
            "Query parameters must be an object."
        );
    }

    const searchParams = new URLSearchParams();

    for (const [key, value] of Object.entries(query)) {

        if (
            value === null
            || value === undefined
            || value === ""
        ) {
            continue;
        }

        if (
            !["string", "number", "boolean"].includes(
                typeof value
            )
        ) {
            throw new TypeError(
                "Invalid query parameter value."
            );
        }

        if (
            typeof value === "number"
            && !Number.isFinite(value)
        ) {
            throw new TypeError(
                "Invalid numeric query parameter."
            );
        }

        searchParams.set(
            key,
            String(value)
        );
    }

    const queryString = searchParams.toString();

    return queryString
        ? `?${queryString}`
        : "";
}

/* ============================================================
   LOCATION PARSING
   ============================================================ */

function parseLocation() {

    const rawHash = window.location.hash.slice(1);

    const location = rawHash || ROUTES.HOME;

    const queryIndex = location.indexOf("?");

    const rawPath = queryIndex === -1
        ? location
        : location.slice(0, queryIndex);

    const queryString = queryIndex === -1
        ? ""
        : location.slice(queryIndex + 1);

    let path;

    try {

        path = normalizePath(rawPath);

    } catch {

        path = ROUTES.NOT_FOUND;
    }

    return {
        path,
        query: parseQuery(queryString),
    };
}

/* ============================================================
   ROUTE MATCHING
   ============================================================ */

function decodeRouteParameter(value) {

    try {

        const decoded = decodeURIComponent(value);

        if (
            !decoded
            || decoded.includes("/")
            || decoded.includes("\\")
        ) {
            return null;
        }

        return decoded;

    } catch {

        return null;
    }
}

function matchRoute(path) {

    // Exact routes take priority over dynamic routes.

    const exactRoute = registeredRoutes.get(path);

    if (
        exactRoute
        && exactRoute.parameterNames.length === 0
    ) {
        return {
            route: exactRoute,
            params: {},
        };
    }

    for (const route of registeredRoutes.values()) {

        if (route.parameterNames.length === 0) {

            continue;
        }

        const match = path.match(route.pattern);

        if (!match) {

            continue;
        }

        const parameterEntries = [];

        for (
            let index = 0;
            index < route.parameterNames.length;
            index += 1
        ) {

            const parameterName =
                route.parameterNames[index];

            const value = decodeRouteParameter(
                match[index + 1]
            );

            if (value === null) {

                return null;
            }

            parameterEntries.push([
                parameterName,
                value,
            ]);
        }

        return {
            route,
            params: Object.fromEntries(
                parameterEntries
            ),
        };
    }

    return null;
}

/* ============================================================
   URL GENERATION
   ============================================================ */

export function buildRoute(
    path,
    params = {},
    query = {}
) {

    const normalizedPath = normalizePath(path);

    const resolvedPath = normalizedPath.replace(

        /:([A-Za-z][A-Za-z0-9_]*)/g,

        (_, parameterName) => {

            if (
                !Object.hasOwn(params, parameterName)
            ) {
                throw new Error(
                    `Missing route parameter: ${parameterName}`
                );
            }

            const value = params[parameterName];

            if (
                !["string", "number"].includes(
                    typeof value
                )
            ) {
                throw new TypeError(
                    "Invalid route parameter value."
                );
            }

            const stringValue = String(value);

            if (
                !stringValue
                || stringValue.includes("/")
                || stringValue.includes("\\")
            ) {
                throw new TypeError(
                    "Invalid route parameter value."
                );
            }

            return encodeURIComponent(stringValue);
        }
    );

    return `#${resolvedPath}${buildQuery(query)}`;
}

export function buildMovieRoute(movieId) {

    if (
        !Number.isSafeInteger(movieId)
        || movieId < 1
    ) {
        throw new TypeError(
            "Movie ID must be a positive safe integer."
        );
    }

    return buildRoute(
        ROUTES.MOVIE_DETAILS,
        { movieId }
    );
}

/* ============================================================
   NAVIGATION
   ============================================================ */

export function navigate(
    path,
    {
        params = {},
        query = {},
        replace = false,
    } = {}
) {

    const target = buildRoute(
        path,
        params,
        query
    );

    if (window.location.hash === target) {

        return;
    }

    if (replace) {

        window.history.replaceState(
            null,
            "",
            target
        );

        if (isStarted) {

            void resolveRoute();
        }

        return;
    }

    window.location.hash = target;
}

export function navigateToMovie(movieId) {

    if (
        !Number.isSafeInteger(movieId)
        || movieId < 1
    ) {
        throw new TypeError(
            "Movie ID must be a positive safe integer."
        );
    }

    navigate(
        ROUTES.MOVIE_DETAILS,
        {
            params: { movieId },
        }
    );
}

export function navigateToSearch(query) {

    if (typeof query !== "string") {

        throw new TypeError(
            "Search query must be a string."
        );
    }

    navigate(
        ROUTES.EXPLORE,
        {
            query: {
                query: query.trim(),
            },
        }
    );
}

export function getCurrentRoute() {

    return activeRoute
        ? structuredClone(activeRoute)
        : null;
}

/* ============================================================
   AUTHENTICATION REDIRECTS
   ============================================================ */

function getSafeRedirectTarget(target) {

    if (
        typeof target !== "string"
        || !target.startsWith("/")
        || target.startsWith("//")
        || target.includes("\\")
        || target.includes("#")
    ) {
        return null;
    }

    const queryIndex = target.indexOf("?");

    const rawPath = queryIndex === -1
        ? target
        : target.slice(0, queryIndex);

    const queryString = queryIndex === -1
        ? ""
        : target.slice(queryIndex + 1);

    let path;

    try {

        path = normalizePath(rawPath);

    } catch {

        return null;
    }

    const matched = matchRoute(path);

    if (
        !matched
        || matched.route.guestOnly
        || path === ROUTES.NOT_FOUND
    ) {
        return null;
    }

    return {
        path,
        query: parseQuery(queryString),
    };
}

export function redirectAfterLogin(target = null) {

    const safeTarget = getSafeRedirectTarget(target);

    if (safeTarget) {

        navigate(
            safeTarget.path,
            {
                query: safeTarget.query,
                replace: true,
            }
        );

        return;
    }

    navigate(
        ROUTES.HOME,
        { replace: true }
    );
}

/* ============================================================
   NAVIGATION LIFECYCLE
   ============================================================ */

function validateLifecycleHandler(handler) {

    if (
        handler !== null
        && typeof handler !== "function"
    ) {
        throw new TypeError(
            "Lifecycle handler must be a function or null."
        );
    }
}

export function setBeforeNavigationHandler(handler) {

    validateLifecycleHandler(handler);

    beforeNavigationHandler = handler;
}

export function setAfterNavigationHandler(handler) {

    validateLifecycleHandler(handler);

    afterNavigationHandler = handler;
}

export function setNavigationErrorHandler(handler) {

    validateLifecycleHandler(handler);

    navigationErrorHandler = handler;
}

/* ============================================================
   ROUTE RESOLUTION
   ============================================================ */

async function resolveRoute() {

    if (!isStarted) {

        return;
    }

    // Cancel work associated with the previous navigation.

    activeController?.abort();

    const controller = new AbortController();

    activeController = controller;

    const version = ++navigationVersion;

    const { signal } = controller;

    const isCurrent = () => (
        isStarted
        && version === navigationVersion
        && !signal.aborted
    );

    const { path, query } = parseLocation();

    let matched = matchRoute(path);

    const requestedPath = path;

    if (!matched) {

        matched = matchRoute(
            ROUTES.NOT_FOUND
        );
    }

    if (!matched) {

        console.error(
            "[FRAMEO] No fallback route is registered."
        );

        return;
    }

    const { route, params } = matched;

    /* Authentication guards */

    if (
        route.requiresAuth
        && !isAuthenticated()
    ) {

        navigate(
            ROUTES.LOGIN,
            {
                query: {
                    redirect:
                        requestedPath + buildQuery(query),
                },
                replace: true,
            }
        );

        return;
    }

    if (
        route.guestOnly
        && isAuthenticated()
    ) {

        redirectAfterLogin(query.redirect);

        return;
    }

    const previousRoute = getCurrentRoute();

    const context = {

        path: requestedPath,

        route: route.path,

        params,

        query,

        previousRoute,

        signal,

        isCurrent,

    };

    try {

        if (beforeNavigationHandler) {

            await beforeNavigationHandler(context);
        }

        if (!isCurrent()) {

            return;
        }

        activeRoute = {

            path: requestedPath,

            route: route.path,

            params: structuredClone(params),

            query: structuredClone(query),

            title: route.title,

        };

        setNavigation(
            route.path,
            params,
            query
        );

        if (!isCurrent()) {

            return;
        }

        document.title = route.path === ROUTES.HOME

            ? `${APP_CONFIG.name} — ${APP_CONFIG.tagline}`

            : `${route.title} | ${APP_CONFIG.name}`;

        /* Execute the registered page handler */

        await route.handler(context);

        if (!isCurrent()) {

            return;
        }

        if (afterNavigationHandler) {

            await afterNavigationHandler(context);
        }

    } catch (error) {

        if (
            !isCurrent()
            || error?.name === "AbortError"
        ) {
            return;
        }

        if (navigationErrorHandler) {

            try {

                await navigationErrorHandler(
                    error,
                    context
                );

            } catch {

                console.error(
                    "[FRAMEO] Navigation error handler failed."
                );
            }

        } else {

            console.error(
                "[FRAMEO] Page navigation failed."
            );
        }
    }
}

/* ============================================================
   ROUTER EVENTS
   ============================================================ */

function handleHashChange() {

    void resolveRoute();
}

function handleSkipLink(event) {

    const link = event.target instanceof Element

        ? event.target.closest(".skip-link")

        : null;

    if (!link) {

        return;
    }

    const mainContent = document.getElementById(
        "main-content"
    );

    if (!mainContent) {

        return;
    }

    // Preserve the current hash-based application route.

    event.preventDefault();

    mainContent.focus();

    mainContent.scrollIntoView({
        block: "start",
    });
}

/* ============================================================
   ROUTER INITIALIZATION
   ============================================================ */

export function startRouter() {

    if (isStarted) {

        return;
    }

    if (
        !registeredRoutes.has(ROUTES.HOME)
        || !registeredRoutes.has(ROUTES.NOT_FOUND)
    ) {
        throw new Error(
            "Home and not-found routes must be registered."
        );
    }

    const hasProtectedRoutes =
        [...registeredRoutes.values()].some(
            route => route.requiresAuth
        );

    if (
        hasProtectedRoutes
        && !registeredRoutes.has(ROUTES.LOGIN)
    ) {
        throw new Error(
            "Protected routes require a login route."
        );
    }

    isStarted = true;

    window.addEventListener(
        "hashchange",
        handleHashChange
    );

    document.addEventListener(
        "click",
        handleSkipLink
    );

    if (!window.location.hash) {

        window.history.replaceState(
            null,
            "",
            buildRoute(ROUTES.HOME)
        );
    }

    return resolveRoute();
}

/* ============================================================
   ROUTER CLEANUP
   ============================================================ */

export function stopRouter() {

    if (!isStarted) {

        return;
    }

    isStarted = false;

    navigationVersion += 1;

    activeController?.abort();

    activeController = null;

    activeRoute = null;

    window.removeEventListener(
        "hashchange",
        handleHashChange
    );

    document.removeEventListener(
        "click",
        handleSkipLink
    );
}

export function refreshRoute() {

    if (!isStarted) {

        throw new Error(
            "Router has not been started."
        );
    }

    return resolveRoute();
}
