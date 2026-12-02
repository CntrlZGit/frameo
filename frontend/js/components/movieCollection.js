/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    subscribe,
} from "../core/state.js";

import {
    buildRoute,
} from "../core/router.js";

import {
    getMetadataServiceStatistics,
} from "../services/tmdbService.js";

import {
    createElement,
} from "../utils/dom.js";

import {
    createIcon,
} from "../utils/icons.js";

import {
    createMovieCards,
    loadMovieCardArtwork,
    refreshMovieCardFavorites,
    updateMovieCardArtwork,
} from "./movieCard.js";

import {
    getMovieArtwork,
} from "../services/tmdbService.js";

import {
    createEmptyState,
} from "./states.js";

/* ============================================================
   COLLECTION CONFIGURATION
   ============================================================ */

const COLLECTION_LAYOUTS = new Set([
    "grid",
    "row",
]);

const MAX_ARTWORK_WORKERS = 2;

const ARTWORK_RETRY_INTERVAL = 5000;

// Match the temporary-unavailable metadata cache duration.
const ARTWORK_FAILURE_RETRY_DELAY = 60000;

const MAX_ARTWORK_ATTEMPTS = 3;

const OBSERVER_ROOT_MARGIN = "100px";

const SCROLL_DISTANCE_FACTOR = 0.85;

/* ============================================================
   COMPONENT STATE
   ============================================================ */

const collectionRegistry = new WeakMap();

const activeCollections = new Set();

let unsubscribeState = null;

let initialized = false;

/* ============================================================
   ARTWORK SCHEDULER STATE
   ============================================================ */

const artworkQueue = new Map();
const artworkRetryState = new WeakMap();
const activeArtworkCards = new WeakSet();
const visibleArtworkCards = new WeakSet();

let activeArtworkWorkers = 0;

let artworkTimer = null;

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateLayout(layout) {

    if (!COLLECTION_LAYOUTS.has(layout)) {

        throw new TypeError(
            "Invalid movie collection layout."
        );
    }

    return layout;
}

function validateMovies(movies) {

    if (!Array.isArray(movies)) {

        throw new TypeError(
            "Movies must be an array."
        );
    }

    return movies;
}

/* ============================================================
   ARTWORK QUEUE MANAGEMENT
   ============================================================ */

function removeInvalidArtworkTasks() {

    for (const [card, task] of artworkQueue) {

        if (
            !card.isConnected
            || task.signal.aborted
        ) {

            artworkQueue.delete(card);
        }
    }
}

function cancelArtworkTimer() {

    if (artworkTimer !== null) {

        window.clearTimeout(artworkTimer);

        artworkTimer = null;
    }
}

function scheduleArtworkProcessing(
    delay = ARTWORK_RETRY_INTERVAL
) {

    if (
        artworkTimer !== null
        || artworkQueue.size === 0
    ) {

        return;
    }

    artworkTimer = window.setTimeout(

        () => {

            artworkTimer = null;

            processArtworkQueue();

        },

        Math.max(250, delay)
    );
}

function enqueueArtwork(card, signal) {

    if (
        !card.isConnected
        || signal.aborted
        || artworkQueue.has(card)
        || activeArtworkCards.has(card)
    ) {

        return;
    }

    artworkQueue.set(card, {

        card,

        signal,

        readyAt: artworkRetryState.get(card)?.readyAt ?? 0,

    });

    processArtworkQueue();
}

/* ============================================================
   ARTWORK WORKER
   ============================================================ */

async function executeArtworkTask(task) {

    const { card, signal } = task;

    activeArtworkWorkers += 1;
    activeArtworkCards.add(card);

    const attempts = (artworkRetryState.get(card)?.attempts ?? 0) + 1;
    let loaded = false;

    try {
        if (!signal.aborted && card.isConnected) {
            loaded = await loadMovieCardArtwork(card, { signal });
        }
    } catch {
        // Artwork remains optional, including on request failure.
    } finally {
        activeArtworkCards.delete(card);
        activeArtworkWorkers = Math.max(0, activeArtworkWorkers - 1);

        if (!signal.aborted && card.isConnected) {
            if (loaded || attempts >= MAX_ARTWORK_ATTEMPTS) {
                artworkRetryState.delete(card);
                markArtworkAttempt(card);
            } else {
                // A failed attempt may be temporary. Keep observing the card
                // and retry only while it is close to the viewport.
                artworkRetryState.set(card, {
                    attempts,
                    readyAt: Date.now() + ARTWORK_FAILURE_RETRY_DELAY,
                });

                if (visibleArtworkCards.has(card)) {
                    artworkQueue.set(card, {
                        card,
                        signal,
                        readyAt: artworkRetryState.get(card).readyAt,
                    });
                }
            }
        }

        processArtworkQueue();
    }
}

