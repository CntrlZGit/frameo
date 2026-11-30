
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "../core/config.js";

import {
    isAuthenticated,
    subscribe,
} from "../core/state.js";

import {
    buildRoute,
    getCurrentRoute,
} from "../core/router.js";

import {
    createElement,
    createFragment,
    replaceContent,
    requireElement,
    setVisibility,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

/* ============================================================
   NAVIGATION CONFIGURATION
   ============================================================ */

const NAVIGATION_SECTIONS = [

    {
        title: "Discover",

        items: [

            {
                label: "Home",
                icon: "home",
                route: ROUTES.HOME,
            },

            {
                label: "Explore",
                icon: "compass",
                route: ROUTES.EXPLORE,
            },

            {
                label: "For You",
                icon: "sparkles",
                route: ROUTES.FOR_YOU,
            },

            {
                label: "AI Assistant",
                icon: "robot",
                route: ROUTES.ASSISTANT,
                highlight: true,
            },

        ],
    },

    {
        title: "Your Library",

        items: [

            {
                label: "Favorites",
                icon: "heart",
                route: ROUTES.FAVORITES,
            },

            {
                label: "Watchlist",
                icon: "bookmark",
                route: ROUTES.WATCHLIST,
            },

        ],
    },

    {
        title: "Account",

        items: [

            {
                label: "Profile",
                icon: "user",
                route: ROUTES.PROFILE,
                authenticatedOnly: true,
            },

            {
                label: "Sign in",
                icon: "login",
                route: ROUTES.LOGIN,
                guestOnly: true,
            },

            {
                label: "Create account",
                icon: "plus",
                route: ROUTES.REGISTER,
                guestOnly: true,
            },

        ],
    },

];

const MOBILE_NAVIGATION_ITEMS = [

    {
        label: "Home",
        icon: "home",
        route: ROUTES.HOME,
    },

    {
        label: "Explore",
        icon: "compass",
        route: ROUTES.EXPLORE,
    },

    {
        label: "For You",
        icon: "sparkles",
        route: ROUTES.FOR_YOU,
    },

    {
        label: "Assistant",
        icon: "robot",
        route: ROUTES.ASSISTANT,
    },

    {
        label: "Profile",
        icon: "user",
        route: ROUTES.PROFILE,
    },

];

/* ============================================================
   COMPONENT STATE
   ============================================================ */

let sidebarContainer = null;

let mobileContainer = null;

let unsubscribeState = null;

let initialized = false;

/* ============================================================
   NAVIGATION VISIBILITY
   ============================================================ */

function isItemVisible(item) {

    const authenticated =
        isAuthenticated();

    if (
        item.authenticatedOnly
        && !authenticated
    ) {

        return false;
    }

    if (
        item.guestOnly
        && authenticated
    ) {

        return false;
    }

    return true;
}

/* ============================================================
   SIDEBAR NAVIGATION LINKS
   ============================================================ */

function createSidebarLink(item) {

    const classNames = [

        "nav-link",

        item.highlight
            ? "nav-link-ai"
            : "",

    ].filter(Boolean).join(" ");

    return createElement(

        "a",

        {

            className: classNames,

            attributes: {

                href: buildRoute(item.route),

                title: item.label,

                "data-route": item.route,

            },

            children: [

                createIcon(

                    item.icon,

                    {
                        size: 22,
                    }
                ),

                createElement(

                    "span",

                    {

                        className: "nav-link-label",

                        text: item.label,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   SIDEBAR SECTIONS
   ============================================================ */

function createNavigationSection(section) {

    const visibleItems =
        section.items.filter(isItemVisible);

    if (!visibleItems.length) {

        return null;
    }

    const links = visibleItems.map(

        item => createElement(

            "li",

            {
                children: [
                    createSidebarLink(item),
                ],
            }
        )
    );

    return createElement(

        "section",

        {

            className: "nav-section",

            children: [

                createElement(

                    "h2",

                    {

                        className: "nav-section-title",

                        text: section.title,

                    }
                ),

                createElement(

                    "ul",

                    {

                        className: "nav-list",

                        children: links,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   SIDEBAR RENDERING
   ============================================================ */

export function renderSidebarNavigation() {

    if (!sidebarContainer) {

        return;
    }

    const sections =
        NAVIGATION_SECTIONS.map(
            createNavigationSection
        );

    replaceContent(

        sidebarContainer,

        createFragment(sections)
    );

    sidebarContainer.setAttribute(

        "aria-label",

        "Main navigation"
    );
}

/* ============================================================
   MOBILE NAVIGATION LINKS
   ============================================================ */

function createMobileLink(item) {

    let route = item.route;

    let label = item.label;

    let icon = item.icon;

    if (
        route === ROUTES.PROFILE
        && !isAuthenticated()
    ) {

        route = ROUTES.LOGIN;

        label = "Sign in";

        icon = "login";
    }

    return createElement(

        "a",

        {

            className: "mobile-nav-link",

            attributes: {

                href: buildRoute(route),

                "data-route": route,

                "aria-label": label,

            },

            children: [

                createIcon(

                    icon,

                    {
                        size: 23,
                    }
                ),

                createElement(

                    "span",

                    {
                        text: label,
                    }
                ),

            ],

        }
    );
}

/* ============================================================
   MOBILE NAVIGATION RENDERING
   ============================================================ */

export function renderMobileNavigation() {

    if (!mobileContainer) {

        return;
    }

    const links =
        MOBILE_NAVIGATION_ITEMS.map(
            createMobileLink
        );

    replaceContent(

        mobileContainer,

        createFragment(links)
    );

    mobileContainer.setAttribute(

        "aria-label",

        "Mobile navigation"
    );

    // Responsive visibility is controlled by layout.css.

    setVisibility(
        mobileContainer,
        true
    );
}

/* ============================================================
   ACTIVE ROUTE RESOLUTION
   ============================================================ */

function resolveActiveRoute(route) {

    if (
        typeof route !== "string"
        || !route
    ) {

        return ROUTES.HOME;
    }

    // Movie details belong to the discovery section.

    if (
        route === ROUTES.MOVIE_DETAILS
        || /^\/movies\/[^/]+$/.test(route)
    ) {

        return ROUTES.EXPLORE;
    }

    return route;
}

/* ============================================================
   ACTIVE NAVIGATION STATE
   ============================================================ */

export function updateActiveNavigation(

    route = null

) {

    const currentRoute =
        getCurrentRoute();

    const requestedRoute =
        route
        ?? currentRoute?.route
        ?? ROUTES.HOME;

    const activeRoute =
        resolveActiveRoute(requestedRoute);

    const containers = [

        sidebarContainer,

        mobileContainer,

    ].filter(Boolean);

    for (const container of containers) {

        const links =
            container.querySelectorAll(
                "[data-route]"
            );

        for (const link of links) {

            const isActive =
                link.dataset.route === activeRoute;

            link.classList.toggle(

                "is-active",

                isActive
            );

            if (isActive) {

                const isExactPage =
                    link.dataset.route
                    === requestedRoute;

                link.setAttribute(

                    "aria-current",

                    isExactPage
                        ? "page"
                        : "location"
                );

            } else {

                link.removeAttribute(
                    "aria-current"
                );
            }
        }
    }
}

/* ============================================================
   COMPLETE NAVIGATION RENDERING
   ============================================================ */

export function renderNavigation() {

    renderSidebarNavigation();

    renderMobileNavigation();

    updateActiveNavigation();
}

/* ============================================================
   GLOBAL STATE SUBSCRIPTION
   ============================================================ */

function handleStateChange(snapshot, section) {

    if (section === "auth") {

        renderNavigation();

        return;
    }

    if (section === "navigation") {

        updateActiveNavigation(

            snapshot.navigation.currentRoute
        );
    }
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeNavigation() {

    if (initialized) {

        return;
    }

    sidebarContainer =
        requireElement(
            "#sidebar-navigation"
        );

    mobileContainer =
        requireElement(
            "#mobile-navigation"
        );

    renderNavigation();

    unsubscribeState = subscribe(
        handleStateChange
    );

    initialized = true;
}

/* ============================================================
   COMPONENT CLEANUP
   ============================================================ */

export function destroyNavigation() {

    if (typeof unsubscribeState === "function") {

        unsubscribeState();
    }

    unsubscribeState = null;

    if (sidebarContainer) {

        sidebarContainer.replaceChildren();
    }

    if (mobileContainer) {

        mobileContainer.replaceChildren();

        setVisibility(
            mobileContainer,
            false
        );
    }

    sidebarContainer = null;

    mobileContainer = null;

    initialized = false;
}

/* ============================================================
   PUBLIC NAVIGATION COMPONENT
   ============================================================ */

export const navigation = Object.freeze({

    initializeNavigation,

    renderNavigation,

    renderSidebarNavigation,

    renderMobileNavigation,

    updateActiveNavigation,

    destroyNavigation,

});

export default navigation;
