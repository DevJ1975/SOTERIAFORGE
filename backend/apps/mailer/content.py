"""What each email says, in English and Spanish. One `Content` per email, laid out
by `render.py`.

Wording lives here so every email reads the same way: a heading, a few short
paragraphs, at most one button, and fine print. Keep the plain-text version
readable on its own: many mail apps and screen readers show only that.

Languages: every builder takes `lang` ("en" or "es"; anything else reads as "en").
Pick it with `apps.mailer.i18n.lang_for(member, tenant)`. Each sentence is written
in both languages side by side with `_t(lang, english, spanish)`, so a change to
one is hard to make without seeing the other. The Spanish uses "usted": these are
workplace emails, often to people the sender has never met.
"""

from dataclasses import dataclass, field

LANGS = ("en", "es")


@dataclass(frozen=True)
class Action:
    label: str
    url: str


@dataclass(frozen=True)
class Content:
    subject: str
    heading: str
    paragraphs: tuple[str, ...] = ()
    action: Action | None = None
    # A one-time code shown large (sign-in codes).
    code: str = ""
    # Bulleted list after the paragraphs (the admin digest).
    items: tuple[str, ...] = ()
    fine_print: tuple[str, ...] = ()
    # The grey preview line mail apps show next to the subject.
    preheader: str = ""
    greeting_name: str = ""
    # True when the subject or body holds something that signs a person in.
    secret: bool = False
    # Language of the words above; the layout's own words ("Hi", footer) follow it.
    lang: str = "en"
    extra: dict = field(default_factory=dict)


def _lang(lang: str | None) -> str:
    return lang if lang in LANGS else "en"


def _t(lang: str, en: str, es: str) -> str:
    return es if lang == "es" else en


def _ignore(lang: str) -> str:
    return _t(
        lang,
        "If you didn't expect this email, you can ignore it.",
        "Si no esperaba este correo, puede ignorarlo.",
    )


def _link_once(lang: str) -> str:
    return _t(
        lang,
        "This link works once and expires soon.",
        "Este enlace funciona una sola vez y vence pronto.",
    )


def _open(lang: str) -> str:
    return _t(lang, "Open Soteria Forge", "Abrir Soteria Forge")


# --- Account access -----------------------------------------------------------------


def invite(name: str, org: str, link: str, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    where = f"{org} on Soteria Forge" if org else "Soteria Forge"
    donde = f"{org} en Soteria Forge" if org else "Soteria Forge"
    return Content(
        subject=_t(lang, f"You're invited to {where}", f"Tiene una invitación a {donde}"),
        heading=_t(lang, "You're invited", "Tiene una invitación"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"You've been invited to {where}. Set your password to get started.",
                f"Le invitaron a {donde}. Cree su contraseña para empezar.",
            ),
        ),
        action=Action(_t(lang, "Set your password", "Crear mi contraseña"), link),
        fine_print=(_link_once(lang), _ignore(lang)),
        preheader=_t(lang, "Set your password to get started.", "Cree su contraseña para empezar."),
        secret=True,
        lang=lang,
    )


def password_reset(name: str, link: str, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang, "Reset your Soteria Forge password", "Restablezca su contraseña de Soteria Forge"
        ),
        heading=_t(lang, "Reset your password", "Restablezca su contraseña"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                "Someone asked to reset the password for your Soteria Forge account.",
                "Alguien pidió restablecer la contraseña de su cuenta de Soteria Forge.",
            ),
        ),
        action=Action(_t(lang, "Choose a new password", "Elegir una contraseña nueva"), link),
        fine_print=(
            _link_once(lang),
            _t(
                lang,
                "If you didn't ask for this, you can ignore this email and your password "
                "will stay the same.",
                "Si usted no lo pidió, puede ignorar este correo y su contraseña seguirá igual.",
            ),
        ),
        preheader=_t(
            lang,
            "Use the link inside to choose a new password.",
            "Use el enlace de este correo para elegir una contraseña nueva.",
        ),
        secret=True,
        lang=lang,
    )


