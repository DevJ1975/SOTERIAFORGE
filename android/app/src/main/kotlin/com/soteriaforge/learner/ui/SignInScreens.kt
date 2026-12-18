package com.soteriaforge.learner.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeauth.DeviceTenant
import com.soteriaforge.forgeauth.PasskeyRequest
import com.soteriaforge.forgeauth.SignInState
import com.soteriaforge.learner.R
import com.soteriaforge.learner.data.promptForPasskey

/**
 * Every way into the app, matching the website's sign-in page and the iPhone app:
 *
 * - Fingerprint or face with a passkey (made on the website, synced by Google Password
 *   Manager or Samsung Pass).
 * - Work email and a 6-digit code (no password needed; works for most learners).
 * - Email and password, for people who set one. Needs their organization, because an
 *   email address is only unique inside one organization.
 * - Username and PIN on a shared tablet set up for one organization.
 *
 * Everything here is drawn from [SignInActions] + the state, so the screens can be tested
 * without a server (see SignInScreensTest).
 */
interface SignInActions {
    fun signIn(email: String, password: String, tenant: String)
    fun sendCode(email: String)
    fun verifyCode(email: String, code: String)
    fun verifyMfa(challenge: String, code: String)
    fun chooseTenant(ticket: String, tenant: String)
    fun requestReset(email: String, tenant: String, sent: (Boolean) -> Unit)
    fun setUpDevice(number: String)
    fun forgetDevice()
    fun signInWithPin(username: String, pin: String)
    fun passkey(prompt: suspend (PasskeyRequest) -> String?)
    fun startOver()
    fun clearError()
}

private enum class Method { EmailCode, Password, ForgotPassword }

@Composable
fun SignInRoot(
    state: SignInState,
    deviceTenant: DeviceTenant?,
    busy: Boolean,
    error: String?,
    lastTenant: String,
    actions: SignInActions,
) {
    var settingUpDevice by rememberSaveable { mutableStateOf(false) }
    when (state) {
        is SignInState.CodeSent -> CodeEntryScreen(state.email, busy, error, actions)
        is SignInState.NeedsMfa -> MfaScreen(state.challenge, busy, error, actions)
        is SignInState.ChoosingTenant -> SignInFrame(stringResource(R.string.choose_org), stringResource(R.string.choose_org_sub)) {
            state.tenants.forEach { choice ->
                SecondaryButton(choice.name, enabled = !busy) { actions.chooseTenant(state.ticket, choice.id) }
            }
            ErrorText(error)
            TextButton(onClick = actions::startOver) { Text(stringResource(R.string.start_over)) }
        }
        else -> when {
            settingUpDevice -> DeviceSetupScreen(busy, error, actions, deviceTenant) { settingUpDevice = false }
            deviceTenant != null -> PinSignInScreen(deviceTenant, busy, error, actions) { settingUpDevice = true }
            else -> PersonalSignInScreen(busy, error, lastTenant, actions) {
                actions.clearError()
                settingUpDevice = true
            }
        }
    }
}

