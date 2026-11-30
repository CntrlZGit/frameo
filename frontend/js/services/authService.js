
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    API_ENDPOINTS,
    AUTH_CONFIG,
} from "../core/config.js";

import {
    apiGet,
    apiPost,
    apiPut,
    apiPatch,
    apiDelete,
    APIError,
} from "../core/api.js";

import {
    isAuthenticated,
    getCurrentUser,
    getSessionToken,
    getSessionExpiration,
    setSession,
    updateCurrentUser,
    clearSession,
} from "../core/state.js";

/* ============================================================
   SESSION MANAGEMENT
   ============================================================ */

let authenticationVersion = 0;

let expirationTimer = null;

const MAX_TIMER_DELAY = 2147483647;

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

export function validateUsername(username) {

    if (typeof username !== "string") {

        throw new TypeError(
            "Username must be a string."
        );
    }

    const normalized = username
        .trim()
        .toLowerCase();

    if (
        normalized.length < AUTH_CONFIG.usernameMinLength
        || normalized.length > AUTH_CONFIG.usernameMaxLength
        || !/^[a-z0-9_]+$/.test(normalized)
    ) {
        throw new TypeError(
            "Username must contain 3 to 32 letters, numbers or underscores."
        );
    }

    return normalized;
}

export function validatePassword(password) {

    if (typeof password !== "string") {

        throw new TypeError(
            "Password must be a string."
        );
    }

    const length = [...password].length;

    if (
        length < AUTH_CONFIG.passwordMinLength
        || length > AUTH_CONFIG.passwordMaxLength
    ) {
        throw new TypeError(
            "Password must contain between 12 and 128 characters."
        );
    }

    if (!password.trim()) {

        throw new TypeError(
            "Password cannot contain only whitespace."
        );
    }

    if (
        typeof password.isWellFormed === "function"
        && !password.isWellFormed()
    ) {
        throw new TypeError(
            "Password contains invalid characters."
        );
    }

    // Preserve the original password exactly.

    return password;
}

export function validateDisplayName(displayName) {

    if (typeof displayName !== "string") {

        throw new TypeError(
            "Display name must be a string."
        );
    }

    const normalized = displayName.trim();

    if (
        !normalized
        || [...normalized].length
            > AUTH_CONFIG.displayNameMaxLength
        || /[\p{C}\p{Zl}\p{Zp}]/u.test(normalized)
    ) {
        throw new TypeError(
            "Display name must contain between 1 and 80 printable characters."
        );
    }

    return normalized;
}

/* ============================================================
   RESPONSE VALIDATION
   ============================================================ */

function isObject(value) {

    return (
        value !== null
        && typeof value === "object"
        && !Array.isArray(value)
    );
}

function invalidResponse(message) {

    return new APIError(
        message,
        {
            code: "invalid_response",
        }
    );
}

function validateUserProfile(user) {

    if (
        !isObject(user)
        || !Number.isSafeInteger(user.user_id)
        || user.user_id < 1
        || typeof user.username !== "string"
        || typeof user.display_name !== "string"
        || typeof user.created_at !== "string"
        || typeof user.updated_at !== "string"
        || typeof user.is_active !== "boolean"
    ) {
        throw invalidResponse(
            "The server returned an invalid user profile."
        );
    }

    return {

        user_id: user.user_id,

        username: user.username,

        display_name: user.display_name,

        created_at: user.created_at,

        updated_at: user.updated_at,

        is_active: user.is_active,

    };
}

function validateSessionResponse(response) {

    if (
        !isObject(response)
        || typeof response.token !== "string"
        || !/^[A-Za-z0-9_-]{43}$/.test(response.token)
        || response.token_type !== "bearer"
        || !Number.isSafeInteger(response.expires_at)
        || response.expires_at
            <= Math.floor(Date.now() / 1000)
    ) {
        throw invalidResponse(
            "The server returned an invalid authentication session."
        );
    }

    const user = validateUserProfile(
        response.user
    );

    if (!user.is_active) {

        throw new APIError(
            "This user account is inactive.",
            {
                status: 403,
                code: "user_inactive",
            }
        );
    }

    return {

        user,

        token: response.token,

        token_type: response.token_type,

        expires_at: response.expires_at,

    };
}

function validateOperationResponse(response) {

    if (
        !isObject(response)
        || response.success !== true
        || typeof response.message !== "string"
    ) {
        throw invalidResponse(
            "The server returned an invalid operation response."
        );
    }

    return response;
}

/* ============================================================
   AUTHENTICATION CONCURRENCY
   ============================================================ */

function beginAuthenticationOperation() {

    authenticationVersion += 1;

    return authenticationVersion;
}