def sign_in_code(code: str, minutes: int, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang,
            f"{code} is your Soteria Forge sign-in code",
            f"{code} es su código para entrar a Soteria Forge",
        ),
        heading=_t(lang, "Your sign-in code", "Su código para entrar"),
        paragraphs=(
            _t(
                lang,
                f"Type this code in the app to sign in. It works once and expires in "
                f"{minutes} minutes.",
                f"Escriba este código en la app para entrar. Funciona una sola vez y vence "
                f"en {minutes} minutos.",
            ),
        ),
        code=code,
        fine_print=(
            _t(
                lang,
                "If you didn't ask for this, you can ignore this email. Nobody can sign in "
                "without the code.",
                "Si usted no lo pidió, puede ignorar este correo. Nadie puede entrar sin el "
                "código.",
            ),
        ),
        preheader=_t(lang, f"It expires in {minutes} minutes.", f"Vence en {minutes} minutos."),
        secret=True,
        lang=lang,
    )


def use_password(*, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang,
            "Sign in to Soteria Forge with your password",
            "Entre a Soteria Forge con su contraseña",
        ),
        heading=_t(lang, "Sign in with your password", "Entre con su contraseña"),
        paragraphs=(
            _t(
                lang,
                "Someone asked for a Soteria Forge sign-in code for this email.",
                "Alguien pidió un código de Soteria Forge para este correo.",
            ),
            _t(
                lang,
                "Your account is a staff account, which signs in with your password (and "
                "authenticator app) on the admin site, not with an emailed code.",
                "Su cuenta es de personal administrativo: entra con su contraseña (y la app "
                "de autenticación) en el sitio de administración, no con un código por "
                "correo.",
            ),
        ),
        fine_print=(_ignore(lang),),
        lang=lang,
    )


def passkey_changed(name: str, device: str, added: bool, link: str, *, lang: str = "en") -> Content:
    """Security notice: a fingerprint/face sign-in (passkey) was added or removed."""
    lang = _lang(lang)
    what = device or _t(lang, "a device", "un dispositivo")
    if added:
        subject = _t(
            lang,
            "Fingerprint or face sign-in was turned on for your account",
            "Se activó la entrada con huella o rostro en su cuenta",
        )
        line = _t(
            lang,
            f"Fingerprint or face sign-in was just turned on for your Soteria Forge "
            f"account on {what}.",
            f"Se acaba de activar la entrada con huella o rostro en su cuenta de Soteria "
            f"Forge en {what}.",
        )
    else:
        subject = _t(
            lang,
            "Fingerprint or face sign-in was removed from your account",
            "Se quitó la entrada con huella o rostro de su cuenta",
        )
        line = _t(
            lang,
            f"Fingerprint or face sign-in for {what} was removed from your Soteria Forge account.",
            f"Se quitó la entrada con huella o rostro de {what} en su cuenta de Soteria Forge.",
        )
    return Content(
        subject=subject,
        heading=_t(lang, "Your sign-in changed", "Cambió su forma de entrar"),
        greeting_name=name,
        paragraphs=(
            line,
            _t(
                lang,
                "If this was you, there's nothing to do.",
                "Si fue usted, no tiene que hacer nada.",
            ),
        ),
        action=Action(_open(lang), link),
        fine_print=(
            _t(
                lang,
                "If this wasn't you, change your password now and tell your administrator.",
                "Si no fue usted, cambie su contraseña ahora y avise a su administrador.",
            ),
        ),
        preheader=line[:120],
        lang=lang,
    )


def pin_paused(name: str, failures: int, minutes: int, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang,
            "Soteria Forge: PIN sign-in paused after many wrong PINs",
            "Soteria Forge: entrada con PIN en pausa por muchos PIN incorrectos",
        ),
        heading=_t(lang, "PIN sign-in is paused", "La entrada con PIN está en pausa"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"There were {failures} or more wrong PINs in your organization in the last "
                f"{minutes} minutes, which can mean someone is guessing.",
                f"Hubo {failures} o más PIN incorrectos en su organización en los últimos "
                f"{minutes} minutos, lo que puede indicar que alguien está adivinando.",
            ),
            _t(
                lang,
                "PIN sign-in is paused for new devices until the attempts drop off. Workers "
                "who have signed in on this phone or kiosk before can still sign in, and "
                "email sign-in is not affected.",
                "La entrada con PIN está en pausa para dispositivos nuevos hasta que bajen "
                "los intentos. Quienes ya entraron antes en ese teléfono o kiosco pueden "
                "seguir entrando, y la entrada por correo no cambia.",
            ),
            _t(
                lang,
                "If this keeps happening, reset the PINs of anyone who may have shared theirs.",
                "Si sigue pasando, restablezca el PIN de quien pudo haber compartido el suyo.",
            ),
        ),
        lang=lang,
    )


