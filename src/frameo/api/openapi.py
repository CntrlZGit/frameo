
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Custom OpenAPI documentation for the Frameo API."""

from typing import Any

from fastapi import FastAPI

from frameo.api.schemas.common import ErrorEnvelope


# ============================================================
# 01. OPENAPI CONFIGURATION
# ============================================================

ERROR_SCHEMA_REFERENCE = "#/components/schemas/ErrorEnvelope"

HTTP_METHODS = frozenset({
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "options",
    "head",
    "trace",
})

ERROR_DESCRIPTIONS = {
    "400": "Invalid request.",
    "401": "Authentication required.",
    "403": "Access forbidden.",
    "404": "Requested resource not found.",
    "405": "HTTP method not allowed.",
    "408": "Request timeout.",
    "409": "Resource conflict.",
    "413": "Request payload too large.",
    "415": "Unsupported media type.",
    "422": "Request validation failed.",
    "429": "Request rate limit or AI quota exceeded.",
    "500": "Unexpected internal server error.",
    "502": "Invalid upstream service response.",
    "503": "Requested service unavailable.",
    "504": "Upstream service timeout.",
}


# ============================================================
# 02. ERROR SCHEMA REGISTRATION
# ============================================================

def register_error_schemas(
    specification: dict[str, Any],
) -> None:
    """Register Frameo error models in OpenAPI components."""

    components = specification.setdefault(
        "components",
        {},
    )

    schemas = components.setdefault(
        "schemas",
        {},
    )

    envelope_schema = ErrorEnvelope.model_json_schema(
        ref_template="#/components/schemas/{model}"
    )

    definitions = envelope_schema.pop(
        "$defs",
        {},
    )

    schemas.update(definitions)

    schemas["ErrorEnvelope"] = envelope_schema


# ============================================================
# 03. ERROR RESPONSE DOCUMENTATION
# ============================================================

def build_error_documentation(
    status_code: str,
    existing_response: dict | None = None,
) -> dict:
    """Build documentation for a standardized error response."""

    documentation = dict(
        existing_response or {}
    )

    documentation.setdefault(
        "description",
        ERROR_DESCRIPTIONS.get(
            status_code,
            "The request could not be completed.",
        ),
    )

    content = dict(
        documentation.get("content", {})
    )

    json_content = dict(
        content.get("application/json", {})
    )

    json_content["schema"] = {
        "$ref": ERROR_SCHEMA_REFERENCE,
    }

    content["application/json"] = json_content

    documentation["content"] = content

    if status_code == "429":

        headers = documentation.setdefault(
            "headers",
            {},
        )

        headers.setdefault(
            "Retry-After",
            {
                "description": (
                    "Optional delay in seconds before retrying."
                ),
                "schema": {
                    "type": "integer",
                    "minimum": 0,
                },
            },
        )

    return documentation


# ============================================================
# 04. HEALTH RESPONSE PRESERVATION
# ============================================================

def uses_health_response(
    response: dict,
) -> bool:
    """Identify responses that use the health-specific schema."""

    schema = (
        response.get("content", {})
        .get("application/json", {})
        .get("schema", {})
    )

    return (
        schema.get("$ref")
        == "#/components/schemas/HealthResponse"
    )


# ============================================================
# 05. OPERATION RESPONSE NORMALIZATION
# ============================================================

def normalize_operation_responses(
    operation: dict,
) -> None:
    """Normalize documented error responses for an API operation."""

    responses = operation.setdefault(
        "responses",
        {},
    )

    for status_code, response in list(
        responses.items()
    ):

        if not status_code.startswith(
            ("4", "5")
        ):
            continue

        if not isinstance(response, dict):
            continue

        if uses_health_response(response):
            continue

        responses[status_code] = (
            build_error_documentation(
                status_code=status_code,
                existing_response=response,
            )
        )

    # Unexpected application errors can occur on any endpoint.
    if "500" not in responses:

        responses["500"] = build_error_documentation(
            status_code="500"
        )


# ============================================================
# 06. OPENAPI RESPONSE NORMALIZATION
# ============================================================

def normalize_openapi_responses(
    specification: dict[str, Any],
) -> None:
    """Normalize error documentation across registered endpoints."""

    for operations in specification.get(
        "paths",
        {},
    ).values():

        for method, operation in operations.items():

            if method.lower() not in HTTP_METHODS:
                continue

            if not isinstance(operation, dict):
                continue

            normalize_operation_responses(
                operation
            )


# ============================================================
# 07. UNUSED DEFAULT SCHEMA CLEANUP
# ============================================================

def contains_schema_reference(
    value: Any,
    reference: str,
) -> bool:
    """Determine whether a schema reference is still being used."""

    if isinstance(value, dict):

        if value.get("$ref") == reference:
            return True

        return any(
            contains_schema_reference(
                item,
                reference,
            )
            for item in value.values()
        )

    if isinstance(value, list):

        return any(
            contains_schema_reference(
                item,
                reference,
            )
            for item in value
        )

    return False


def remove_unused_validation_schemas(
    specification: dict[str, Any],
) -> None:
    """Remove unused FastAPI default validation schemas."""

    schemas = specification.get(
        "components",
        {},
    ).get("schemas", {})

    for name in (
        "HTTPValidationError",
        "ValidationError",
    ):

        reference = (
            f"#/components/schemas/{name}"
        )

        if not contains_schema_reference(
            specification,
            reference,
        ):
            schemas.pop(
                name,
                None,
            )


# ============================================================
# 08. CUSTOM OPENAPI REGISTRATION
# ============================================================

def register_custom_openapi(
    application: FastAPI,
) -> None:
    """Install Frameo's customized OpenAPI schema generator."""

    original_openapi = application.openapi

    application.openapi_schema = None

    def custom_openapi() -> dict[str, Any]:
        """Generate and cache the customized API specification."""

        if application.openapi_schema is not None:
            return application.openapi_schema

        specification = original_openapi()

        register_error_schemas(
            specification
        )

        normalize_openapi_responses(
            specification
        )

        remove_unused_validation_schemas(
            specification
        )

        application.openapi_schema = specification

        return specification

    application.openapi = custom_openapi
