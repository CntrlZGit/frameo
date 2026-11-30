
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

/* ============================================================
   DOM SELECTORS
   ============================================================ */

export function $(selector, root = document) {

    return root.querySelector(selector);
}

export function $$(selector, root = document) {

    return Array.from(
        root.querySelectorAll(selector)
    );
}

export function getElementById(id) {

    return document.getElementById(id);
}

export function requireElement(selector, root = document) {

    const element = $(selector, root);

    if (!element) {

        throw new Error(
            `Required DOM element not found: ${selector}`
        );
    }

    return element;
}

/* ============================================================
   SAFE HTML ELEMENTS
   ============================================================ */

const ALLOWED_TAGS = new Set([

    "a",
    "article",
    "aside",
    "button",
    "div",
    "dl",
    "dt",
    "dd",
    "dialog",
    "fieldset",
    "figcaption",
    "figure",
    "footer",
    "form",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "img",
    "input",
    "label",
    "legend",
    "li",
    "main",
    "nav",
    "ol",
    "option",
    "p",
    "section",
    "select",
    "small",
    "span",
    "strong",
    "table",
    "tbody",
    "td",
    "textarea",
    "th",
    "thead",
    "time",
    "tr",
    "ul",

]);

/* ============================================================
   SAFE ATTRIBUTES
   ============================================================ */

const ALLOWED_ATTRIBUTES = new Set([

    "id",
    "class",
    "title",
    "role",
    "name",
    "type",
    "value",
    "placeholder",
    "autocomplete",
    "autocapitalize",
    "spellcheck",
    "inputmode",
    "maxlength",
    "minlength",
    "min",
    "max",
    "step",
    "pattern",
    "required",
    "disabled",
    "readonly",
    "checked",
    "selected",
    "multiple",
    "hidden",
    "tabindex",
    "for",
    "alt",
    "width",
    "height",
    "loading",
    "decoding",
    "datetime",
    "href",
    "src",
    "target",
    "rel",
    "referrerpolicy",

]);

const BOOLEAN_ATTRIBUTES = new Set([

    "required",
    "disabled",
    "readonly",
    "checked",
    "selected",
    "multiple",
    "hidden",

]);

const ALLOWED_EXTERNAL_IMAGE_HOSTS = new Set([

    "image.tmdb.org",

]);

/* ============================================================
   URL VALIDATION
   ============================================================ */

export function getSafeUrl(
    value,
    {
        image = false,
    } = {}
) {

    if (
        typeof value !== "string"
        || !value.trim()
        || /[\u0000-\u001F\u007F\\]/.test(value)
    ) {

        return null;
    }

    try {

        const url = new URL(
            value,
            window.location.href
        );

        if (
            !["http:", "https:"].includes(
                url.protocol
            )
            || url.username
            || url.password
        ) {

            return null;
        }

        const isSameOrigin =
            url.origin === window.location.origin;

        if (isSameOrigin) {

            return url.href;
        }

        if (url.protocol !== "https:") {

            return null;
        }

        if (image) {

            if (
                !ALLOWED_EXTERNAL_IMAGE_HOSTS.has(
                    url.hostname
                )
                || url.port
            ) {

                return null;
            }
        }

        return url.href;

    } catch {

        return null;
    }
}

/* ============================================================
   ATTRIBUTE MANIPULATION
   ============================================================ */