function ensureCurrentOperation(
    version,
    signal = null
) {

    signal?.throwIfAborted();

    if (version !== authenticationVersion) {

        throw new DOMException(
            "The authentication operation is no longer active.",
            "AbortError"
        );
    }
}

function requireSessionToken() {

    const token = getSessionToken();

    if (!token) {

        throw new APIError(
            "Please sign in to continue.",
            {
                status: 401,
                code: "authentication_required",
            }
        );
    }

    return token;
}

function ensureCurrentSession(
    expectedToken,
    signal = null
) {

    signal?.throwIfAborted();

    if (
        !expectedToken
        || getSessionToken() !== expectedToken
    ) {
        throw new DOMException(
            "The user session has changed.",
            "AbortError"
        );
    }
}

/* ============================================================
   SESSION EXPIRATION
   ============================================================ */

function cancelExpirationTimer() {

    if (expirationTimer !== null) {

        window.clearTimeout(expirationTimer);

        expirationTimer = null;
    }
}

export function clearLocalAuthentication() {

    beginAuthenticationOperation();

    cancelExpirationTimer();

    clearSession();
}

function scheduleSessionExpiration() {

    cancelExpirationTimer();

    const expiresAt = getSessionExpiration();

    const expectedToken = getSessionToken();

    if (
        expiresAt === null
        || !expectedToken
    ) {

        return;
    }

    const expirationTime = expiresAt * 1000;

    function checkExpiration() {

        expirationTimer = null;

        const currentToken = getSessionToken();

        // Do not affect a newer authentication session.

        if (
            currentToken
            && currentToken !== expectedToken
        ) {
            return;
        }

        const remainingTime =
            expirationTime - Date.now();

        if (remainingTime <= 0) {

            if (!isAuthenticated()) {

                clearLocalAuthentication();
            }

            return;
        }

        // Stop monitoring sessions that were already cleared.

        if (!currentToken) {

            return;
        }

        expirationTimer = window.setTimeout(

            checkExpiration,

            Math.min(
                remainingTime,
                MAX_TIMER_DELAY
            )
        );
    }

    checkExpiration();
}

/* ============================================================
   USER REGISTRATION
   ============================================================ */

export async function register({

    username,

    password,

    displayName,

    signal = null,

} = {}) {

    if (isAuthenticated()) {

        throw new APIError(
            "Please sign out before creating another account.",
            {
                code: "already_authenticated",
            }
        );
    }

    const normalizedUsername =
        validateUsername(username);

    const validatedPassword =
        validatePassword(password);

    const normalizedDisplayName =
        validateDisplayName(displayName);

    const version =
        beginAuthenticationOperation();

    const response = await apiPost(

        API_ENDPOINTS.USER_REGISTER,

        {

            username: normalizedUsername,

            password: validatedPassword,

            display_name: normalizedDisplayName,

        },

        {
            signal,
        }
    );

    ensureCurrentOperation(
        version,
        signal
    );

    return validateUserProfile(response);
}

/* ============================================================
   USER LOGIN
   ============================================================ */

export async function login({

    username,

    password,

    signal = null,

} = {}) {

    if (isAuthenticated()) {

        throw new APIError(
            "You are already signed in.",
            {
                code: "already_authenticated",
            }
        );
    }

    const normalizedUsername =
        validateUsername(username);

    const validatedPassword =
        validatePassword(password);

    const version =
        beginAuthenticationOperation();

    const response = await apiPost(

        API_ENDPOINTS.USER_LOGIN,

        {

            username: normalizedUsername,

            password: validatedPassword,

        },

        {
            signal,
        }
    );

    ensureCurrentOperation(
        version,
        signal
    );

    const session =
        validateSessionResponse(response);

    setSession(session);

    scheduleSessionExpiration();

    // Never expose the session token to page components.

    return {

        user: getCurrentUser(),

        expiresAt: getSessionExpiration(),

    };
}

/* ============================================================
   USER LOGOUT
   ============================================================ */

export async function logout({

    signal = null,

} = {}) {

    const expectedToken = getSessionToken();

    beginAuthenticationOperation();

    if (!expectedToken) {

        clearLocalAuthentication();

        return {
            success: true,
            serverConfirmed: false,
        };
    }

    let serverConfirmed = false;

    try {

        const response = await apiPost(

            API_ENDPOINTS.USER_LOGOUT,

            undefined,

            {
                authenticated: true,

                signal,
            }
        );

        validateOperationResponse(response);

        serverConfirmed = true;

    } catch (error) {

        // Local logout must remain available when the server
        // cannot confirm remote session revocation.

        serverConfirmed = false;

    } finally {

        const currentToken = getSessionToken();

        if (
            currentToken === expectedToken
            || currentToken === null
        ) {

            clearLocalAuthentication();
        }
    }

    return {

        success: true,

        serverConfirmed,

    };
}

