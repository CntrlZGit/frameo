
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

/* SVG configuration */

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";

const DEFAULT_SIZE = 24;

const DEFAULT_STROKE_WIDTH = 1.8;

/* ============================================================
   ICON DEFINITIONS
   ============================================================ */

const ICONS = {

    /* Brand */

    film: [
        ["rect", { x: 3, y: 3, width: 18, height: 18, rx: 3 }],
        ["path", { d: "M7 3v18M17 3v18M3 8h4M3 16h4M17 8h4M17 16h4" }],
    ],

    clapperboard: [
        ["rect", { x: 3, y: 10, width: 18, height: 11, rx: 2 }],
        ["path", { d: "M3 10 2 5l18-4 1 5L3 10M7 4l3 4M13 3l3 4M3 14h18" }],
    ],

    /* Main navigation */

    home: [
        ["path", { d: "m3 10 9-7 9 7" }],
        ["path", { d: "M5 9v12h14V9M9 21v-8h6v8" }],
    ],

    compass: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "m16 8-2.5 5.5L8 16l2.5-5.5L16 8Z" }],
    ],

    sparkles: [
        ["path", { d: "m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z" }],
        ["path", { d: "M19 2v4M17 4h4M5 18v4M3 20h4" }],
    ],

    heart: [
        ["path", { d: "M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z" }],
    ],

    bookmark: [
        ["path", { d: "M6 3h12v18l-6-4-6 4V3Z" }],
    ],

    user: [
        ["circle", { cx: 12, cy: 8, r: 4 }],
        ["path", { d: "M4 21v-2a8 8 0 0 1 16 0v2" }],
    ],

    users: [
        ["circle", { cx: 9, cy: 8, r: 3 }],
        ["path", { d: "M2 21v-2a7 7 0 0 1 14 0v2M16 5a3 3 0 0 1 0 6M18 14a5 5 0 0 1 4 5v2" }],
    ],

    /* Search and discovery */

    search: [
        ["circle", { cx: 11, cy: 11, r: 7 }],
        ["path", { d: "m16 16 5 5" }],
    ],

    filter: [
        ["path", { d: "M3 5h18l-7 8v6l-4 2v-8L3 5Z" }],
    ],

    sliders: [
        ["path", { d: "M4 7h5M13 7h7M4 17h9M17 17h3" }],
        ["circle", { cx: 11, cy: 7, r: 2 }],
        ["circle", { cx: 15, cy: 17, r: 2 }],
    ],

    grid: [
        ["rect", { x: 3, y: 3, width: 7, height: 7, rx: 1 }],
        ["rect", { x: 14, y: 3, width: 7, height: 7, rx: 1 }],
        ["rect", { x: 3, y: 14, width: 7, height: 7, rx: 1 }],
        ["rect", { x: 14, y: 14, width: 7, height: 7, rx: 1 }],
    ],

    list: [
        ["path", { d: "M8 6h13M8 12h13M8 18h13" }],
        ["circle", { cx: 3.5, cy: 6, r: 0.8 }],
        ["circle", { cx: 3.5, cy: 12, r: 0.8 }],
        ["circle", { cx: 3.5, cy: 18, r: 0.8 }],
    ],

    sort: [
        ["path", { d: "M4 7h16M4 12h11M4 17h6M18 13v8M15 18l3 3 3-3" }],
    ],

    /* Navigation controls */

    arrowLeft: [
        ["path", { d: "M20 12H4m7-7-7 7 7 7" }],
    ],

    arrowRight: [
        ["path", { d: "M4 12h16m-7-7 7 7-7 7" }],
    ],

    arrowUp: [
        ["path", { d: "M12 20V4m-7 7 7-7 7 7" }],
    ],

    arrowDown: [
        ["path", { d: "M12 4v16m-7-7 7 7 7-7" }],
    ],

    chevronLeft: [
        ["path", { d: "m15 18-6-6 6-6" }],
    ],

    chevronRight: [
        ["path", { d: "m9 18 6-6-6-6" }],
    ],

    chevronDown: [
        ["path", { d: "m6 9 6 6 6-6" }],
    ],

    chevronUp: [
        ["path", { d: "m6 15 6-6 6 6" }],
    ],

    menu: [
        ["path", { d: "M3 6h18M3 12h18M3 18h18" }],
    ],

    more: [
        ["circle", { cx: 5, cy: 12, r: 1 }],
        ["circle", { cx: 12, cy: 12, r: 1 }],
        ["circle", { cx: 19, cy: 12, r: 1 }],
    ],

    /* General actions */

    plus: [
        ["path", { d: "M12 5v14M5 12h14" }],
    ],

    minus: [
        ["path", { d: "M5 12h14" }],
    ],

    check: [
        ["path", { d: "m5 12 4 4L19 6" }],
    ],

    close: [
        ["path", { d: "m6 6 12 12M18 6 6 18" }],
    ],

    refresh: [
        ["path", { d: "M20 11a8 8 0 0 0-14-5L3 9M3 3v6h6M4 13a8 8 0 0 0 14 5l3-3M21 21v-6h-6" }],
    ],

    edit: [
        ["path", { d: "m14 5 5 5M4 20l4-1 12-12-4-4L4 15l-1 6 1-1Z" }],
    ],

    trash: [
        ["path", { d: "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7" }],
    ],

    save: [
        ["path", { d: "M4 3h13l4 4v14H3V3h1Z" }],
        ["path", { d: "M7 3v7h10V3M7 21v-7h10v7" }],
    ],

    externalLink: [
        ["path", { d: "M14 3h7v7M21 3 10 14M19 13v8H3V5h8" }],
    ],

    /* Cinematic information */

    star: [
        ["path", { d: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z" }],
    ],

    starHalf: [
        ["path", { d: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z" }],
        ["path", {
            d: "M12 3 9.2 8.7 3 9.6l4.5 4.4-1.1 6.2 5.6-3V3Z",
            fill: "currentColor",
            stroke: "none",
        }],
    ],

    play: [
        ["path", { d: "m8 5 12 7-12 7V5Z" }],
    ],

    clock: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "M12 7v5l3 2" }],
    ],

    calendar: [
        ["rect", { x: 3, y: 5, width: 18, height: 16, rx: 2 }],
        ["path", { d: "M7 3v4M17 3v4M3 10h18" }],
    ],

    tag: [
        ["path", { d: "M3 3h8l10 10-8 8L3 11V3Z" }],
        ["circle", { cx: 7.5, cy: 7.5, r: 1 }],
    ],

    image: [
        ["rect", { x: 3, y: 3, width: 18, height: 18, rx: 2 }],
        ["circle", { cx: 8.5, cy: 8.5, r: 2 }],
        ["path", { d: "m3 17 5-5 4 4 4-5 5 5" }],
    ],

    chart: [
        ["path", { d: "M3 3v18h18M7 16v-4M12 16V7M17 16v-6" }],
    ],

    trending: [
        ["path", { d: "m3 17 6-6 4 4 8-8M15 7h6v6" }],
    ],

    /* Authentication and security */

    login: [
        ["path", { d: "M14 4h7v16h-7M3 12h13m-5-5 5 5-5 5" }],
    ],

    logout: [
        ["path", { d: "M10 4H3v16h7M8 12h13m-5-5 5 5-5 5" }],
    ],

    lock: [
        ["rect", { x: 5, y: 10, width: 14, height: 11, rx: 2 }],
        ["path", { d: "M8 10V7a4 4 0 0 1 8 0v3M12 14v3" }],
    ],

    shield: [
        ["path", { d: "m12 3 8 3v6c0 4-3 7-8 9-5-2-8-5-8-9V6l8-3Z" }],
    ],

    shieldCheck: [
        ["path", { d: "m12 3 8 3v6c0 4-3 7-8 9-5-2-8-5-8-9V6l8-3Z" }],
        ["path", { d: "m8 12 3 3 5-6" }],
    ],

    eye: [
        ["path", { d: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7Z" }],
        ["circle", { cx: 12, cy: 12, r: 3 }],
    ],

    eyeOff: [
        ["path", { d: "m3 3 18 18M10 5c6-1 10 4 12 7-1 2-3 4-5 5M6 6c-2 2-3 4-4 6 2 4 6 7 10 7l3-1M10 10a3 3 0 0 0 4 4" }],
    ],

    settings: [
        ["circle", { cx: 12, cy: 12, r: 3 }],
        ["path", { d: "m9 3-1 3-3 1-2 4 2 2v3l3 2 1 3h6l1-3 3-2v-3l2-2-2-4-3-1-1-3H9Z" }],
    ],

    /* Artificial intelligence */

    message: [
        ["path", { d: "M21 11a8 8 0 0 1-8 8H8l-5 3 1.5-6A8 8 0 1 1 21 11Z" }],
    ],

    send: [
        ["path", { d: "M22 2 9 15M22 2l-7 20-6-7-7-6L22 2Z" }],
    ],

    robot: [
        ["rect", { x: 4, y: 7, width: 16, height: 13, rx: 3 }],
        ["path", { d: "M12 7V3M2 11v5M22 11v5M9 16h6" }],
        ["circle", { cx: 9, cy: 11.5, r: 1 }],
        ["circle", { cx: 15, cy: 11.5, r: 1 }],
    ],

    lightbulb: [
        ["path", { d: "M8 16c0-3-3-4-3-8a7 7 0 0 1 14 0c0 4-3 5-3 8H8ZM9 20h6M10 23h4" }],
    ],

    brain: [
        ["path", { d: "M12 5a4 4 0 0 0-7 2 4 4 0 0 0-2 7 4 4 0 0 0 5 5c0 3 4 3 4 0V5ZM12 5a4 4 0 0 1 7 2 4 4 0 0 1 2 7 4 4 0 0 1-5 5c0 3-4 3-4 0M5 10h3M16 10h3M8 15v2M16 15v2" }],
    ],

    /* Feedback and status */

    info: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "M12 11v6M12 7h.01" }],
    ],

    checkCircle: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "m8 12 3 3 5-6" }],
    ],

    alertCircle: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "M12 7v6M12 17h.01" }],
    ],

    alertTriangle: [
        ["path", { d: "M12 3 22 21H2L12 3Z" }],
        ["path", { d: "M12 9v5M12 17h.01" }],
    ],

    helpCircle: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["path", { d: "M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3M12 17h.01" }],
    ],

    wifiOff: [
        ["path", { d: "m3 3 18 18M3 9l2-2M9 5a17 17 0 0 1 13 4M6 13l3-2M13 10a11 11 0 0 1 5 3M9 17a5 5 0 0 1 6 0M12 21h.01" }],
    ],

    /* Additional utilities */

    globe: [
        ["circle", { cx: 12, cy: 12, r: 9 }],
        ["ellipse", { cx: 12, cy: 12, rx: 4, ry: 9 }],
        ["path", { d: "M3 12h18" }],
    ],

    database: [
        ["ellipse", { cx: 12, cy: 5, rx: 8, ry: 3 }],
        ["path", { d: "M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0" }],
    ],

    monitor: [
        ["rect", { x: 2, y: 3, width: 20, height: 14, rx: 2 }],
        ["path", { d: "M12 17v4M7 21h10" }],
    ],

    smartphone: [
        ["rect", { x: 6, y: 2, width: 12, height: 20, rx: 3 }],
        ["path", { d: "M11 18h2" }],
    ],

};