export function setAttributes(
    element,
    attributes = {}
) {

    if (!(element instanceof HTMLElement)) {

        throw new TypeError(
            "A valid HTML element is required."
        );
    }

    if (
        attributes === null
        || typeof attributes !== "object"
        || Array.isArray(attributes)
    ) {

        throw new TypeError(
            "Attributes must be an object."
        );
    }

    for (
        const [rawName, value]
        of Object.entries(attributes)
    ) {

        const name =
            rawName.toLowerCase();

        const isCustomAttribute =
            /^(aria|data)-[a-z0-9_-]+$/.test(name);

        if (
            !ALLOWED_ATTRIBUTES.has(name)
            && !isCustomAttribute
        ) {

            throw new TypeError(
                `Unsupported HTML attribute: ${name}`
            );
        }

        if (
            value === null
            || value === undefined
        ) {

            element.removeAttribute(name);

            continue;
        }

        if (BOOLEAN_ATTRIBUTES.has(name)) {

            if (typeof value !== "boolean") {

                throw new TypeError(
                    `${name} must be a boolean.`
                );
            }

            element.toggleAttribute(
                name,
                value
            );

            continue;
        }

        if (
            !["string", "number", "boolean"].includes(
                typeof value
            )
        ) {

            throw new TypeError(
                `Invalid value for attribute: ${name}`
            );
        }

        if (
            name === "href"
            || name === "src"
        ) {

            const validElement =
                (
                    name === "href"
                    && element.tagName === "A"
                )
                || (
                    name === "src"
                    && element.tagName === "IMG"
                );

            if (!validElement) {

                throw new TypeError(
                    `Unsupported URL attribute: ${name}`
                );
            }

            const safeUrl = getSafeUrl(
                String(value),
                {
                    image: name === "src",
                }
            );

            if (!safeUrl) {

                element.removeAttribute(name);

                continue;
            }

            element.setAttribute(
                name,
                safeUrl
            );

            continue;
        }

        if (
            name === "target"
            && !["_self", "_blank"].includes(value)
        ) {

            throw new TypeError(
                "Unsupported link target."
            );
        }

        element.setAttribute(
            name,
            String(value)
        );
    }

    if (
        element.tagName === "A"
        && element.getAttribute("target") === "_blank"
    ) {

        element.relList.add(
            "noopener",
            "noreferrer"
        );
    }

    return element;
}

/* ============================================================
   SAFE TEXT MANIPULATION
   ============================================================ */

export function setText(element, value) {

    if (!(element instanceof Node)) {

        throw new TypeError(
            "A valid DOM node is required."
        );
    }

    element.textContent =
        value === null || value === undefined

            ? ""

            : String(value);

    return element;
}

export function createText(value) {

    return document.createTextNode(

        value === null || value === undefined

            ? ""

            : String(value)
    );
}

/* ============================================================
   CHILD NODE MANAGEMENT
   ============================================================ */

export function appendChildren(
    parent,
    ...children
) {

    if (
        !(parent instanceof Element)
        && !(parent instanceof DocumentFragment)
    ) {

        throw new TypeError(
            "A valid parent element is required."
        );
    }

    function appendChild(child) {

        if (
            child === null
            || child === undefined
            || typeof child === "boolean"
        ) {

            return;
        }

        if (Array.isArray(child)) {

            child.forEach(appendChild);

            return;
        }

        if (child instanceof Node) {

            parent.appendChild(child);

            return;
        }

        if (
            typeof child === "string"
            || typeof child === "number"
        ) {

            parent.appendChild(
                createText(child)
            );

            return;
        }

        throw new TypeError(
            "Unsupported child element."
        );
    }

    children.forEach(appendChild);

    return parent;
}

/* ============================================================
   ELEMENT CREATION
   ============================================================ */

export function createElement(

    tagName,

    {

        className = "",

        text = null,

        attributes = {},

        children = [],

    } = {}

) {

    if (
        typeof tagName !== "string"
        || !ALLOWED_TAGS.has(
            tagName.toLowerCase()
        )
    ) {

        throw new TypeError(
            "Unsupported HTML element."
        );
    }

    const element =
        document.createElement(
            tagName.toLowerCase()
        );

    if (className) {

        element.className =
            String(className);
    }

    setAttributes(
        element,
        attributes
    );

    // Dynamic content is inserted as text, never as HTML.

    if (
        text !== null
        && text !== undefined
    ) {

        setText(
            element,
            text
        );
    }

    appendChildren(
        element,
        children
    );

    return element;
}

/* ============================================================
   DOCUMENT FRAGMENTS
   ============================================================ */

export function createFragment(...children) {

    const fragment =
        document.createDocumentFragment();

    appendChildren(
        fragment,
        ...children
    );

    return fragment;
}

/* ============================================================
   CONTENT MANAGEMENT
   ============================================================ */

export function clearElement(element) {

    element.replaceChildren();

    return element;
}

export function replaceContent(
    element,
    ...children
) {

    const fragment =
        createFragment(...children);

    element.replaceChildren(fragment);

    return element;
}

export function removeElement(element) {

    element?.remove();
}

/* ============================================================
   CLASS MANAGEMENT
   ============================================================ */

export function addClass(
    element,
    ...classNames
) {

    element.classList.add(
        ...classNames.filter(Boolean)
    );

    return element;
}

export function removeClass(
    element,
    ...classNames
) {

    element.classList.remove(
        ...classNames.filter(Boolean)
    );

    return element;
}