/* ============================================================
   PROGRESSIVE ARTWORK PROCESSING
   ============================================================ */

function processArtworkQueue() {

    removeInvalidArtworkTasks();

    // Restore cached artwork before checking request limits.

    for (const [card, task] of artworkQueue) {

        const movieId = Number(card.dataset.movieId);

        const movie = {
            movie_id: movieId,
            title: card.querySelector(".movie-card-title")
                ?.textContent || "Untitled movie",
        };

        const artwork = getMovieArtwork(movie);

        if (artwork.hasPoster) {

            const updated = updateMovieCardArtwork(
                card,
                movie
            );

            if (updated) {
                artworkQueue.delete(card);

                markArtworkAttempt(card);
            }
        }
    }

    if (!artworkQueue.size) {
        cancelArtworkTimer();
        return;
    }

    if (!navigator.onLine) {
        return;
    }

    const statistics = getMetadataServiceStatistics();

    if (statistics.isRateLimited) {

        scheduleArtworkProcessing(
            Math.max(
                ARTWORK_RETRY_INTERVAL,
                statistics.retryAfter * 1000
            )
        );

        return;
    }

    if (statistics.remainingRequests < 1) {
        scheduleArtworkProcessing();
        return;
    }

    while (
        artworkQueue.size > 0
        && activeArtworkWorkers < MAX_ARTWORK_WORKERS
    ) {

        const currentStatistics =
            getMetadataServiceStatistics();

        if (
            currentStatistics.isRateLimited
            || currentStatistics.remainingRequests < 1
            || currentStatistics.activeRequests
                >= currentStatistics.maximumConcurrentRequests
        ) {

            scheduleArtworkProcessing();

            break;
        }

        const nextTask = [...artworkQueue].find(
            ([, task]) => task.readyAt <= Date.now()
        );

        if (!nextTask) {
            scheduleArtworkProcessing();
            break;
        }

        const [card, task] = nextTask;

        artworkQueue.delete(card);

        if (
            !card.isConnected
            || task.signal.aborted
        ) {
            continue;
        }

        void executeArtworkTask(task);
    }
}

/* ============================================================
   ARTWORK VISIBILITY OBSERVER
   ============================================================ */

function observeCollectionArtwork(entry) {

    if (
        entry.controller.signal.aborted
        || !entry.element.isConnected
        || !entry.loadArtwork
    ) {

        return;
    }

    if (entry.observer) {

        entry.observer.disconnect();
    }

    if (
        typeof IntersectionObserver === "undefined"
    ) {

        // Use a bounded fallback on older browsers.

        for (const card of entry.cards.slice(0, 4)) {

            if (entry.attemptedCards.has(card)) {
                continue;
            }

            visibleArtworkCards.add(card);

            enqueueArtwork(

                card,

                entry.controller.signal
            );
        }

        return;
    }

    entry.observer = new IntersectionObserver(

        observations => {

            for (const observation of observations) {

                const card = observation.target;

                if (observation.isIntersecting) {

                    if (entry.attemptedCards.has(card)) {

                        continue;
                    }

                    visibleArtworkCards.add(card);

                    enqueueArtwork(

                        card,

                        entry.controller.signal
                    );

                } else {

                    // Prioritize cards close to the viewport.

                    visibleArtworkCards.delete(card);
                    artworkQueue.delete(card);
                }
            }
        },

        {

            root: null,

            rootMargin: OBSERVER_ROOT_MARGIN,

            threshold: 0.01,

        }
    );

    for (const card of entry.cards) {

        if (!entry.attemptedCards.has(card)) {
            entry.observer.observe(card);
        }
    }
}

/* ============================================================
   COLLECTION LINK
   ============================================================ */

function createViewAllLink(route, label) {

    if (!route) {

        return null;
    }

    return createElement(

        "a",

        {

            className: "text-link",

            attributes: {

                href: buildRoute(route),

            },

            children: [

                createElement(

                    "span",

                    {
                        text: label,
                    }
                ),

                createIcon(

                    "arrowRight",

                    {
                        size: 16,
                    }
                ),

            ],

        }
    );
}

