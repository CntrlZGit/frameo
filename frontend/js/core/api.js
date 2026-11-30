
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { API_CONFIG } from "./config.js";

import {
    getSessionToken,
    clearSession,
} from "./state.js";

/* ============================================================
   API ERROR CLASS
   ============================================================ */

export class APIError extends Error {

    constructor(
        message,
        {
            status = 0,
            code = "api_error",
            details = [],
            retryAfter = null,
        } = {}
    ) {

        super(message);

        this.name = "APIError";

        this.status = status;

        this.code = code;

        this.details = details;

        this.retryAfter = retryAfter;
    }

    get isUnauthorized() {

        return this.status === 401;
    }

    get isForbidden() {

        return this.status === 403;
    }

    get isNotFound() {

        return this.status === 404;
    }

    get isValidationError() {

        return this.status === 422;
    }

    get isRateLimited() {

        return this.status === 429;
    }

    get isServerError() {

        return this.status >= 500;
    }

    get isNetworkError() {

        return this.code === "network_error";
    }

    get isTimeout() {

        return this.code === "request_timeout";
    }
}

/* ============================================================
   DEFAULT ERROR MESSAGES
   ============================================================ */

const ERROR_MESSAGES = Object.freeze({

    400: "The request could not be processed.",

    401: "Please sign in to continue.",

    403: "You do not have permission to perform this action.",

    404: "The requested resource was not found.",

    405: "This operation is not supported.",

    409: "The request conflicts with existing data.",

    413: "The request is too large.",

    422: "Please check the information you entered.",

    429: "Too many requests. Please try again later.",

    500: "An unexpected server error occurred.",

    502: "An external service returned an invalid response.",

    503: "This service is temporarily unavailable.",

    504: "The service took too long to respond.",

});

const ALLOWED_METHODS = new Set([

    "GET",

    "POST",

    "PUT",

    "PATCH",

    "DELETE",

]);

/* ============================================================
   API ENDPOINT GENERATION
   ============================================================ */

export function buildEndpoint(
    endpoint,
    params = {}
) {

    if (
        typeof endpoint !== "string"
        || !endpoint.startsWith("/")
        || endpoint.startsWith("//")
        || /[\\?#\s]/.test(endpoint)
    ) {
        throw new TypeError(
            "Invalid API endpoint."
        );
    }

    const resolved = endpoint.replace(

        /:([A-Za-z][A-Za-z0-9_]*)/g,

        (_, parameterName) => {

            if (
                !Object.hasOwn(params, parameterName)
            ) {
                throw new TypeError(
                    `Missing endpoint parameter: ${parameterName}`
                );
            }

            const value = params[parameterName];

            if (
                typeof value !== "number"
                || !Number.isSafeInteger(value)
                || value < 1
            ) {
                throw new TypeError(
                    `Invalid endpoint parameter: ${parameterName}`
                );
            }

            return String(value);
        }
    );

    // Reject unresolved parameters and unsafe path segments.

    if (
        !/^\/[A-Za-z0-9/_-]*$/.test(resolved)
        || resolved.includes("//")
    ) {
        throw new TypeError(
            "Invalid resolved API endpoint."
        );
    }

    return resolved;
}

/* ============================================================
   API URL GENERATION
   ============================================================ */

export function buildAPIUrl(
    endpoint,
    {
        params = {},
        query = {},
    } = {}
) {

    const resolvedEndpoint = buildEndpoint(
        endpoint,
        params
    );

    const baseUrl = API_CONFIG.baseUrl.replace(
        /\/+$/,
        ""
    );

    const url = new URL(
        `${baseUrl}${resolvedEndpoint}`
    );

    if (
        query === null
        || typeof query !== "object"
        || Array.isArray(query)
    ) {
        throw new TypeError(
            "Query parameters must be an object."
        );
    }

    for (
        const [key, value]
        of Object.entries(query)
    ) {

        if (
            value === undefined
            || value === null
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
                `Invalid query parameter: ${key}`
            );
        }

        if (
            typeof value === "number"
            && !Number.isFinite(value)
        ) {
            throw new TypeError(
                `Invalid numeric query parameter: ${key}`
            );
        }

        url.searchParams.set(
            key,
            String(value)
        );
    }

    return url.href;
}

/* ============================================================
   REQUEST CANCELLATION AND TIMEOUTS
   ============================================================ */

