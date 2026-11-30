
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    APP_CONFIG,
    API_ENDPOINTS,
    ROUTES,
} from "./core/config.js";

import * as state from "./core/state.js";

import {
    apiGet,
    getAPIErrorMessage,
} from "./core/api.js";

import {
    registerRoute,
    startRouter,
    stopRouter,
    navigate,
    refreshRoute,
    getCurrentRoute,
    setBeforeNavigationHandler,
    setAfterNavigationHandler,
    setNavigationErrorHandler,
} from "./core/router.js";

import {
    verifySession,
    clearLocalAuthentication,
} from "./services/authService.js";

import {
    initializeNavigation,
    destroyNavigation,
    updateActiveNavigation,
} from "./components/navigation.js";

import {
    initializeHeader,
    destroyHeader,
    synchronizeHeaderSearch,
} from "./components/header.js";

import {
    initializeFooter,
    destroyFooter,
} from "./components/footer.js";

import {
    initializeToast,
    destroyToast,
    showSuccess,
    showWarning,
} from "./components/toast.js";

import {
    initializeModal,
    closeModal,
    destroyModal,
} from "./components/modal.js";

import {
    initializeMovieCollections,
    destroyMovieCollections,
    destroyMovieCollectionSystem,
} from "./components/movieCollection.js";

import {
    destroyHeroes,
} from "./components/hero.js";

import {
    createLoadingState,
} from "./components/loading.js";

import {
    createAPIErrorState,
    createErrorState,
} from "./components/states.js";

import {
    requireElement,
    replaceContent,
    setBusy,
    focusElement,
    scrollToTop,
    announce,
} from "./utils/dom.js";

/* PAGE MODULES */

import {
    renderHomePage,
} from "./pages/home.js";

import {
    renderExplorePage,
} from "./pages/explore.js";

import {
    renderMovieDetailsPage,
} from "./pages/movieDetails.js";

import {
    renderForYouPage,
} from "./pages/forYou.js";

import {
    renderAssistantPage,
} from "./pages/assistant.js";

import {
    renderFavoritesPage,
} from "./pages/favorites.js";

import {
    renderWatchlistPage,
} from "./pages/watchlist.js";

import {
    renderProfilePage,
} from "./pages/profile.js";

import {
    renderLoginPage,
} from "./pages/login.js";

import {
    renderRegisterPage,
} from "./pages/register.js";

import {
    renderNotFoundPage,
} from "./pages/notFound.js";

/* APPLICATION CONFIGURATION */

const SESSION_CHECK_INTERVAL = 60000;

const PROTECTED_ROUTES = new Set([
    ROUTES.FAVORITES,
    ROUTES.WATCHLIST,
    ROUTES.PROFILE,
]);

/* APPLICATION STATE */

let initialized = false;

let initializing = false;

let routesRegistered = false;

let main = null;

let sessionTimer = null;

let sessionCheckPending = false;

let unsubscribeState = null;

let previousAuthentication = false;

const eventCleanups = [];

/* ROUTE REGISTRATION */

function registerApplicationRoutes() {
    if (routesRegistered) {
        return;
    }

    registerRoute(
        ROUTES.HOME,
        renderHomePage,
        {
            title: "Home",
        }
    );

    registerRoute(
        ROUTES.EXPLORE,
        renderExplorePage,
        {
            title: "Explore",
        }
    );

    registerRoute(
        ROUTES.MOVIE_DETAILS,
        renderMovieDetailsPage,
        {
            title: "Movie details",
        }
    );

    registerRoute(
        ROUTES.FOR_YOU,
        renderForYouPage,
        {
            title: "For You",
        }
    );

    registerRoute(
        ROUTES.ASSISTANT,
        renderAssistantPage,
        {
            title: "AI Assistant",
        }
    );

    registerRoute(
        ROUTES.FAVORITES,
        renderFavoritesPage,
        {
            title: "Favorites",
            requiresAuth: true,
        }
    );

    registerRoute(
        ROUTES.WATCHLIST,
        renderWatchlistPage,
        {
            title: "Watchlist",
            requiresAuth: true,
        }
    );

    registerRoute(
        ROUTES.PROFILE,
        renderProfilePage,
        {
            title: "Profile",
            requiresAuth: true,
        }
    );

    registerRoute(
        ROUTES.LOGIN,
        renderLoginPage,
        {
            title: "Sign in",
            guestOnly: true,
        }
    );

    registerRoute(
        ROUTES.REGISTER,
        renderRegisterPage,
        {
            title: "Create account",
            guestOnly: true,
        }
    );

    registerRoute(
        ROUTES.NOT_FOUND,
        renderNotFoundPage,
        {
            title: "Page not found",
        }
    );

    routesRegistered = true;
}