/* ============================================================
   HORIZONTAL SCROLL CONTROLS
   ============================================================ */

function createScrollButton(
    direction,
    track
) {

    const isPrevious =
        direction === "previous";

    const label = isPrevious

        ? "Scroll movies left"

        : "Scroll movies right";

    const button = createElement(

        "button",

        {

            className: "icon-btn",

            attributes: {

                type: "button",

                "aria-label": label,

                title: label,

            },

            children: [

                createIcon(

                    isPrevious

                        ? "chevronLeft"

                        : "chevronRight",

                    {
                        size: 20,
                    }
                ),

            ],

        }
    );

    button.addEventListener(

        "click",

        () => {

            const reducedMotion =
                window.matchMedia(

                    "(prefers-reduced-motion: reduce)"

                ).matches;

            const distance = Math.max(

                100,

                track.clientWidth
                    * SCROLL_DISTANCE_FACTOR
            );

            track.scrollBy({

                left: isPrevious

                    ? -distance

                    : distance,

                behavior: reducedMotion

                    ? "instant"

                    : "smooth",

            });
        }
    );

    return button;
}

function createCollectionControls(track) {

    const previousButton =
        createScrollButton(
            "previous",
            track
        );

    const nextButton =
        createScrollButton(
            "next",
            track
        );

    const controls = createElement(

        "div",

        {

            className: "collection-controls",

            children: [

                previousButton,

                nextButton,

            ],

        }
    );

    function update() {

        const maximumScroll = Math.max(

            0,

            track.scrollWidth
                - track.clientWidth
        );

        previousButton.disabled =
            track.scrollLeft <= 2;

        nextButton.disabled =
            track.scrollLeft >= maximumScroll - 2;
    }

    track.addEventListener(

        "scroll",

        update,

        {
            passive: true,
        }
    );

    let resizeObserver = null;

    if (typeof ResizeObserver !== "undefined") {

        resizeObserver =
            new ResizeObserver(update);

        resizeObserver.observe(track);

    } else {

        window.addEventListener(
            "resize",
            update
        );
    }

    return {

        element: controls,

        update,

        destroy() {

            resizeObserver?.disconnect();

            track.removeEventListener(
                "scroll",
                update
            );

            window.removeEventListener(
                "resize",
                update
            );
        },

    };
}

/* ============================================================
   COLLECTION HEADER
   ============================================================ */