/* ============================================================
   ICON ALIASES
   ============================================================ */

const ICON_ALIASES = Object.freeze({

    explore: "compass",

    forYou: "sparkles",

    assistant: "sparkles",

    favorites: "heart",

    watchlist: "bookmark",

    profile: "user",

    movie: "film",

    rating: "star",

    success: "checkCircle",

    error: "alertCircle",

    warning: "alertTriangle",

    offline: "wifiOff",

    signIn: "login",

    signOut: "logout",

    x: "close",

});

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function resolveIconName(name) {

    if (
        typeof name !== "string"
        || !name.trim()
    ) {

        throw new TypeError(
            "Icon name must be a non-empty string."
        );
    }

    return Object.hasOwn(ICON_ALIASES, name)

        ? ICON_ALIASES[name]

        : name;
}

function validateSize(size) {

    if (
        !Number.isFinite(size)
        || size <= 0
        || size > 512
    ) {

        throw new TypeError(
            "Invalid icon size."
        );
    }
}

function validateStrokeWidth(strokeWidth) {

    if (
        !Number.isFinite(strokeWidth)
        || strokeWidth <= 0
        || strokeWidth > 10
    ) {

        throw new TypeError(
            "Invalid icon stroke width."
        );
    }
}

/* ============================================================
   SVG NODE CREATION
   ============================================================ */