/** A personal phone or tablet: passkey first, then email code or password. */
@Composable
private fun PersonalSignInScreen(
    busy: Boolean,
    error: String?,
    lastTenant: String,
    actions: SignInActions,
    setUpSharedDevice: () -> Unit,
) {
    var method by rememberSaveable { mutableStateOf(Method.EmailCode) }
    var email by rememberSaveable { mutableStateOf("") }
    // Never saved across process death: a password shouldn't sit in the saved state.
    var password by androidx.compose.runtime.remember { mutableStateOf("") }
    var tenant by rememberSaveable { mutableStateOf(lastTenant) }
    var resetSent by rememberSaveable { mutableStateOf(false) }
    val emailOk = email.contains("@")

    fun switchTo(next: Method) {
        actions.clearError()
        resetSent = false
        method = next
    }

    val (title, subtitle) = when (method) {
        Method.EmailCode -> R.string.sign_in to R.string.sign_in_email_sub
        Method.Password -> R.string.sign_in to R.string.sign_in_password_sub
        Method.ForgotPassword -> R.string.reset_title to R.string.reset_sub
    }
    SignInFrame(stringResource(title), stringResource(subtitle)) {
        if (method != Method.ForgotPassword) {
            PasskeyButton(busy, actions)
            OrDivider()
        }
        ForgeField(email, { email = it }, stringResource(R.string.work_email), FieldKind.Email)
        when (method) {
            Method.EmailCode -> {
                PrimaryButton(stringResource(R.string.email_me_code), enabled = !busy && emailOk) { actions.sendCode(email) }
                TextButton(onClick = { switchTo(Method.Password) }) { Text(stringResource(R.string.use_password)) }
            }
            Method.Password -> {
                val submit = {
                    if (password.isNotEmpty() && tenant.isNotBlank()) {
                        actions.signIn(email, password, tenant)
                        password = ""
                    }
                }
                ForgeField(password, { password = it }, stringResource(R.string.password), FieldKind.Password)
                TenantField(tenant, { tenant = it }, ImeAction.Go, submit)
                PrimaryButton(
                    stringResource(R.string.sign_in),
                    enabled = !busy && emailOk && password.isNotEmpty() && tenant.isNotBlank(),
                    onClick = submit,
                )
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    TextButton(onClick = { switchTo(Method.EmailCode) }) { Text(stringResource(R.string.use_code)) }
                    TextButton(onClick = { switchTo(Method.ForgotPassword) }) { Text(stringResource(R.string.forgot_password)) }
                }
            }
            Method.ForgotPassword -> {
                TenantField(tenant, { tenant = it }, ImeAction.Done) {}
                if (resetSent) {
                    Text(stringResource(R.string.reset_sent), color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    PrimaryButton(stringResource(R.string.reset_send), enabled = !busy && emailOk && tenant.isNotBlank()) {
                        actions.requestReset(email, tenant) { resetSent = it }
                    }
                }
                TextButton(onClick = { switchTo(Method.Password) }) { Text(stringResource(R.string.back_to_sign_in)) }
            }
        }
        ErrorText(error)
        // Shared mode is for tablets that stay at a site (a break room, a training cart).
        // A phone is personal, so the link would only confuse people there; a managed
        // phone can still be made shared through the device manager (forgeTenantNumber).
        if (LocalConfiguration.current.smallestScreenWidthDp >= 600) {
            HorizontalDivider(Modifier.padding(vertical = 4.dp))
            TextButton(onClick = setUpSharedDevice) { Text(stringResource(R.string.set_up_shared)) }
        }
    }
}

/** The organization box for password sign-in, shown with the rest of its web address. */
@Composable
private fun TenantField(value: String, onChange: (String) -> Unit, ime: ImeAction, onDone: () -> Unit) {
    ForgeField(
        value = value,
        onValueChange = { onChange(it.trim().lowercase()) },
        label = stringResource(R.string.tenant_label),
        placeholder = stringResource(R.string.tenant_hint),
        suffix = stringResource(R.string.tenant_suffix),
        imeAction = ime,
        onDone = onDone,
    )
}

@Composable
private fun PasskeyButton(busy: Boolean, actions: SignInActions) {
    val context = LocalContext.current
    val noPasskey = stringResource(R.string.no_passkey)
    SecondaryButton(stringResource(R.string.passkey_button), enabled = !busy) {
        actions.passkey { request -> promptForPasskey(context, request, noPasskey) }
    }
}

@Composable
private fun OrDivider() {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        HorizontalDivider(Modifier.weight(1f))
        Text(stringResource(R.string.or), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        HorizontalDivider(Modifier.weight(1f))
    }
}

