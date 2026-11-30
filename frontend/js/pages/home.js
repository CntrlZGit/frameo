
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    APP_CONFIG,
    ROUTES,
    MOVIE_CONFIG,
} from "../core/config.js";

import {
    isAuthenticated,
    getCurrentUser,
    getSessionToken,
} from "../core/state.js";

import {
    buildRoute,
    refreshRoute,
} from "../core/router.js";

import {
    getHomeCollections,
} from "../services/movieService.js";

import {
    getPersonalizedRecommendations,
    getPopularityRecommendations,
} from "../services/recommendationService.js";

import {
    ensureLibraryLoaded,
} from "../services/userService.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    createHero,
    activateHero,
    destroyHeroes,
} from "../components/hero.js";

import {
    createMovieRow,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createHeroSkeleton,
    createMovieCollectionSkeleton,
} from "../components/loading.js";

import {
    createAPIErrorState,
    createUnavailableState,
    createAlert,
} from "../components/states.js";

/* ============================================================
   PAGE CONFIGURATION
   ============================================================ */

const HOME_COLLECTION_SIZE =
    MOVIE_CONFIG.homeCollectionSize;

/* ============================================================
   WELCOME SECTION
   ============================================================ */

function createWelcomeSection() {

    const user = getCurrentUser();

    const authenticated =
        isAuthenticated() && user;

    const title = authenticated

        ? `Welcome back, ${user.display_name || user.username}`

        : `Welcome to ${APP_CONFIG.name}`;

    const description = authenticated

        ? "Discover more movies and explore recommendations tailored to your taste."

        : "Discover your next favorite movie through intelligent recommendations.";

    return createElement(

        "header",

        {

            className: "home-welcome",

            children: [

                createElement(

                    "h1",

                    {

                        className: "home-welcome-title",

                        text: title,

                    }
                ),

                createElement(

                    "p",

                    {

                        className: "page-description",

                        text: description,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   AI ASSISTANT BANNER
   ============================================================ */

function createAIBanner() {

    return createElement(

        "section",

        {

            className: "ai-banner",

            children: [

                createElement(

                    "div",

                    {

                        className: "ai-banner-icon",

                        children: [

                            createIcon(

                                "sparkles",

                                {
                                    size: 32,
                                }
                            ),

                        ],

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "ai-banner-content",

                        children: [

                            createElement(

                                "h2",

                                {

                                    className: "ai-banner-title",

                                    text: "Discover movies with AI",

                                }
                            ),

                            createElement(

                                "p",

                                {

                                    className:
                                        "ai-banner-description",

                                    text:
                                        "Tell FRAMEO AI what you feel "
                                        + "like watching and discover "
                                        + "movies that match your mood.",

                                }
                            ),

                        ],

                    }
                ),

                createElement(

                    "a",

                    {

                        className: "btn btn-accent",

                        attributes: {

                            href:
                                buildRoute(ROUTES.ASSISTANT),

                        },

                        children: [

                            createIcon(

                                "message",

                                {
                                    size: 20,
                                }
                            ),

                            createElement(

                                "span",

                                {
                                    text: "Ask FRAMEO AI",
                                }
                            ),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   GUEST PERSONALIZATION BANNER
   ============================================================ */

function createGuestBanner() {

    return createElement(

        "section",

        {

            className: "panel",

            children: [

                createElement(

                    "h2",

                    {

                        className: "panel-title",

                        text: "Make FRAMEO yours",

                    }
                ),

                createElement(

                    "p",

                    {

                        className: "panel-description",

                        text:
                            "Create your personal movie collection, "
                            + "save favorites, build a watchlist "
                            + "and receive personalized recommendations.",

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "btn-group",

                        children: [

                            createElement(

                                "a",

                                {

                                    className: "btn btn-primary",

                                    attributes: {

                                        href: buildRoute(
                                            ROUTES.REGISTER
                                        ),

                                    },

                                    text: "Create account",

                                }
                            ),

                            createElement(

                                "a",

                                {

                                    className: "btn btn-secondary",

                                    attributes: {

                                        href: buildRoute(
                                            ROUTES.LOGIN
                                        ),

                                    },

                                    text: "Sign in",

                                }
                            ),

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   COLLECTION LOADING SECTION
   ============================================================ */

function createCollectionLoadingSection(title) {

    return createElement(

        "section",

        {

            className: "content-section",

            children: [

                createElement(

                    "header",

                    {

                        className: "section-header",

                        children: [

                            createElement(

                                "h2",

                                {

                                    className: "section-title",

                                    text: title,

                                }
                            ),

                        ],

                    }
                ),

                createMovieCollectionSkeleton({

                    count: 6,

                    horizontal: true,

                    label: `Loading ${title.toLowerCase()}`,

                }),

            ],

        }
    );
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createHomeLayout() {

    const heroContainer =
        createElement("div");

    const popularContainer =
        createElement("div");

    const recommendationsContainer =
        createElement("div");

    const topRatedContainer =
        createElement("div");

    const noticeContainer =
        createElement("div");

    const accountContainer =
        createElement("div");

    const page = createElement(

        "div",

        {

            className: "page-container home-page page-enter",

            children: [

                createWelcomeSection(),

                noticeContainer,

                heroContainer,

                popularContainer,

                createAIBanner(),

                recommendationsContainer,

                topRatedContainer,

                accountContainer,

            ],

        }
    );

    replaceContent(

        heroContainer,

        createHeroSkeleton()
    );

    replaceContent(

        popularContainer,

        createCollectionLoadingSection(
            "Popular movies"
        )
    );

    replaceContent(

        recommendationsContainer,

        createCollectionLoadingSection(

            isAuthenticated()

                ? "Recommended for you"

                : "Recommended movies"
        )
    );

    replaceContent(

        topRatedContainer,

        createCollectionLoadingSection(
            "Top rated movies"
        )
    );

    if (!isAuthenticated()) {

        replaceContent(

            accountContainer,

            createGuestBanner()
        );
    }

    return {

        page,

        heroContainer,

        popularContainer,

        recommendationsContainer,

        topRatedContainer,

        noticeContainer,

        accountContainer,

    };
}

/* ============================================================
   PAGE LIFECYCLE PROTECTION
   ============================================================ */

function isPageCurrent(context, page) {

    if (
        context.signal?.aborted
        || !page.isConnected
    ) {

        return false;
    }

    if (
        typeof context.isCurrent === "function"
        && !context.isCurrent()
    ) {

        return false;
    }

    return true;
}

/* ============================================================
   MOVIE COLLECTION RENDERING
   ============================================================ */

function renderCollection(

    container,

    movies,

    {

        title,

        viewAllRoute = ROUTES.EXPLORE,

        showRecommendation = false,

        signal = null,

    } = {}

) {

    destroyMovieCollections(container);

    const collection = createMovieRow(

        movies,

        {

            title,

            viewAllRoute,

            showRecommendation,

            signal,

        }
    );

    replaceContent(

        container,

        collection
    );

    activateMovieCollections(container);
}

/* ============================================================
   FEATURED MOVIE RENDERING
   ============================================================ */

function renderFeaturedMovies(

    container,

    movies,

    signal

) {

    destroyHeroes(container);

    const hero = createHero(

        movies,

        {
            signal,
        }
    );

    if (!hero) {

        replaceContent(

            container,

            createUnavailableState({

                title: "Featured movies unavailable",

                message:
                    "Explore the catalog to discover more movies.",

            })
        );

        return;
    }

    replaceContent(container, hero);

    // Prioritize featured artwork before collection artwork.

    activateHero(hero);
}

/* ============================================================
   HOME CATALOG LOADING
   ============================================================ */

async function loadHomeCatalog(

    layout,

    context

) {

    const signal = context.signal ?? null;

    try {

        const collections =
            await getHomeCollections({

                limit: HOME_COLLECTION_SIZE,

                signal,

            });

        if (
            !isPageCurrent(
                context,
                layout.page
            )
        ) {

            return;
        }

        renderFeaturedMovies(

            layout.heroContainer,

            collections.featured,

            signal
        );

        if (collections.availability.popular) {

            renderCollection(

                layout.popularContainer,

                collections.popular,

                {

                    title: "Popular movies",

                    signal,

                }
            );

        } else {

            replaceContent(

                layout.popularContainer,

                createUnavailableState({

                    title: "Popular movies unavailable",

                    message:
                        "This collection could not be loaded.",

                    onRetry: refreshRoute,

                })
            );
        }

        if (collections.availability.topRated) {

            renderCollection(

                layout.topRatedContainer,

                collections.topRated,

                {

                    title: "Top rated movies",

                    signal,

                }
            );

        } else {

            replaceContent(

                layout.topRatedContainer,

                createUnavailableState({

                    title: "Top rated movies unavailable",

                    message:
                        "This collection could not be loaded.",

                    onRetry: refreshRoute,

                })
            );
        }

    } catch (error) {

        if (
            error?.name === "AbortError"
            || !isPageCurrent(
                context,
                layout.page
            )
        ) {

            return;
        }

        replaceContent(

            layout.heroContainer,

            createAPIErrorState(

                error,

                {
                    onRetry: refreshRoute,
                }
            )
        );

        replaceContent(
            layout.popularContainer
        );

        replaceContent(
            layout.topRatedContainer
        );
    }
}

/* ============================================================
   HOME RECOMMENDATIONS
   ============================================================ */

async function loadHomeRecommendations(

    layout,

    context

) {

    const signal =
        context.signal ?? null;

    const expectedToken =
        getSessionToken();

    const authenticated =
        isAuthenticated();

    try {

        const response = authenticated

            ? await getPersonalizedRecommendations({

                limit: HOME_COLLECTION_SIZE,

                signal,

            })

            : await getPopularityRecommendations({

                limit: HOME_COLLECTION_SIZE,

                signal,

            });

        if (
            !isPageCurrent(context, layout.page)
            || getSessionToken() !== expectedToken
        ) {

            return;
        }

        renderCollection(

            layout.recommendationsContainer,

            response.items,

            {

                title: authenticated

                    ? "Recommended for you"

                    : "Recommended movies",

                viewAllRoute: authenticated

                    ? ROUTES.FOR_YOU

                    : ROUTES.EXPLORE,

                showRecommendation: true,

                signal,

            }
        );

    } catch (error) {

        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || getSessionToken() !== expectedToken
        ) {

            return;
        }

        replaceContent(

            layout.recommendationsContainer,

            createUnavailableState({

                title: "Recommendations unavailable",

                message:
                    "You can still discover movies "
                    + "through the catalog.",

                onRetry: refreshRoute,

            })
        );
    }
}

/* ============================================================
   PERSONAL LIBRARY SYNCHRONIZATION
   ============================================================ */

async function synchronizeHomeLibrary(

    layout,

    context

) {

    if (!isAuthenticated()) {

        return;
    }

    const expectedToken =
        getSessionToken();

    try {

        await ensureLibraryLoaded({

            signal: context.signal ?? null,

        });

    } catch (error) {

        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || getSessionToken() !== expectedToken
        ) {

            return;
        }

        replaceContent(

            layout.noticeContainer,

            createAlert({

                variant: "warning",

                title: "Library synchronization unavailable",

                message:
                    "Your personal movie collection "
                    + "could not be loaded. "
                    + "You can continue exploring the catalog.",

            })
        );
    }
}

/* ============================================================
   PUBLIC HOME PAGE HANDLER
   ============================================================ */

export async function renderHomePage(

    context = {}

) {

    context.signal?.throwIfAborted();

    const main =
        requireElement("#main-content");

    destroyHeroes(main);

    destroyMovieCollections(main);

    const layout =
        createHomeLayout();

    setBusy(main, true);

    replaceContent(

        main,

        layout.page
    );

    try {

        // Load independent home sections concurrently.

        await Promise.all([

            loadHomeCatalog(

                layout,

                context
            ),

            loadHomeRecommendations(

                layout,

                context
            ),

            synchronizeHomeLibrary(

                layout,

                context
            ),

        ]);

    } finally {

        if (
            isPageCurrent(

                context,

                layout.page
            )
        ) {

            setBusy(main, false);
        }
    }

    return layout.page;
}

/* ============================================================
   PUBLIC HOME PAGE MODULE
   ============================================================ */

export const homePage = Object.freeze({

    render: renderHomePage,

});

export default homePage;