function createSVGNode(
    tagName,
    attributes = {}
) {

    const element = document.createElementNS(

        SVG_NAMESPACE,

        tagName
    );

    for (
        const [name, value]
        of Object.entries(attributes)
    ) {

        element.setAttribute(

            name,

            String(value)
        );
    }

    return element;
}

/* ============================================================
   PUBLIC ICON CREATION
   ============================================================ */

export function createIcon(

    name,

    {

        size = DEFAULT_SIZE,

        strokeWidth = DEFAULT_STROKE_WIDTH,

        className = "",

        filled = false,

        label = null,

    } = {}

) {

    validateSize(size);

    validateStrokeWidth(strokeWidth);

    if (typeof filled !== "boolean") {

        throw new TypeError(
            "Filled must be a boolean."
        );
    }

    const resolvedName =
        resolveIconName(name);

    const iconName = Object.hasOwn(
        ICONS,
        resolvedName
    )

        ? resolvedName

        : "helpCircle";

    const svg = createSVGNode(

        "svg",

        {

            xmlns: SVG_NAMESPACE,

            viewBox: "0 0 24 24",

            width: size,

            height: size,

            fill:
                filled ? "currentColor" : "none",

            stroke: "currentColor",

            "stroke-width": strokeWidth,

            "stroke-linecap": "round",

            "stroke-linejoin": "round",

            focusable: "false",

        }
    );

    svg.setAttribute(

        "class",

        [
            "icon",
            `icon-${iconName}`,
            className,
        ]

            .filter(Boolean)

            .join(" ")
    );

    if (
        typeof label === "string"
        && label.trim()
    ) {

        svg.setAttribute("role", "img");

        svg.setAttribute(
            "aria-label",
            label.trim()
        );

    } else {

        svg.setAttribute(
            "aria-hidden",
            "true"
        );
    }

    for (
        const [tagName, attributes]
        of ICONS[iconName]
    ) {

        svg.appendChild(

            createSVGNode(

                tagName,

                attributes
            )
        );
    }

    return svg;
}

/* ============================================================
   ICON REGISTRY UTILITIES
   ============================================================ */

export function hasIcon(name) {

    if (
        typeof name !== "string"
        || !name.trim()
    ) {

        return false;
    }

    return Object.hasOwn(

        ICONS,

        resolveIconName(name)
    );
}

export function getAvailableIcons({

    includeAliases = false,

} = {}) {

    const names = Object.keys(ICONS);

    if (includeAliases) {

        return [

            ...names,

            ...Object.keys(ICON_ALIASES),

        ].sort();
    }

    return names.sort();
}

/* ============================================================
   ICON REPLACEMENT
   ============================================================ */

export function replaceIcon(

    element,

    name,

    options = {}

) {

    if (!(element instanceof Element)) {

        throw new TypeError(
            "A valid DOM element is required."
        );
    }

    const icon = createIcon(

        name,

        options
    );

    element.replaceWith(icon);

    return icon;
}

/* ============================================================
   PUBLIC ICON SYSTEM
   ============================================================ */

export const icons = Object.freeze({

    createIcon,

    hasIcon,

    getAvailableIcons,

    replaceIcon,

});

export default icons;