function createRequestController(
    externalSignal,
    timeout
) {

    const controller = new AbortController();

    let timedOut = false;

    const abortFromExternalSignal = () => {

        controller.abort(
            externalSignal.reason
        );
    };

    if (externalSignal) {

        if (externalSignal.aborted) {

            abortFromExternalSignal();

        } else {

            externalSignal.addEventListener(
                "abort",
                abortFromExternalSignal,
                { once: true }
            );
        }
    }

    const timeoutId = window.setTimeout(
        () => {

            if (!controller.signal.aborted) {

                timedOut = true;

                controller.abort();
            }

        },
        timeout
    );

    return {

        signal: controller.signal,

        hasTimedOut() {

            return timedOut;
        },

        cleanup() {

            window.clearTimeout(timeoutId);

            externalSignal?.removeEventListener(
                "abort",
                abortFromExternalSignal
            );
        },

    };
}

/* ============================================================
   RESPONSE PROCESSING
   ============================================================ */

async function readResponse(response) {

    if (
        response.status === 204
        || response.status === 205
    ) {
        return null;
    }

    const contentType =
        response.headers.get("Content-Type") || "";

    if (
        contentType.includes("application/json")
        || contentType.includes("+json")
    ) {

        try {

            return await response.json();

        } catch (error) {

            if (error?.name === "AbortError") {

                throw error;
            }

            if (!response.ok) {

                return null;
            }

            throw new APIError(
                "The server returned invalid JSON.",
                {
                    status: response.status,
                    code: "invalid_response",
                }
            );
        }
    }

    if (!response.ok) {

        return null;
    }

    throw new APIError(
        "The server returned an unexpected response.",
        {
            status: response.status,
            code: "invalid_response",
        }
    );
}

/* Retry-After header */

function parseRetryAfter(response) {

    const value = response.headers.get(
        "Retry-After"
    );

    if (!value) {

        return null;
    }

    if (/^\d+$/.test(value)) {

        const seconds = Number(value);

        if (
            Number.isFinite(seconds)
            && seconds >= 0
        ) {
            return Math.min(seconds, 86400);
        }
    }

    const date = Date.parse(value);

    if (Number.isFinite(date)) {

        const seconds = Math.ceil(
            (date - Date.now()) / 1000
        );

        return Math.min(
            Math.max(0, seconds),
            86400
        );
    }

    return null;
}

/* Structured API errors */

function buildAPIError(
    response,
    payload
) {

    const errorData = payload?.error;

    const status = response.status;

    const defaultMessage =
        ERROR_MESSAGES[status]
        || "The request could not be completed.";

    const message = (
        status < 500
        && typeof errorData?.message === "string"
        && errorData.message.trim()
    )
        ? errorData.message.slice(0, 500)
        : defaultMessage;

    const code = (
        typeof errorData?.code === "string"
        && /^[a-zA-Z0-9_-]{1,100}$/.test(
            errorData.code
        )
    )
        ? errorData.code
        : `http_${status}`;

    const details = (
        status < 500
        && Array.isArray(errorData?.details)
    )
        ? errorData.details.slice(0, 50)
        : [];

    return new APIError(
        message,
        {
            status,
            code,
            details,
            retryAfter: parseRetryAfter(response),
        }
    );
}

/* ============================================================
   AUTHENTICATION HANDLING
   ============================================================ */

function handleUnauthorizedResponse(
    error,
    requestToken
) {

    if (
        error.status !== 401
        || !requestToken
    ) {
        return;
    }

    const currentToken = getSessionToken();

    // A delayed response must not clear a newer session.

    if (currentToken !== requestToken) {

        return;
    }

    clearSession();
}

/* ============================================================
   CORE API REQUEST
   ============================================================ */

