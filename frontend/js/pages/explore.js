
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    API_CONFIG,
    MOVIE_CONFIG,
    SEARCH_CONFIG,
} from "../core/config.js";

import {
    getCatalog,
    setCatalogGenres,
    setSearchQuery,
} from "../core/state.js";

import {
    navigate,
    refreshRoute,
} from "../core/router.js";

import {
    searchMovies,
    getGenres,
} from "../services/movieService.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
    scrollToTop,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatNumber,
    formatPaginationRange,
} from "../utils/formatters.js";

import {
    createMovieGrid,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createMovieCollectionSkeleton,
} from "../components/loading.js";

import {
    createNoResultsState,
    createAPIErrorState,
    createAlert,
} from "../components/states.js";

import {
    createPagination,
    shouldShowPagination,
} from "../components/pagination.js";

/* ============================================================
   PAGE CONFIGURATION
   ============================================================ */

const PAGE_SIZE = MOVIE_CONFIG.catalogPageSize;

const MIN_YEAR = 1800;

const MAX_YEAR = 2100;

const SORT_OPTIONS = Object.freeze([

    {
        value: "title",
        label: "Title (A–Z)",
    },

    {
        value: "year",
        label: "Release year",
    },

    {
        value: "rating",
        label: "Highest rated",
    },

    {
        value: "popularity",
        label: "Most popular",
    },

]);

const DEFAULT_FILTERS = Object.freeze({

    title: "",

    genre: "",

    yearFrom: null,

    yearTo: null,

    minRating: null,

    minVotes: 0,

    sortBy: "title",

    offset: 0,

});

/* ============================================================
   QUERY PARAMETER VALIDATION
   ============================================================ */

function normalizeString(value, maximumLength) {

    if (typeof value !== "string") {

        return "";
    }

    return [...value.trim()]
        .slice(0, maximumLength)
        .join("");
}

function parseOptionalInteger(value, minimum, maximum) {

    if (
        typeof value !== "string"
        || !/^\d+$/.test(value)
    ) {

        return null;
    }

    const number = Number(value);

    return (

        Number.isSafeInteger(number)

        && number >= minimum

        && number <= maximum

    )

        ? number

        : null;
}

function parseOptionalRating(value) {

    if (
        typeof value !== "string"
        || !value.trim()
        || !/^\d+(?:\.\d+)?$/.test(value)
    ) {

        return null;
    }

    const number = Number(value);

    return (

        Number.isFinite(number)

        && number >= MOVIE_CONFIG.minimumRating

        && number <= MOVIE_CONFIG.maximumRating

    )

        ? number

        : null;
}

function normalizeSortOption(value) {

    return SORT_OPTIONS.some(

        option => option.value === value

    )

        ? value

        : DEFAULT_FILTERS.sortBy;
}

/* ============================================================
   ROUTE FILTER PARSING
   ============================================================ */

function parseRouteFilters(query = {}) {

    let yearFrom = parseOptionalInteger(

        query.year_from,

        MIN_YEAR,

        MAX_YEAR
    );

    let yearTo = parseOptionalInteger(

        query.year_to,

        MIN_YEAR,

        MAX_YEAR
    );

    if (
        yearFrom !== null
        && yearTo !== null
        && yearFrom > yearTo
    ) {

        yearFrom = null;

        yearTo = null;
    }

    return {

        title: normalizeString(

            query.query,

            SEARCH_CONFIG.maximumQueryLength
        ),

        genre: normalizeString(

            query.genre,

            100
        ),

        yearFrom,

        yearTo,

        minRating:
            parseOptionalRating(query.min_rating),

        minVotes: parseOptionalInteger(

            query.min_votes,

            0,

            Number.MAX_SAFE_INTEGER

        ) ?? 0,

        sortBy:
            normalizeSortOption(query.sort_by),

        offset: parseOptionalInteger(

            query.offset,

            0,

            API_CONFIG.maxOffset

        ) ?? 0,

    };
}

/* ============================================================
   ROUTE QUERY GENERATION
   ============================================================ */