/** The 6-digit code from the sign-in email. Signs in as soon as all six are there. */
@Composable
private fun CodeEntryScreen(email: String, busy: Boolean, error: String?, actions: SignInActions) {
    var code by rememberSaveable { mutableStateOf("") }
    val digits = code.filter(Char::isDigit)
    LaunchedEffect(digits) { if (digits.length == 6 && !busy) actions.verifyCode(email, digits) }
    SignInFrame(stringResource(R.string.check_email), stringResource(R.string.code_sent_to, email)) {
        ForgeField(code, { code = it.take(12) }, stringResource(R.string.six_digit_code), FieldKind.Number, ImeAction.Done)
        PrimaryButton(stringResource(R.string.sign_in), enabled = !busy && digits.length == 6) { actions.verifyCode(email, digits) }
        ErrorText(error)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = { actions.sendCode(email) }) { Text(stringResource(R.string.send_new_code)) }
            TextButton(onClick = actions::startOver) { Text(stringResource(R.string.start_over)) }
        }
    }
}

/** The authenticator app code, for people who turned on two-step sign-in. */
@Composable
private fun MfaScreen(challenge: String, busy: Boolean, error: String?, actions: SignInActions) {
    var code by rememberSaveable { mutableStateOf("") }
    SignInFrame(stringResource(R.string.mfa_title), stringResource(R.string.mfa_sub)) {
        ForgeField(code, { code = it }, stringResource(R.string.code), imeAction = ImeAction.Done, onDone = {
            if (code.length >= 6) actions.verifyMfa(challenge, code)
        })
        PrimaryButton(stringResource(R.string.verify), enabled = !busy && code.length >= 6) { actions.verifyMfa(challenge, code) }
        ErrorText(error)
        TextButton(onClick = actions::startOver) { Text(stringResource(R.string.start_over)) }
    }
}

/** Once per shared tablet: the organization's 6-digit Tenant ID (shown in Forge admin). */
@Composable
private fun DeviceSetupScreen(busy: Boolean, error: String?, actions: SignInActions, current: DeviceTenant?, done: () -> Unit) {
    var number by rememberSaveable { mutableStateOf("") }
    // Setup worked once the tablet's organization changes to the new number.
    LaunchedEffect(current) { if (current != null && current.number == number.filter(Char::isDigit)) done() }
    SignInFrame(stringResource(R.string.shared_title), stringResource(R.string.shared_sub)) {
        ForgeField(number, { number = it.take(9) }, stringResource(R.string.tenant_id), FieldKind.Number, ImeAction.Done)
        PrimaryButton(stringResource(R.string.continue_label), enabled = !busy && number.count(Char::isDigit) == 6) {
            actions.setUpDevice(number)
        }
        ErrorText(error)
        TextButton(onClick = {
            actions.clearError()
            done()
        }) { Text(stringResource(R.string.cancel)) }
    }
}

/** A shared tablet: username and PIN in the tablet's organization (or its passkeys). */
@Composable
private fun PinSignInScreen(device: DeviceTenant, busy: Boolean, error: String?, actions: SignInActions, setUpAnother: () -> Unit) {
    var username by rememberSaveable { mutableStateOf("") }
    // A PIN never survives to the next person in line, so it isn't saved state.
    var pin by androidx.compose.runtime.remember { mutableStateOf("") }
    var menu by androidx.compose.runtime.remember { mutableStateOf(false) }
    val submit = {
        if (username.isNotBlank() && pin.length >= 4) {
            actions.signInWithPin(username, pin)
            pin = ""
        }
    }
    SignInFrame(stringResource(R.string.sign_in), stringResource(R.string.pin_sub, device.name)) {
        ForgeField(username, { username = it }, stringResource(R.string.username))
        ForgeField(pin, { pin = it.filter(Char::isDigit) }, stringResource(R.string.pin), FieldKind.Pin, ImeAction.Go, submit)
        PrimaryButton(stringResource(R.string.sign_in), enabled = !busy && username.isNotBlank() && pin.length >= 4, onClick = submit)
        ErrorText(error)
        Box {
            TextButton(onClick = { menu = true }) { Text(stringResource(R.string.not_your_org)) }
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                DropdownMenuItem(text = { Text(stringResource(R.string.use_work_email)) }, onClick = {
                    menu = false
                    actions.forgetDevice()
                })
                DropdownMenuItem(text = { Text(stringResource(R.string.set_up_another)) }, onClick = {
                    menu = false
                    actions.clearError()
                    setUpAnother()
                })
            }
        }
    }
}