/* COMPONENT INITIALIZATION */

function initializeComponents() {
    initializeToast();

    initializeModal();

    initializeNavigation();

    initializeHeader();

    initializeFooter();

    initializeMovieCollections();
}

/* NAVIGATION LIFECYCLE */

function beforeNavigation() {
    closeModal(false);

    destroyHeroes(main);

    destroyMovieCollections(main);

    state.setLoading(true);

    setBusy(main, true);

    replaceContent(
        main,

        createLoadingState({
            title: "Loading FRAMEO",
            message: "Preparing your cinematic experience.",
        })
    );

    scrollToTop();
}

function afterNavigation(context = {}) {
    if (
        context.signal?.aborted
        || (
            typeof context.isCurrent === "function"
            && !context.isCurrent()
        )
    ) {
        return;
    }

    const route = getCurrentRoute();

    updateActiveNavigation(route?.route);

    synchronizeHeaderSearch(route);

    setBusy(main, false);

    state.setLoading(false);

    focusElement(main);

    announce(
        route?.title
            ? `${route.title} loaded`
            : "Page loaded"
    );
}

function handleNavigationError(error, context = {}) {
    if (
        error?.name === "AbortError"
        || context.signal?.aborted
    ) {
        return;
    }

    if (
        typeof context.isCurrent === "function"
        && !context.isCurrent()
    ) {
        return;
    }

    destroyHeroes(main);

    destroyMovieCollections(main);

    replaceContent(
        main,

        createAPIErrorState(error, {
            onRetry: refreshRoute,
        })
    );

    setBusy(main, false);

    state.setLoading(false);

    focusElement(main);
}

function initializeRouter() {
    registerApplicationRoutes();

    setBeforeNavigationHandler(beforeNavigation);

    setAfterNavigationHandler(afterNavigation);

    setNavigationErrorHandler(handleNavigationError);

    startRouter();
}

/* CONNECTION MANAGEMENT */

function handleOffline() {
    state.setOnlineStatus(false);

    showWarning(
        "You are offline. Some features may be unavailable.",
        {
            title: "Connection lost",
        }
    );
}

function handleOnline() {
    state.setOnlineStatus(true);

    showSuccess(
        "Your internet connection has been restored.",
        {
            title: "Back online",
        }
    );
}

/* SESSION MANAGEMENT */

async function checkSession() {
    if (sessionCheckPending) {
        return;
    }

    if (!state.isAuthenticated()) {
        if (previousAuthentication) {
            clearLocalAuthentication();
        }

        return;
    }

    if (!navigator.onLine) {
        return;
    }

    const expectedToken = state.getSessionToken();

    sessionCheckPending = true;

    try {
        await verifySession();

    } catch (error) {
        if (
            error?.name !== "AbortError"
            && state.getSessionToken() === expectedToken
            && APP_CONFIG.isDevelopment
        ) {
            console.warn(
                "[FRAMEO] Session verification unavailable."
            );
        }

    } finally {
        sessionCheckPending = false;
    }
}

function handleVisibilityChange() {
    if (document.visibilityState === "visible") {
        void checkSession();
    }
}