# --- Training -----------------------------------------------------------------------


def training_notice(
    name: str, subject: str, line: str, link: str, *, team: bool, lang: str = "en"
) -> Content:
    """A training-matrix reminder; `subject` and `line` arrive already in `lang`."""
    lang = _lang(lang)
    return Content(
        subject=subject,
        heading=subject.split(": ", 1)[0],
        greeting_name=name,
        paragraphs=(line,),
        action=Action(_t(lang, "Open my team", "Abrir mi equipo") if team else _open(lang), link),
        preheader=line[:120],
        lang=lang,
    )


def training_digest(
    name: str, count: int, items: list[str], link: str, *, lang: str = "en"
) -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang,
            f"Overdue training this week ({count})",
            f"Capacitación vencida esta semana ({count})",
        ),
        heading=_t(lang, "Overdue training this week", "Capacitación vencida esta semana"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"{count} employee(s) have overdue required training:",
                f"{count} empleado(s) tienen capacitación obligatoria vencida:",
            ),
        ),
        items=tuple(items),
        action=Action(
            _t(lang, "Open the training matrix", "Abrir la matriz de capacitación"), link
        ),
        preheader=_t(
            lang,
            f"{count} employee(s) have overdue required training.",
            f"{count} empleado(s) tienen capacitación obligatoria vencida.",
        ),
        lang=lang,
    )


def seat_invite(
    name: str, company: str, program: str, offering: str, link: str, *, lang: str = "en"
) -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(
            lang,
            f"{company} added you to a Soteria Forge class",
            f"{company} le agregó a una clase de Soteria Forge",
        ),
        heading=_t(lang, "You've been offered a seat", "Le ofrecen un lugar"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"{company} wants to give you a seat in {program} ({offering}).",
                f"{company} quiere darle un lugar en {program} ({offering}).",
            ),
            _t(
                lang,
                "Sign in to Soteria Forge to accept or decline. You won't be added unless "
                "you accept.",
                "Entre a Soteria Forge para aceptar o rechazar. No le inscribiremos a menos "
                "que acepte.",
            ),
        ),
        action=Action(_t(lang, "Sign in to answer", "Entrar para responder"), link),
        lang=lang,
    )


def purchase_ready(name: str, product: str, link: str, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(lang, f"You're in: {product}", f"Ya tiene acceso: {product}"),
        heading=_t(lang, "You're in", "Ya tiene acceso"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"Thanks for your purchase. {product} is ready in Soteria Forge.",
                f"Gracias por su compra. {product} ya está listo en Soteria Forge.",
            ),
        ),
        action=Action(_t(lang, "Sign in", "Entrar"), link),
        lang=lang,
    )


def certificate(
    name: str,
    course: str,
    completed_on: str,
    link: str,
    *,
    expires_on: str = "",
    code: str = "",
    verify_link: str = "",
    lang: str = "en",
) -> Content:
    lang = _lang(lang)
    paragraphs = [
        _t(
            lang,
            f'Well done. You finished "{course}" on {completed_on}.',
            f'¡Bien hecho! Terminó "{course}" el {completed_on}.',
        ),
        _t(
            lang,
            "Your Certificate of Completion is attached as a PDF. Keep it for your "
            "records or show it to your supervisor.",
            "Su Certificado de Finalización va adjunto en PDF. Guárdelo o muéstreselo a su "
            "supervisor.",
        ),
    ]
    if expires_on:
        paragraphs.append(
            _t(
                lang,
                f"It is valid until {expires_on}. We'll remind you before then so you can "
                "take the refresher in time.",
                f"Es válido hasta el {expires_on}. Le avisaremos antes para que tome el "
                "repaso a tiempo.",
            )
        )
    fine_print = ()
    if code and verify_link:
        fine_print = (
            _t(
                lang,
                f"Anyone can check your certificate is real and current by scanning its QR "
                f"code or entering code {code} at {verify_link}",
                f"Cualquiera puede comprobar que su certificado es auténtico y vigente "
                f"escaneando su código QR o escribiendo el código {code} en {verify_link}",
            ),
        )
    return Content(
        subject=_t(lang, f"Your certificate: {course}", f"Su certificado: {course}"),
        heading=_t(lang, "Course complete", "Curso terminado"),
        greeting_name=name,
        paragraphs=tuple(paragraphs),
        action=Action(_open(lang), link),
        fine_print=fine_print,
        preheader=_t(
            lang,
            f"Your Certificate of Completion for {course} is attached.",
            f"Adjuntamos su Certificado de Finalización de {course}.",
        ),
        lang=lang,
    )


