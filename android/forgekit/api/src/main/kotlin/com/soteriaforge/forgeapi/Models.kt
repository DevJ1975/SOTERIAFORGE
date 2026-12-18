package com.soteriaforge.forgeapi

import kotlinx.serialization.Serializable

// Answers of the endpoints the app uses first. Shapes follow the Django serializers
// (backend/apps/accounts, backend/apps/tenants); backend/openapi.json is the full
// contract. Mirrors apple/ForgeKit/Sources/ForgeAPI/Models.swift.

/** `GET /api/me`. */
@Serializable
data class Me(
    val member: Member,
    val tenant: Tenant? = null,
    val canAuthor: Boolean = false,
    val avatarUrl: String? = null,
) {
    @Serializable
    data class Member(
        val uid: String,
        val email: String? = null,
        val username: String? = null,
        val displayName: String? = null,
        val avatar: String? = null,
        val role: String,
        val status: String? = null,
    )

    @Serializable
    data class Tenant(val id: String, val name: String)
}

/** `POST /api/auth/login`: tokens, or an authenticator challenge. */
@Serializable
data class LoginAnswer(
    val access: String? = null,
    val refresh: String? = null,
    val expiresIn: Int? = null,
    val device: String? = null,
    val mfaRequired: Boolean? = null,
    val challenge: String? = null,
)

/** `POST /api/auth/email/verify`: tokens, or the organizations to choose from. */
@Serializable
data class EmailVerifyAnswer(
    val access: String? = null,
    val refresh: String? = null,
    val expiresIn: Int? = null,
    val device: String? = null,
    val chooseTenant: Boolean? = null,
    val ticket: String? = null,
    val tenants: List<TenantChoice>? = null,
) {
    @Serializable
    data class TenantChoice(val id: String, val name: String)
}

/**
 * `GET tenant/branding` and `GET tenant/lookup`: an organization's name, logo and colors.
 * Public, because the sign-in screen shows them. `colors` may override any Forge design
 * token by its CSS name (`--sf-ember`), as on the web.
 */
@Serializable
data class TenantBranding(
    val id: String,
    val name: String,
    val branding: Branding? = null,
) {
    @Serializable
    data class Branding(
        val logoUrl: String? = null,
        val colors: Map<String, String>? = null,
        val fontFamily: String? = null,
    )

    /** The logo, only when it is a proper https address (never a data: or http: URL). */
    val logoUrl: String?
        get() = branding?.logoUrl?.takeIf { it.startsWith("https://") && it.length > 8 }
}

/** `GET app/android`: what to tell people about app updates (asked before sign-in). */
@Serializable
data class AppVersionInfo(
    val latestVersion: String? = null,
    val minimumVersion: String? = null,
    val storeUrl: String? = null,
    val note: String? = null,
)

/** The organization endpoints the sign-in screens need. */
suspend fun ApiClient.branding(tenant: String): TenantBranding {
    setTenant(tenant)
    return send(Endpoint.get("tenant/branding", authenticated = false))
}

/**
 * The organization with this 6-digit Tenant ID, for setting up a shared tablet.
 * Throws a 404 [ApiException] for an unknown number.
 */
suspend fun ApiClient.lookupTenant(number: String): TenantBranding {
    val digits = number.filter(Char::isDigit)
    return send(Endpoint.get("tenant/lookup?number=$digits", authenticated = false))
}