export function toggleClass(
    element,
    className,
    force = undefined
) {

    if (force === undefined) {

        return element.classList.toggle(
            className
        );
    }

    return element.classList.toggle(
        className,
        Boolean(force)
    );
}

export function hasClass(
    element,
    className
) {

    return element.classList.contains(
        className
    );
}

/* ============================================================
   VISIBILITY MANAGEMENT
   ============================================================ */

export function showElement(element) {

    element.hidden = false;

    return element;
}

export function hideElement(element) {

    element.hidden = true;

    return element;
}

export function setVisibility(
    element,
    visible
) {

    element.hidden = !Boolean(visible);

    return element;
}

export function setDisabled(
    element,
    disabled = true
) {

    element.toggleAttribute(
        "disabled",
        Boolean(disabled)
    );

    return element;
}

export function setBusy(
    element,
    busy = true
) {

    element.setAttribute(
        "aria-busy",
        String(Boolean(busy))
    );

    return element;
}

/* ============================================================
   EVENT MANAGEMENT
   ============================================================ */

export function on(

    element,

    eventName,

    handler,

    options = {}

) {

    if (!(element instanceof EventTarget)) {

        throw new TypeError(
            "Invalid event target."
        );
    }

    if (typeof handler !== "function") {

        throw new TypeError(
            "Event handler must be a function."
        );
    }

    element.addEventListener(

        eventName,

        handler,

        options
    );

    return function cleanup() {

        element.removeEventListener(

            eventName,

            handler,

            options
        );
    };
}

/* Event delegation */

export function delegate(

    root,

    eventName,

    selector,

    handler,

    options = {}

) {

    if (typeof handler !== "function") {

        throw new TypeError(
            "Event handler must be a function."
        );
    }

    const listener = event => {

        if (!(event.target instanceof Element)) {

            return;
        }

        const matched =
            event.target.closest(selector);

        if (
            !matched
            || !root.contains(matched)
        ) {

            return;
        }

        handler(
            event,
            matched
        );
    };

    return on(

        root,

        eventName,

        listener,

        options
    );
}

/* ============================================================
   IMAGE CREATION
   ============================================================ */

export function createImage({
    src,
    alt = "",
    className = "",
    fallback = null,
    lazy = true,
} = {}) {

    const safeSource = getSafeUrl(
        src,
        { image: true }
    );

    const safeFallback = getSafeUrl(
        fallback,
        { image: true }
    );

    const image = createElement("img", {
        className,
        attributes: {
            alt,
            loading: lazy ? "lazy" : "eager",
            decoding: "async",
            referrerpolicy: "no-referrer",
        },
    });

    // Keep the image hidden until it loads successfully.

    image.classList.add("is-unavailable");

    image.addEventListener("load", () => {
        image.classList.remove("is-unavailable");
    });

    image.addEventListener("error", () => {

        image.classList.add("is-unavailable");

        if (
            safeFallback
            && image.src !== safeFallback
        ) {
            image.src = safeFallback;
        }
    });

    if (safeSource || safeFallback) {
        image.src = safeSource || safeFallback;
    }

    return image;
}

/* ============================================================
   ACCESSIBILITY UTILITIES
   ============================================================ */

export function focusElement(

    element,

    {

        preventScroll = true,

    } = {}

) {

    if (
        !(element instanceof HTMLElement)
        || !element.isConnected
    ) {

        return false;
    }

    element.focus({

        preventScroll,

    });

    return document.activeElement === element;
}

export function announce(message) {

    const announcer =
        getElementById("route-announcer");

    if (!announcer) {

        return;
    }

    setText(
        announcer,
        message
    );
}

export function scrollToTop({

    smooth = false,

} = {}) {

    const prefersReducedMotion =
        window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        ).matches;

    window.scrollTo({

        top: 0,

        left: 0,

        behavior:
            smooth && !prefersReducedMotion

                ? "smooth"

                : "instant",

    });
}

/* ============================================================
   PUBLIC DOM UTILITIES
   ============================================================ */

export const dom = Object.freeze({

    $,

    $$,

    getElementById,

    requireElement,

    getSafeUrl,

    setAttributes,

    setText,

    createText,

    appendChildren,

    createElement,

    createFragment,

    clearElement,

    replaceContent,

    removeElement,

    addClass,

    removeClass,

    toggleClass,

    hasClass,

    showElement,

    hideElement,

    setVisibility,

    setDisabled,

    setBusy,

    on,

    delegate,

    createImage,

    focusElement,

    announce,

    scrollToTop,

});

export default dom;