/* ============================================================
   LOGOUT ALL SESSIONS
   ============================================================ */

export async function logoutAll({

    signal = null,

} = {}) {

    const expectedToken =
        requireSessionToken();

    const response = await apiPost(

        API_ENDPOINTS.USER_LOGOUT_ALL,

        undefined,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(expectedToken);

    if (
        !isObject(response)
        || response.success !== true
        || !Number.isSafeInteger(
            response.revoked_sessions
        )
        || response.revoked_sessions < 0
    ) {
        throw invalidResponse(
            "The server returned an invalid session revocation response."
        );
    }

    clearLocalAuthentication();

    return {

        success: true,

        revokedSessions:
            response.revoked_sessions,

    };
}

/* ============================================================
   USER PROFILE
   ============================================================ */

export async function getProfile({

    signal = null,

} = {}) {

    const expectedToken =
        requireSessionToken();

    const response = await apiGet(

        API_ENDPOINTS.USER_PROFILE,

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        expectedToken,
        signal
    );

    const user =
        validateUserProfile(response);

    updateCurrentUser(user);

    return user;
}

export async function updateProfile({

    displayName,

    signal = null,

} = {}) {

    const expectedToken =
        requireSessionToken();

    const normalizedDisplayName =
        validateDisplayName(displayName);

    const response = await apiPatch(

        API_ENDPOINTS.USER_PROFILE,

        {

            display_name:
                normalizedDisplayName,

        },

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(
        expectedToken,
        signal
    );

    const user =
        validateUserProfile(response);

    updateCurrentUser(user);

    return user;
}

/* ============================================================
   PASSWORD MANAGEMENT
   ============================================================ */

export async function changePassword({

    currentPassword,

    newPassword,

    signal = null,

} = {}) {

    const expectedToken =
        requireSessionToken();

    const validatedCurrentPassword =
        validatePassword(currentPassword);

    const validatedNewPassword =
        validatePassword(newPassword);

    if (
        validatedCurrentPassword
        === validatedNewPassword
    ) {

        throw new TypeError(
            "The new password must differ from the current password."
        );
    }

    const response = await apiPut(

        API_ENDPOINTS.USER_PASSWORD,

        {

            current_password:
                validatedCurrentPassword,

            new_password:
                validatedNewPassword,

        },

        {

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(expectedToken);

    const result =
        validateOperationResponse(response);

    // Password changes revoke all backend sessions.

    clearLocalAuthentication();

    return result;
}

/* ============================================================
   ACCOUNT DELETION
   ============================================================ */

export async function deleteAccount({

    password,

    signal = null,

} = {}) {

    const expectedToken =
        requireSessionToken();

    const validatedPassword =
        validatePassword(password);

    const response = await apiDelete(

        API_ENDPOINTS.USER_PROFILE,

        {

            body: {

                password: validatedPassword,

            },

            authenticated: true,

            signal,

        }
    );

    ensureCurrentSession(expectedToken);

    const result =
        validateOperationResponse(response);

    clearLocalAuthentication();

    return result;
}

/* ============================================================
   SESSION VERIFICATION
   ============================================================ */

export async function verifySession({

    signal = null,

} = {}) {

    if (!isAuthenticated()) {

        clearLocalAuthentication();

        return false;
    }

    try {

        await getProfile({
            signal,
        });

        return true;

    } catch (error) {

        if (error?.name === "AbortError") {

            throw error;
        }

        if (
            error instanceof APIError
            && error.status === 401
        ) {

            return false;
        }

        // Network failures do not necessarily invalidate
        // an otherwise active session.

        throw error;
    }
}

/* ============================================================
   PUBLIC AUTHENTICATION STATUS
   ============================================================ */

export function getAuthenticationStatus() {

    return {

        isAuthenticated:
            isAuthenticated(),

        user:
            getCurrentUser(),

        expiresAt:
            getSessionExpiration(),

    };
}

export function getSessionRemainingTime() {

    const expiresAt =
        getSessionExpiration();

    if (expiresAt === null) {

        return 0;
    }

    return Math.max(

        0,

        expiresAt
            - Math.floor(Date.now() / 1000)
    );
}

/* ============================================================
   PUBLIC AUTHENTICATION SERVICE
   ============================================================ */

export const authService = Object.freeze({

    validateUsername,

    validatePassword,

    validateDisplayName,

    register,

    login,

    logout,

    logoutAll,

    getProfile,

    updateProfile,

    changePassword,

    deleteAccount,

    verifySession,

    getAuthenticationStatus,

    getSessionRemainingTime,

    clearLocalAuthentication,

});

export default authService;