function handleAuthenticationChange(snapshot, section) {
    if (section !== "auth") {
        return;
    }

    const authenticated = state.isAuthenticated();

    const wasAuthenticated = previousAuthentication;

    previousAuthentication = authenticated;

    if (!wasAuthenticated || authenticated) {
        return;
    }

    // Remove private content when the session is lost.

    const route = getCurrentRoute();

    if (PROTECTED_ROUTES.has(route?.route)) {
        closeModal(false);

        destroyHeroes(main);

        destroyMovieCollections(main);

        replaceContent(main);

        navigate(ROUTES.LOGIN, {
            replace: true,
            query: {
                redirect: route.path ?? ROUTES.PROFILE,
            },
        });

        return;
    }

    // Refresh public pages that contain personalized information.

    if (
        route?.route === ROUTES.HOME
        || route?.route === ROUTES.FOR_YOU
        || route?.route === ROUTES.MOVIE_DETAILS
        || route?.route === ROUTES.ASSISTANT
    ) {
        void refreshRoute();
    }
}

/* APPLICATION EVENTS */

function addEvent(target, name, handler) {
    target.addEventListener(name, handler);

    eventCleanups.push(() => {
        target.removeEventListener(name, handler);
    });
}

function registerApplicationEvents() {
    addEvent(window, "online", handleOnline);

    addEvent(window, "offline", handleOffline);

    addEvent(
        document,
        "visibilitychange",
        handleVisibilityChange
    );

    previousAuthentication = state.isAuthenticated();

    unsubscribeState = state.subscribe(
        handleAuthenticationChange
    );

    sessionTimer = window.setInterval(
        () => {
            void checkSession();
        },
        SESSION_CHECK_INTERVAL
    );
}

/* BACKEND AVAILABILITY */

async function checkBackend() {
    try {
        await apiGet(API_ENDPOINTS.HEALTH, {
            timeout: 5000,
        });

        return true;

    } catch {
        return false;
    }
}

/* APPLICATION INITIALIZATION */

export async function initializeApp() {
    if (initialized || initializing) {
        return;
    }

    initializing = true;

    try {
        main = requireElement("#main-content");

        state.setOnlineStatus(navigator.onLine);

        state.setLoading(true);

        initializeComponents();

        registerApplicationEvents();

        initialized = true;

        state.setInitialized(true);

        initializeRouter();

        // Check backend availability without blocking navigation.

        void checkBackend().then(available => {
            if (!available && initialized) {
                showWarning(
                    "The FRAMEO backend could not be reached.",
                    {
                        title: "Backend unavailable",
                    }
                );
            }
        });

        if (APP_CONFIG.isDevelopment) {
            console.info(
                `[FRAMEO] ${APP_CONFIG.name} `
                + `v${APP_CONFIG.version} initialized.`
            );

            console.info(
                "[FRAMEO] Developed by CntrlZ"
            );
        }

    } catch (error) {
        initialized = false;

        state.setInitialized(false);

        state.setLoading(false);

        if (main) {
            replaceContent(
                main,

                createErrorState({
                    title: "FRAMEO could not start",

                    message: getAPIErrorMessage(error),

                    onRetry: () => {
                        window.location.reload();
                    },

                    showHomeLink: false,
                })
            );

            setBusy(main, false);
        }

        console.error(
            "[FRAMEO] Application initialization failed.",
            error
        );

    } finally {
        initializing = false;
    }
}

/* APPLICATION CLEANUP */

export function destroyApp() {
    stopRouter();

    destroyHeroes();

    destroyMovieCollectionSystem();

    destroyModal();

    destroyNavigation();

    destroyHeader();

    destroyFooter();

    destroyToast();

    unsubscribeState?.();

    unsubscribeState = null;

    if (sessionTimer !== null) {
        window.clearInterval(sessionTimer);
        sessionTimer = null;
    }

    for (const cleanup of eventCleanups.splice(0)) {
        cleanup();
    }

    clearLocalAuthentication();

    state.setInitialized(false);

    state.setLoading(false);

    initialized = false;

    initializing = false;
}

/* APPLICATION ENTRY POINT */

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",

        () => {
            void initializeApp();
        },

        { once: true }
    );

} else {
    void initializeApp();
}