function createCollectionHeader({

    title,

    viewAllRoute,

    viewAllLabel,

    controls,

}) {

    return createElement(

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

                createElement(

                    "div",

                    {

                        className: "section-actions",

                        children: [

                            createViewAllLink(

                                viewAllRoute,

                                viewAllLabel
                            ),

                            controls,

                        ],

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   COLLECTION CLEANUP
   ============================================================ */

export function destroyMovieCollection(collection) {

    const entry =
        collectionRegistry.get(collection);

    if (!entry) {

        return false;
    }

    collectionRegistry.delete(collection);

    activeCollections.delete(collection);

    entry.observer?.disconnect();

    entry.controls?.destroy();

    entry.externalSignal?.removeEventListener(

        "abort",

        entry.abortHandler
    );

    for (const card of entry.cards) {

        visibleArtworkCards.delete(card);
        artworkRetryState.delete(card);
        artworkQueue.delete(card);
    }

    entry.controller.abort();

    if (!artworkQueue.size) {

        cancelArtworkTimer();
    }

    return true;
}

/* ============================================================
   MOVIE COLLECTION CREATION
   ============================================================ */

export function createMovieCollection(

    movies,

    {

        title = "Discover movies",

        layout = "grid",

        viewAllRoute = null,

        viewAllLabel = "View all",

        showFavorite = true,

        showRecommendation = false,

        loadArtwork = true,

        onFavoriteChange = null,

        emptyState = null,

        signal = null,

    } = {}

) {

    validateMovies(movies);

    const validatedLayout =
        validateLayout(layout);

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {

        throw new TypeError(
            "Invalid collection cancellation signal."
        );
    }

    signal?.throwIfAborted();

    const controller = new AbortController();

    const cards = createMovieCards(

        movies,

        {

            showFavorite,

            showRecommendation,

            onFavoriteChange,

            signal: controller.signal,

        }
    );

    const track = createElement(

        "div",

        {

            className: validatedLayout === "row"

                ? "movie-row"

                : "movie-grid",

            attributes: {

                "aria-label": title,

            },

            children: cards,

        }
    );

    const controls =

        validatedLayout === "row"
        && cards.length > 0

            ? createCollectionControls(track)

            : null;

    const content = cards.length

        ? track

        : emptyState ?? createEmptyState({

            title: "No movies available",

            message:
                "There are no movies in this collection.",

            icon: "film",

        });

    const collection = createElement(

        "section",

        {

            className: "content-section",

            children: [

                createCollectionHeader({

                    title,

                    viewAllRoute,

                    viewAllLabel,

                    controls: controls?.element ?? null,

                }),

                content,

            ],

        }
    );

    const entry = {

        element: collection,

        track,

        cards,

        controls,

        controller,

        loadArtwork,

        observer: null,

        externalSignal: signal,

        abortHandler: null,

        attemptedCards: new WeakSet(),

    };

    entry.abortHandler = () => {

        destroyMovieCollection(collection);
    };

    collectionRegistry.set(
        collection,
        entry
    );

    activeCollections.add(collection);

    signal?.addEventListener(

        "abort",

        entry.abortHandler,

        {
            once: true,
        }
    );

    return collection;
}

/* ============================================================
   COLLECTION ACTIVATION
   ============================================================ */

export function activateMovieCollection(collection) {

    const entry =
        collectionRegistry.get(collection);

    if (
        !entry
        || !collection.isConnected
        || entry.controller.signal.aborted
    ) {

        return false;
    }

    entry.controls?.update();

    observeCollectionArtwork(entry);

    return true;
}

export function activateMovieCollections(

    root = document

) {

    for (const collection of activeCollections) {

        if (!collection.isConnected) {

            continue;
        }

        if (
            root === collection
            || root.contains(collection)
        ) {

            activateMovieCollection(collection);
        }
    }
}

/* ============================================================
   ARTWORK ATTEMPT TRACKING
   ============================================================ */

function markArtworkAttempt(card) {

    for (const collection of activeCollections) {

        const entry =
            collectionRegistry.get(collection);

        if (entry?.track.contains(card)) {

            entry.attemptedCards.add(card);
            visibleArtworkCards.delete(card);
            artworkRetryState.delete(card);
            artworkQueue.delete(card);

            entry.observer?.unobserve(card);

            return;
        }
    }
}

/* ============================================================
   COLLECTION SHORTCUTS
   ============================================================ */

export function createMovieGrid(

    movies,

    options = {}

) {

    return createMovieCollection(

        movies,

        {

            ...options,

            layout: "grid",

        }
    );
}

export function createMovieRow(

    movies,

    options = {}

) {

    return createMovieCollection(

        movies,

        {

            ...options,

            layout: "row",

        }
    );
}

/* ============================================================
   FAVORITE SYNCHRONIZATION
   ============================================================ */

function handleStateChange(snapshot, section) {

    if (
        section === "auth"
        || section === "library"
    ) {

        refreshMovieCardFavorites(document);
    }
}

/* ============================================================
   CONNECTION RECOVERY
   ============================================================ */

function handleConnectionRestored() {

    processArtworkQueue();
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeMovieCollections() {

    if (initialized) {

        return;
    }

    unsubscribeState =
        subscribe(handleStateChange);

    window.addEventListener(

        "online",

        handleConnectionRestored
    );

    initialized = true;
}

/* ============================================================
   COLLECTION LIFECYCLE MANAGEMENT
   ============================================================ */

export function destroyMovieCollections(

    root = null

) {

    for (
        const collection
        of [...activeCollections]
    ) {

        if (
            root === null
            || root === collection
            || root.contains(collection)
            || !collection.isConnected
        ) {

            destroyMovieCollection(collection);
        }
    }
}

export function destroyMovieCollectionSystem() {

    destroyMovieCollections();

    cancelArtworkTimer();

    artworkQueue.clear();

    unsubscribeState?.();

    unsubscribeState = null;

    window.removeEventListener(

        "online",

        handleConnectionRestored
    );

    initialized = false;
}

/* ============================================================
   PUBLIC MOVIE COLLECTION COMPONENT
   ============================================================ */

export const movieCollection = Object.freeze({

    createMovieCollection,

    createMovieGrid,

    createMovieRow,

    activateMovieCollection,

    activateMovieCollections,

    initializeMovieCollections,

    destroyMovieCollection,

    destroyMovieCollections,

    destroyMovieCollectionSystem,

});

export default movieCollection;