function buildFilterQuery(filters) {

    const query = {};

    if (filters.title) {

        query.query = filters.title;
    }

    if (filters.genre) {

        query.genre = filters.genre;
    }

    if (filters.yearFrom !== null) {

        query.year_from = filters.yearFrom;
    }

    if (filters.yearTo !== null) {

        query.year_to = filters.yearTo;
    }

    if (filters.minRating !== null) {

        query.min_rating = filters.minRating;
    }

    if (filters.minVotes > 0) {

        query.min_votes = filters.minVotes;
    }

    if (filters.sortBy !== DEFAULT_FILTERS.sortBy) {

        query.sort_by = filters.sortBy;
    }

    if (filters.offset > 0) {

        query.offset = filters.offset;
    }

    return query;
}

function navigateWithFilters(filters) {

    navigate(

        ROUTES.EXPLORE,

        {
            query: buildFilterQuery(filters),
        }
    );
}

/* ============================================================
   PAGE HEADER
   ============================================================ */

function createExploreHeader() {

    return createElement(

        "header",

        {

            className: "page-header",

            children: [

                createElement(

                    "span",

                    {

                        className: "page-eyebrow",

                        text: "Movie discovery",

                    }
                ),

                createElement(

                    "h1",

                    {

                        className: "page-title",

                        text: "Explore movies",

                    }
                ),

                createElement(

                    "p",

                    {

                        className: "page-description",

                        text:
                            "Search the movie catalog and discover "
                            + "films that match your cinematic taste.",

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   FORM FIELD CREATION
   ============================================================ */

function createField(label, input, id) {

    return createElement(

        "div",

        {

            className: "form-group",

            children: [

                createElement(

                    "label",

                    {

                        className: "form-label",

                        text: label,

                        attributes: {
                            for: id,
                        },

                    }
                ),

                input,

            ],

        }
    );
}

function createNumberInput({

    id,

    value,

    minimum,

    maximum,

    step = 1,

    placeholder = "",

}) {

    return createElement(

        "input",

        {

            className: "form-input",

            attributes: {

                id,

                name: id,

                type: "number",

                min: minimum,

                max: maximum,

                step,

                value: value ?? "",

                placeholder,

            },

        }
    );
}

function createSelectInput({

    id,

    options,

    value,

}) {

    const select = createElement(

        "select",

        {

            className: "form-select",

            attributes: {

                id,

                name: id,

            },

            children: options.map(

                option => createElement(

                    "option",

                    {

                        text: option.label,

                        attributes: {

                            value: option.value,

                        },

                    }
                )
            ),

        }
    );

    select.value = String(value ?? "");

    return select;
}

/* ============================================================
   GENRE OPTIONS
   ============================================================ */

function buildGenreOptions(genres, selectedGenre) {

    const options = [

        {
            value: "",
            label: "All genres",
        },

    ];

    const identifiers = new Set();

    for (const genre of genres) {

        if (
            !genre
            || typeof genre.name !== "string"
            || !genre.name.trim()
        ) {

            continue;
        }

        const name = genre.name.trim();

        if (identifiers.has(name)) {

            continue;
        }

        identifiers.add(name);

        options.push({

            value: name,

            label: Number.isSafeInteger(genre.movie_count)

                ? `${name} (${formatNumber(genre.movie_count)})`

                : name,

        });
    }

    if (
        selectedGenre
        && !identifiers.has(selectedGenre)
    ) {

        options.push({

            value: selectedGenre,

            label: selectedGenre,

        });
    }

    return options;
}

/* ============================================================
   FILTER FORM
   ============================================================ */

function createExploreFilters(filters, context) {

    const searchInput = createElement(

        "input",

        {

            className: "form-input",

            attributes: {

                id: "explore-search",

                name: "query",

                type: "search",

                placeholder: "Search by movie title...",

                maxlength:
                    SEARCH_CONFIG.maximumQueryLength,

                autocomplete: "off",

                value: filters.title,

            },

        }
    );

    const genreSelect = createSelectInput({

        id: "explore-genre",

        options: buildGenreOptions(

            getCatalog().genres,

            filters.genre
        ),

        value: filters.genre,

    });

    const yearFromInput = createNumberInput({

        id: "explore-year-from",

        value: filters.yearFrom,

        minimum: MIN_YEAR,

        maximum: MAX_YEAR,

        placeholder: "From year",

    });

    const yearToInput = createNumberInput({

        id: "explore-year-to",

        value: filters.yearTo,

        minimum: MIN_YEAR,

        maximum: MAX_YEAR,

        placeholder: "To year",

    });

    const ratingInput = createNumberInput({

        id: "explore-min-rating",

        value: filters.minRating,

        minimum: MOVIE_CONFIG.minimumRating,

        maximum: MOVIE_CONFIG.maximumRating,

        step: 0.1,

        placeholder: "Any rating",

    });

    const votesSelect = createSelectInput({

        id: "explore-min-votes",

        options: [

            {
                value: "0",
                label: "Any number",
            },

            {
                value: "10",
                label: "At least 10 ratings",
            },

            {
                value: "25",
                label: "At least 25 ratings",
            },

            {
                value: "50",
                label: "At least 50 ratings",
            },

            {
                value: "100",
                label: "At least 100 ratings",
            },

            ...(
                [0, 10, 25, 50, 100].includes(filters.minVotes)

                    ? []

                    : [{
                        value: String(filters.minVotes),
                        label: `At least ${formatNumber(filters.minVotes)} ratings`,
                    }]
            ),

        ],

        value: filters.minVotes,

    });

    const sortSelect = createSelectInput({

        id: "explore-sort",

        options: SORT_OPTIONS,

        value: filters.sortBy,

    });

    const submitButton = createElement(

        "button",

        {

            className: "btn btn-primary",

            attributes: {

                type: "submit",

            },

            children: [

                createIcon("search", { size: 18 }),

                "Apply filters",

            ],

        }
    );

    const resetButton = createElement(

        "button",

        {

            className: "btn btn-secondary",

            attributes: {

                type: "button",

            },

            children: [

                createIcon("refresh", { size: 18 }),

                "Reset filters",

            ],

        }
    );

    const form = createElement(

        "form",

        {

            className: "panel form explore-filters",

            children: [

                createElement(

                    "div",

                    {

                        className: "explore-search",

                        children: [

                            createField(

                                "Movie title",

                                searchInput,

                                "explore-search"
                            ),

                        ],

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "explore-filter-grid",

                        children: [

                            createField(

                                "Genre",

                                genreSelect,

                                "explore-genre"
                            ),

                            createField(

                                "Release year from",

                                yearFromInput,

                                "explore-year-from"
                            ),

                            createField(

                                "Release year to",

                                yearToInput,

                                "explore-year-to"
                            ),

                            createField(

                                "Minimum rating",

                                ratingInput,

                                "explore-min-rating"
                            ),

                            createField(

                                "Minimum votes",

                                votesSelect,

                                "explore-min-votes"
                            ),

                            createField(

                                "Sort by",

                                sortSelect,

                                "explore-sort"
                            ),

                        ],

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "explore-filter-actions",

                        children: [

                            submitButton,

                            resetButton,

                        ],

                    }
                ),

            ],

        }
    );

    /* Validate the release year range. */

    function validateYearRange() {

        yearToInput.setCustomValidity("");

        if (
            yearFromInput.value !== ""
            && yearToInput.value !== ""
            && Number(yearFromInput.value)
                > Number(yearToInput.value)
        ) {

            yearToInput.setCustomValidity(

                "The ending year must be greater than "
                + "or equal to the starting year."
            );
        }
    }

    yearFromInput.addEventListener(

        "input",

        validateYearRange
    );

    yearToInput.addEventListener(

        "input",

        validateYearRange
    );

    /* Apply the selected filters. */

    form.addEventListener(

        "submit",

        event => {

            event.preventDefault();

            if (context.signal?.aborted) {

                return;
            }

            validateYearRange();

            if (!form.reportValidity()) {

                return;
            }

            const nextFilters = {

                title: normalizeString(

                    searchInput.value,

                    SEARCH_CONFIG.maximumQueryLength
                ),

                genre: genreSelect.value,

                yearFrom: parseOptionalInteger(

                    yearFromInput.value,

                    MIN_YEAR,

                    MAX_YEAR
                ),

                yearTo: parseOptionalInteger(

                    yearToInput.value,

                    MIN_YEAR,

                    MAX_YEAR
                ),

                minRating:
                    parseOptionalRating(ratingInput.value),

                minVotes: parseOptionalInteger(

                    votesSelect.value,

                    0,

                    Number.MAX_SAFE_INTEGER

                ) ?? 0,

                sortBy:
                    normalizeSortOption(sortSelect.value),

                offset: 0,

            };

            navigateWithFilters(nextFilters);
        }
    );

    resetButton.addEventListener(

        "click",

        () => {

            if (!context.signal?.aborted) {

                navigateWithFilters(DEFAULT_FILTERS);
            }
        }
    );

    return {

        element: form,

        genreSelect,

        updateGenres(genres) {

            const selectedGenre =
                genreSelect.value;

            const options = buildGenreOptions(

                genres,

                selectedGenre
            );

            replaceContent(

                genreSelect,

                options.map(

                    option => createElement(

                        "option",

                        {

                            text: option.label,

                            attributes: {

                                value: option.value,

                            },

                        }
                    )
                )
            );

            genreSelect.value = selectedGenre;
        },

    };
}

/* ============================================================
   RESULTS HEADER
   ============================================================ */

function createResultsHeader() {

    const count = createElement(

        "p",

        {

            className: "explore-results-count",

            text: "Loading movies...",

            attributes: {

                "aria-live": "polite",

            },

        }
    );

    const element = createElement(

        "header",

        {

            className: "explore-results-header",

            children: [

                createElement(

                    "h2",

                    {

                        className: "section-title",

                        text: "Movie results",

                    }
                ),

                count,

            ],

        }
    );

    return {

        element,

        count,

    };
}

/* ============================================================
   PAGE LIFECYCLE
   ============================================================ */

function isPageCurrent(context, page) {

    return (

        !context.signal?.aborted

        && page.isConnected

        && (

            typeof context.isCurrent !== "function"

            || context.isCurrent()

        )

    );
}

/* ============================================================
   GENRE LOADING
   ============================================================ */

async function loadExploreGenres(layout, context) {

    const cachedGenres =
        getCatalog().genres;

    if (cachedGenres.length > 0) {

        layout.filters.updateGenres(cachedGenres);

        return;
    }

    try {

        const response = await getGenres({

            signal: context.signal ?? null,

        });

        if (
            !isPageCurrent(context, layout.page)
        ) {

            return;
        }

        setCatalogGenres(response.items);

        layout.filters.updateGenres(response.items);

    } catch (error) {

        if (

            error?.name === "AbortError"

            || !isPageCurrent(context, layout.page)

        ) {

            return;
        }

        replaceContent(

            layout.notice,

            createAlert({

                variant: "warning",

                title: "Genre filters unavailable",

                message:
                    "The genre list could not be loaded. "
                    + "Other search filters remain available.",

            })
        );
    }
}

/* ============================================================
   MOVIE RESULTS RENDERING
   ============================================================ */

function renderMovieResults(

    layout,

    response,

    filters,

    context

) {

    const { items, pagination } = response;

    layout.resultsCount.textContent =
        formatPaginationRange(pagination);

    destroyMovieCollections(layout.results);

    if (items.length === 0) {

        replaceContent(

            layout.results,

            createNoResultsState({

                query: filters.title,

                onReset: () => {

                    navigateWithFilters(DEFAULT_FILTERS);
                },

            })
        );

    } else {

        const collection = createMovieGrid(

            items,

            {

                title: "Discover movies",

                showFavorite: true,

                loadArtwork: true,

                signal: context.signal ?? null,

            }
        );

        // The page already provides a results heading.

        const collectionHeader =
            collection.querySelector(".section-header");

        if (collectionHeader) {

            collectionHeader.hidden = true;
        }

        replaceContent(

            layout.results,

            collection
        );

        activateMovieCollections(layout.results);
    }

    if (shouldShowPagination(pagination)) {

        const controls = createPagination(

            pagination,

            {

                signal: context.signal ?? null,

                onPageChange: ({ offset }) => {

                    navigateWithFilters({

                        ...filters,

                        offset,

                    });

                    scrollToTop();
                },

            }
        );

        replaceContent(

            layout.pagination,

            controls
        );

    } else {

        replaceContent(layout.pagination);
    }
}

/* ============================================================
   MOVIE RESULTS LOADING
   ============================================================ */

async function loadExploreMovies(

    layout,

    filters,

    context

) {

    setBusy(layout.results, true);

    try {

        const response = await searchMovies({

            title: filters.title,

            genre: filters.genre,

            yearFrom: filters.yearFrom,

            yearTo: filters.yearTo,

            minRating: filters.minRating,

            minVotes: filters.minVotes,

            sortBy: filters.sortBy,

            limit: PAGE_SIZE,

            offset: filters.offset,

            signal: context.signal ?? null,

        });

        if (
            !isPageCurrent(context, layout.page)
        ) {

            return;
        }

        renderMovieResults(

            layout,

            response,

            filters,

            context
        );

    } catch (error) {

        if (

            error?.name === "AbortError"

            || !isPageCurrent(context, layout.page)

        ) {

            return;
        }

        layout.resultsCount.textContent =
            "Results unavailable";

        destroyMovieCollections(layout.results);

        replaceContent(

            layout.results,

            createAPIErrorState(

                error,

                {

                    onRetry: refreshRoute,

                    showHomeLink: false,

                }
            )
        );

        replaceContent(layout.pagination);

    } finally {

        if (
            isPageCurrent(context, layout.page)
        ) {

            setBusy(layout.results, false);
        }
    }
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createExploreLayout(filters, context) {

    const filterForm =
        createExploreFilters(filters, context);

    const resultsHeader =
        createResultsHeader();

    const notice =
        createElement("div");

    const results = createElement(

        "div",

        {

            children: [

                createMovieCollectionSkeleton({

                    count: UI_SKELETON_COUNT,

                    label: "Loading movie results",

                }),

            ],

        }
    );

    const pagination =
        createElement("div");

    const page = createElement(

        "div",

        {

            className: "page-container page-enter",

            children: [

                createExploreHeader(),

                filterForm.element,

                notice,

                resultsHeader.element,

                results,

                pagination,

            ],

        }
    );

    return {

        page,

        filters: filterForm,

        notice,

        results,

        resultsCount: resultsHeader.count,

        pagination,

    };
}

/* ============================================================
   LOADING PLACEHOLDERS
   ============================================================ */

const UI_SKELETON_COUNT = 8;

/* ============================================================
   PUBLIC EXPLORE PAGE HANDLER
   ============================================================ */

export async function renderExplorePage(context = {}) {

    context.signal?.throwIfAborted();

    const main =
        requireElement("#main-content");

    const filters =
        parseRouteFilters(context.query ?? {});

    setSearchQuery(filters.title);

    destroyMovieCollections(main);

    const layout =
        createExploreLayout(filters, context);

    setBusy(main, true);

    replaceContent(

        main,

        layout.page
    );

    try {

        // Load catalog results and genre filters independently.

        await Promise.all([

            loadExploreGenres(

                layout,

                context
            ),

            loadExploreMovies(

                layout,

                filters,

                context
            ),

        ]);

    } finally {

        if (
            isPageCurrent(context, layout.page)
        ) {

            setBusy(main, false);
        }
    }

    return layout.page;
}

/* ============================================================
   PUBLIC EXPLORE PAGE MODULE
   ============================================================ */

export const explorePage = Object.freeze({

    render: renderExplorePage,

});

export default explorePage;