def certificate_expiring(
    name: str, course: str, expires_on: str, days: int, link: str, *, lang: str = "en"
) -> Content:
    lang = _lang(lang)
    if days <= 0:
        subject = _t(
            lang,
            f"Your certificate has expired: {course}",
            f"Su certificado venció: {course}",
        )
        line = _t(
            lang,
            f'Your certificate for "{course}" expired on {expires_on}. Take the refresher '
            "to be certified again, and check with your supervisor before doing that work.",
            f'Su certificado de "{course}" venció el {expires_on}. Tome el repaso para '
            "certificarse otra vez y consulte a su supervisor antes de hacer ese trabajo.",
        )
    else:
        subject = _t(
            lang,
            f"Your certificate expires in {days} days: {course}",
            f"Su certificado vence en {days} días: {course}",
        )
        line = _t(
            lang,
            f'Your certificate for "{course}" is valid until {expires_on}. Plan your '
            "refresher now so you stay certified.",
            f'Su certificado de "{course}" es válido hasta el {expires_on}. Planee su '
            "repaso ahora para seguir certificado.",
        )
    return Content(
        subject=subject,
        heading=(
            _t(lang, "Certificate expired", "Certificado vencido")
            if days <= 0
            else _t(lang, "Certificate expiring soon", "Su certificado vence pronto")
        ),
        greeting_name=name,
        paragraphs=(line,),
        action=Action(_open(lang), link),
        preheader=line[:120],
        lang=lang,
    )


def certificate_expiry_digest(
    name: str, items: list[str], link: str, *, lang: str = "en"
) -> Content:
    lang = _lang(lang)
    count = len(items)
    return Content(
        subject=_t(
            lang,
            f"Certifications expiring soon ({count})",
            f"Certificaciones por vencer ({count})",
        ),
        heading=_t(lang, "Certifications expiring soon", "Certificaciones por vencer"),
        greeting_name=name,
        paragraphs=(
            _t(
                lang,
                f"{count} certification(s) in your organization reached a reminder point today:",
                f"{count} certificación(es) de su organización llegaron hoy a un aviso:",
            ),
        ),
        items=tuple(items),
        action=Action(
            _t(lang, "See expiring certifications", "Ver certificaciones por vencer"), link
        ),
        fine_print=(
            _t(
                lang,
                "Learners with an email address were reminded too. Assign the refresher "
                "course so they can renew in time.",
                "También avisamos a quienes tienen correo. Asigne el curso de repaso para "
                "que renueven a tiempo.",
            ),
        ),
        preheader=_t(
            lang,
            f"{count} certification(s) expire soon or have expired.",
            f"{count} certificación(es) vencen pronto o ya vencieron.",
        ),
        lang=lang,
    )


# --- Support tickets and the Ideas board ----------------------------------------------


def support_update(
    name: str,
    number: str,
    subject: str,
    lead: str,
    body: str,
    link: str,
    *,
    staff: bool,
    lang: str = "en",
) -> Content:
    """A ticket changed. `lead` says what happened (already in `lang`); `body` is the
    message itself, quoted as written. Staff get the console link, learners the portal."""
    lang = _lang(lang)
    return Content(
        subject=f"[{number}] {subject}",
        heading=_t(lang, f"Support ticket {number}", f"Ticket de soporte {number}"),
        greeting_name=name,
        paragraphs=(lead,),
        items=(body,) if body else (),
        action=Action(
            _t(lang, "Answer the ticket", "Responder el ticket")
            if staff
            else _t(lang, "Read and reply", "Leer y responder"),
            link,
        ),
        fine_print=(
            _t(
                lang,
                "Please reply in Soteria Forge, not to this email.",
                "Responda en Soteria Forge, no a este correo.",
            ),
        ),
        preheader=lead[:120],
        lang=lang,
    )