export async function apiRequest(
    endpoint,
    {
        method = "GET",
        params = {},
        query = {},
        body = undefined,
        authenticated = false,
        timeout = API_CONFIG.timeout,
        signal = null,
    } = {}
) {

    const normalizedMethod =
        String(method).toUpperCase();

    if (
        !ALLOWED_METHODS.has(normalizedMethod)
    ) {
        throw new TypeError(
            "Unsupported HTTP method."
        );
    }

    if (
        !Number.isFinite(timeout)
        || timeout <= 0
        || timeout > 300000
    ) {
        throw new TypeError(
            "Invalid request timeout."
        );
    }

    if (
        normalizedMethod === "GET"
        && body !== undefined
    ) {
        throw new TypeError(
            "GET requests cannot contain a body."
        );
    }

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {
        throw new TypeError(
            "Invalid request cancellation signal."
        );
    }

    signal?.throwIfAborted();

    /* Resolve API URL */

    const url = buildAPIUrl(
        endpoint,
        {
            params,
            query,
        }
    );

    /* Prepare request headers */

    const headers = new Headers({

        "Accept": "application/json",

    });

    let serializedBody;

    if (body !== undefined) {

        serializedBody = JSON.stringify(body);

        if (serializedBody === undefined) {

            throw new TypeError(
                "Invalid JSON request body."
            );
        }

        headers.set(
            "Content-Type",
            "application/json"
        );
    }

    /* Attach user session token when required */

    let requestToken = null;

    if (authenticated) {

        requestToken = getSessionToken();

        if (!requestToken) {

            throw new APIError(
                "Please sign in to continue.",
                {
                    status: 401,
                    code: "authentication_required",
                }
            );
        }

        headers.set(
            "Authorization",
            `Bearer ${requestToken}`
        );
    }

    /* Initialize timeout and cancellation */

    const requestController =
        createRequestController(
            signal,
            timeout
        );

    try {

        /* Execute HTTP request */

        const response = await fetch(
            url,
            {

                method: normalizedMethod,

                headers,

                body: serializedBody,

                signal: requestController.signal,

                credentials: "omit",

                cache: "no-store",

                redirect: "error",

            }
        );

        /* Read server response */

        const payload = await readResponse(
            response
        );

        requestController.signal.throwIfAborted();

        /* Reject responses from previous sessions */

        if (
            requestToken
            && getSessionToken() !== requestToken
        ) {
            throw new DOMException(
                "The user session has changed.",
                "AbortError"
            );
        }

        /* Handle unsuccessful responses */

        if (!response.ok) {

            const error = buildAPIError(
                response,
                payload
            );

            handleUnauthorizedResponse(
                error,
                requestToken
            );

            throw error;
        }

        return payload;

    } catch (error) {

        /* Preserve navigation cancellation */

        if (signal?.aborted) {

            throw new DOMException(
                "The request was cancelled.",
                "AbortError"
            );
        }

        /* Handle request timeouts */

        if (requestController.hasTimedOut()) {

            throw new APIError(
                "The request took too long. Please try again.",
                {
                    code: "request_timeout",
                }
            );
        }

        if (error?.name === "AbortError") {

            throw error;
        }

        /* Preserve structured API errors */

        if (error instanceof APIError) {

            throw error;
        }

        /* Handle connection failures */

        if (error instanceof TypeError) {

            throw new APIError(
                "Unable to connect to FRAMEO. Please check your connection and try again.",
                {
                    code: "network_error",
                }
            );
        }

        /* Handle unexpected request failures */

        throw new APIError(
            "An unexpected request error occurred.",
            {
                code: "request_failed",
            }
        );

    } finally {

        requestController.cleanup();
    }
}

/* ============================================================
   HTTP METHOD HELPERS
   ============================================================ */

export function apiGet(
    endpoint,
    options = {}
) {

    return apiRequest(
        endpoint,
        {
            ...options,
            method: "GET",
        }
    );
}

export function apiPost(
    endpoint,
    body = undefined,
    options = {}
) {

    return apiRequest(
        endpoint,
        {
            ...options,
            body,
            method: "POST",
        }
    );
}

export function apiPut(
    endpoint,
    body = undefined,
    options = {}
) {

    return apiRequest(
        endpoint,
        {
            ...options,
            body,
            method: "PUT",
        }
    );
}

export function apiPatch(
    endpoint,
    body = undefined,
    options = {}
) {

    return apiRequest(
        endpoint,
        {
            ...options,
            body,
            method: "PATCH",
        }
    );
}

export function apiDelete(
    endpoint,
    options = {}
) {

    return apiRequest(
        endpoint,
        {
            ...options,
            method: "DELETE",
        }
    );
}

/* ============================================================
   ERROR MESSAGE UTILITIES
   ============================================================ */

export function getAPIErrorMessage(error) {

    if (error instanceof APIError) {

        return error.message;
    }

    if (error?.name === "AbortError") {

        return "The operation was cancelled.";
    }

    return "An unexpected error occurred. Please try again.";
}

export function isRequestCancelled(error) {

    return error?.name === "AbortError";
}

/* ============================================================
   PUBLIC API CLIENT
   ============================================================ */

export const api = Object.freeze({

    request: apiRequest,

    get: apiGet,

    post: apiPost,

    put: apiPut,

    patch: apiPatch,

    delete: apiDelete,

});

export default api;