def problem_report(
    name: str,
    number: str,
    subject: str,
    *,
    who: str,
    reason: str,
    note: str,
    details: list[str],
    spot: str,
    link: str,
    urgent: bool = False,
    lang: str = "en",
) -> Content:
    """Someone tapped Report a problem. The where-lines (`details`) come from the page
    and are left in English: they're course titles, ids and versions for support staff.
    The button opens the ticket; the spot link is in the list so it's one tap away too."""
    lang = _lang(lang)
    lead = _t(
        lang,
        f"{who} reported a problem: {reason}.",
        f"{who} reportó un problema: {reason}.",
    )
    if urgent:
        lead += _t(lang, " It stops their work.", " Le impide trabajar.")
    items = list(details)
    if note:
        items.insert(0, _t(lang, f'They wrote: "{note}"', f'Escribió: "{note}"'))
    if spot:
        items.append(_t(lang, f"Go to the spot: {spot}", f"Ir al lugar: {spot}"))
    return Content(
        subject=f"[{number}] {subject}",
        heading=_t(lang, f"Problem reported · {number}", f"Problema reportado · {number}"),
        greeting_name=name,
        paragraphs=(lead,),
        items=tuple(items),
        action=Action(_t(lang, "Open the report", "Abrir el reporte"), link),
        fine_print=(
            _t(
                lang,
                "Answer on the ticket in Soteria Forge so the learner sees it.",
                "Responda en el ticket de Soteria Forge para que el alumno lo vea.",
            ),
        ),
        preheader=lead[:120],
        lang=lang,
    )


def idea_update(
    name: str, number: int, title: str, lead: str, details: str, link: str, *, lang: str = "en"
) -> Content:
    """An admin changed someone's idea (status, response, comment, merge, hide)."""
    lang = _lang(lang)
    return Content(
        subject=_t(lang, f"[Idea #{number}] {title}", f"[Idea #{number}] {title}"),
        heading=_t(lang, f"Your idea #{number}", f"Su idea #{number}"),
        greeting_name=name,
        paragraphs=tuple(p for p in (lead, details) if p),
        action=Action(_t(lang, "See your idea", "Ver su idea"), link),
        fine_print=(
            _t(
                lang,
                "Please reply on the Ideas board, not to this email.",
                "Responda en el tablero de Ideas, no a este correo.",
            ),
        ),
        preheader=lead[:120],
        lang=lang,
    )


def safety_idea(
    number: int, title: str, who: str, where: str, body: str, link: str, *, lang: str = "en"
) -> Content:
    """A new Safety idea, to the company's admins."""
    lang = _lang(lang)
    posted = _t(
        lang,
        f"{who} posted a safety idea on your Ideas board.",
        f"{who} publicó una idea de seguridad en su tablero de Ideas.",
    )
    paragraphs = [posted]
    if where:
        paragraphs.append(_t(lang, f"Where: {where}", f"Dónde: {where}"))
    return Content(
        subject=_t(
            lang, f"[Safety idea #{number}] {title}", f"[Idea de seguridad #{number}] {title}"
        ),
        heading=_t(lang, "New safety idea", "Nueva idea de seguridad"),
        paragraphs=tuple(paragraphs),
        items=(body,) if body else (),
        action=Action(_t(lang, "Read and answer", "Leer y responder"), link),
        fine_print=(
            _t(
                lang,
                "If this describes a hazard that could hurt someone now, check on it today.",
                "Si describe un peligro que podría lastimar a alguien ahora, revíselo hoy.",
            ),
        ),
        preheader=posted,
        lang=lang,
    )


def test_message(org: str, *, lang: str = "en") -> Content:
    lang = _lang(lang)
    return Content(
        subject=_t(lang, "Soteria Forge test email", "Correo de prueba de Soteria Forge"),
        heading=_t(lang, "Email is working", "El correo funciona"),
        paragraphs=(
            _t(
                lang,
                f"This is a test email from Soteria Forge{f' for {org}' if org else ''}.",
                f"Este es un correo de prueba de Soteria Forge{f' para {org}' if org else ''}.",
            ),
            _t(
                lang,
                "If you can read it, outgoing email is set up correctly.",
                "Si puede leerlo, el correo saliente está bien configurado.",
            ),
        ),
        lang=lang,
    )
