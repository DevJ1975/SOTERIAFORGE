/*
 * The how-to guide for support tickets, in English and Spanish, with a screenshot for
 * every step. Screenshots live in libs/tenant/src/assets/support-guide (served at
 * assets/support-guide/). Keep the words true to the screens: re-take the
 * screenshots when the pages change (docs/support-tickets.md says how).
 * Spanish uses "tú", like the learner app's es.json.
 */

export type GuideLang = 'en' | 'es';
export type GuideAudience = 'learner' | 'staff';

export interface GuideStep {
  title: string;
  /** Paragraphs; each item is one paragraph. */
  text: readonly string[];
  /** File in assets/support-guide/ (omit for a step without a picture). */
  shot?: string;
  alt?: string;
}

export interface GuideFaq {
  q: string;
  a: string;
}

export interface Guide {
  title: string;
  intro: string;
  steps: readonly GuideStep[];
  statusTitle: string;
  statuses: readonly { name: string; meaning: string }[];
  faqTitle: string;
  faq: readonly GuideFaq[];
}

const LEARNER_EN: Guide = {
  title: 'How to get help with a support ticket',
  intro:
    'A support ticket is a message to the people who help you with Soteria Forge. Every ticket gets its own number, and every reply stays in one place, so nothing gets lost. This guide shows each step with a picture.',
  steps: [
    {
      title: '1. Open Support',
      text: [
        'Tap or click Support in the menu. On a computer the menu is on the left. On a phone, including a folded iPhone Duo, it is the bar at the bottom of the screen.',
        'The Support page lists every ticket you have opened, newest first.',
      ],
      shot: 'learner-1-support-page.png',
      alt: 'The Support page with the New ticket button and a list of tickets',
    },
    {
      title: '2. Start a new ticket',
      text: [
        'Tap New ticket.',
        'Pick the topic that fits best, write a short subject (for example "Simulator stays on loading"), then tell us what happened: what you were doing, what you expected, and what you saw. Error messages help a lot, so copy them in.',
        'If the problem stops you from doing your work or finishing required training, tick "It stops my work". Those tickets go to the top of the list.',
        'Tap Send ticket.',
      ],
      shot: 'learner-2-new-ticket.png',
      alt: 'The new ticket form with topic, subject, details and the It stops my work box',
    },
    {
      title: '3. Keep your ticket number',
      text: [
        'Your ticket opens straight away. The number at the top always starts with your company’s 6-digit Tenant ID, then the ticket’s own number, like 482917-000012.',
        'Use this number whenever you talk to someone about the problem, by phone, email or in person.',
      ],
      shot: 'learner-3-ticket-opened.png',
      alt: 'A new ticket showing its number, the Open status and the first message',
    },
    {
      title: '4. Watch for a reply',
      text: [
        'When support answers, the ticket shows a New reply badge on your Support page. If your account has an email address, you also get an email with a link to the ticket.',
        'No email address (you sign in with a username and PIN)? Check your Support page. Replies always appear there.',
      ],
      shot: 'learner-4-new-reply.png',
      alt: 'The Support page with a New reply badge on a ticket that is Waiting on you',
    },
    {
      title: '5. Reply, or close it when it is fixed',
      text: [
        'Open the ticket to read the reply. Support’s messages are on the right in orange; yours are on the left.',
        'To answer, type in Add a reply and tap Send reply. Replying to a ticket that was Waiting on you, Resolved or Closed opens it again.',
        'If your problem is fixed, tap "My problem is fixed, close it".',
      ],
      shot: 'learner-5-reply.png',
      alt: 'A ticket conversation with the reply box and the close button',
    },
    {
      title: '6. It works the same on a folded iPhone Duo',
      text: [
        'Everything above works on a phone. Folded, the menu is at the bottom and the conversation fills the screen; open, you get more room for the conversation.',
      ],
      shot: 'learner-6-folded.png',
      alt: 'The ticket conversation on a folded iPhone Duo',
    },
  ],
  statusTitle: 'What each status means',
  statuses: [
    { name: 'Open', meaning: 'We have your ticket. Someone will pick it up soon.' },
    { name: 'Working on it', meaning: 'Someone is looking into it now.' },
    {
      name: 'Waiting on you',
      meaning: 'Support replied and needs an answer or a detail from you.',
    },
    { name: 'Resolved', meaning: 'Support thinks it is fixed. If it is not, just reply.' },
    { name: 'Closed', meaning: 'Finished. Replying opens it again.' },
  ],
  faqTitle: 'Questions',
  faq: [
    {
      q: 'Who can read my ticket?',
      a: 'You, your company’s training admins, and the Soteria Forge support team. Other learners cannot.',
    },
    {
      q: 'I can’t sign in. How do I open a ticket?',
      a: 'Tickets need you to be signed in. Ask your supervisor or training admin to reset your password or PIN, or email support@soteriaforge.online with your company’s Tenant ID.',
    },
    {
      q: 'Should I open a new ticket or reply to an old one?',
      a: 'Same problem: reply to the old ticket so the history stays together. A different problem: open a new ticket.',
    },
    {
      q: 'Can I reply to the email?',
      a: 'No. Use the link in the email and reply in the portal, so your answer is saved on the ticket.',
    },
  ],
};

const LEARNER_ES: Guide = {
  title: 'Cómo pedir ayuda con un ticket de soporte',
  intro:
    'Un ticket de soporte es un mensaje a las personas que te ayudan con Soteria Forge. Cada ticket tiene su propio número y todas las respuestas quedan en un solo lugar, así no se pierde nada. Esta guía muestra cada paso con una imagen.',
  steps: [
    {
      title: '1. Abre Support',
      text: [
        'Toca o haz clic en “Support” en el menú. En una computadora el menú está a la izquierda. En un teléfono, incluido el iPhone Duo cerrado, es la barra de la parte de abajo.',
        'La página “Support” muestra todos los tickets que abriste, del más nuevo al más viejo.',
      ],
      shot: 'learner-1-support-page.png',
      alt: 'La página Support con el botón New ticket y una lista de tickets',
    },
    {
      title: '2. Abre un ticket nuevo',
      text: [
        'Toca “New ticket”.',
        'Elige el tema que mejor encaje, escribe un asunto corto (por ejemplo “El simulador se queda cargando”) y cuéntanos qué pasó: qué estabas haciendo, qué esperabas y qué viste. Los mensajes de error ayudan mucho, así que cópialos.',
        'Si el problema no te deja trabajar o terminar una capacitación obligatoria, marca “It stops my work”. Esos tickets van primero en la lista.',
        'Toca “Send ticket”.',
      ],
      shot: 'learner-2-new-ticket.png',
      alt: 'El formulario de ticket nuevo con tema, asunto, detalles y la casilla It stops my work',
    },
    {
      title: '3. Guarda tu número de ticket',
      text: [
        'Tu ticket se abre al momento. El número de arriba siempre empieza con el Tenant ID de 6 dígitos de tu empresa y luego el número del ticket, por ejemplo 482917-000012.',
        'Usa este número siempre que hables con alguien del problema, por teléfono, correo o en persona.',
      ],
      shot: 'learner-3-ticket-opened.png',
      alt: 'Un ticket nuevo con su número, el estado Open y el primer mensaje',
    },
    {
      title: '4. Espera la respuesta',
      text: [
        'Cuando soporte responde, el ticket muestra la etiqueta “New reply” en tu página “Support”. Si tu cuenta tiene correo electrónico, también recibes un correo con un enlace al ticket.',
        '¿No tienes correo (entras con usuario y PIN)? Revisa tu página “Support”. Las respuestas siempre aparecen ahí.',
      ],
      shot: 'learner-4-new-reply.png',
      alt: 'La página Support con la etiqueta New reply en un ticket Waiting on you',
    },
    {
      title: '5. Responde, o ciérralo cuando esté resuelto',
      text: [
        'Abre el ticket para leer la respuesta. Los mensajes de soporte están a la derecha en naranja; los tuyos, a la izquierda.',
        'Para contestar, escribe en “Add a reply” y toca “Send reply”. Si respondes a un ticket “Waiting on you”, “Resolved” o “Closed”, se vuelve a abrir.',
        'Si tu problema ya está resuelto, toca “My problem is fixed, close it”.',
      ],
      shot: 'learner-5-reply.png',
      alt: 'La conversación de un ticket con la caja de respuesta y el botón para cerrarlo',
    },
    {
      title: '6. Funciona igual en el iPhone Duo cerrado',
      text: [
        'Todo lo anterior funciona en el teléfono. Cerrado, el menú está abajo y la conversación ocupa la pantalla; abierto, tienes más espacio para la conversación.',
      ],
      shot: 'learner-6-folded.png',
      alt: 'La conversación de un ticket en un iPhone Duo cerrado',
    },
  ],
  statusTitle: 'Qué significa cada estado',
  statuses: [
    { name: 'Open (Abierto)', meaning: 'Recibimos tu ticket. Alguien lo tomará pronto.' },
    { name: 'Working on it (En proceso)', meaning: 'Alguien lo está revisando ahora.' },
    {
      name: 'Waiting on you (Esperando tu respuesta)',
      meaning: 'Soporte respondió y necesita una respuesta o un dato tuyo.',
    },
    {
      name: 'Resolved (Resuelto)',
      meaning: 'Soporte cree que ya está arreglado. Si no, solo responde.',
    },
    { name: 'Closed (Cerrado)', meaning: 'Terminado. Si respondes, se vuelve a abrir.' },
  ],
  faqTitle: 'Preguntas',
  faq: [
    {
      q: '¿Quién puede leer mi ticket?',
      a: 'Tú, los administradores de capacitación de tu empresa y el equipo de soporte de Soteria Forge. Otros alumnos no.',
    },
    {
      q: 'No puedo iniciar sesión. ¿Cómo abro un ticket?',
      a: 'Para abrir un ticket tienes que iniciar sesión. Pide a tu supervisor o administrador de capacitación que restablezca tu contraseña o PIN, o escribe a support@soteriaforge.online con el Tenant ID de tu empresa.',
    },
    {
      q: '¿Abro un ticket nuevo o respondo a uno viejo?',
      a: 'Si es el mismo problema, responde al ticket viejo para que el historial quede junto. Si es otro problema, abre un ticket nuevo.',
    },
    {
      q: '¿Puedo responder al correo?',
      a: 'No. Usa el enlace del correo y responde en el portal, así tu respuesta queda guardada en el ticket.',
    },
  ],
};

const STAFF_EN: Guide = {
  title: 'How to answer support tickets',
  intro:
    'Learners open tickets from the Support page in their portal. You answer them here. Tenant admins see their own organization’s tickets in the admin app; the Soteria Forge support desk sees every organization’s tickets in the platform console. This guide shows each step with a picture.',
  steps: [
    {
      title: '1. Find the tickets',
      text: [
        'Admin app: on the dashboard, open Support tickets. Platform console: open Support tickets on the home page.',
        'The list starts on Needs attention: every ticket that is Open, Working on it or Waiting on learner. Tickets marked "Stops work" are on top, then the most recent activity.',
        'A new ticket also arrives by email at the support address set on the server (FORGE_SUPPORT_NOTIFY_EMAIL). The link in that email opens the ticket.',
      ],
      shot: 'staff-1-inbox.png',
      alt: 'The support inbox with filters, search and a list of tickets',
    },
    {
      title: '2. Filter and search',
      text: [
        'Use Show to pick a status (the number in brackets is how many tickets have it) or All.',
        'Search finds a ticket by its number, its subject, or the learner’s name, email or username.',
      ],
      shot: 'staff-2-filter.png',
      alt: 'Show set to All and a search for simulator, with one matching ticket',
    },
    {
      title: '3. Open a ticket and read it',
      text: [
        'The top shows the ticket number (it always starts with the organization’s 6-digit Tenant ID), who sent it, their email or username, the organization, and the browser or app they used.',
        'Learner messages are on the left; support replies are on the right in orange. Status changes appear as small grey lines.',
      ],
      shot: 'staff-3-ticket.png',
      alt: 'A ticket opened by support staff with the learner details and conversation',
    },
    {
      title: '4. Reply and set the status',
      text: [
        'Write your answer in Reply to the learner. Say what to try, or exactly what you need from them.',
        'Under Then set status, choose what happens next. It starts on Waiting on learner, which is right when you asked them something. Pick Resolved when you fixed it, or Working on it when you are still looking.',
        'Tap Send reply. The learner sees it on their Support page and, if they have an email address, gets an email.',
      ],
      shot: 'staff-4-reply.png',
      alt: 'The reply box with the Then set status menu and the Send reply button',
    },
    {
      title: '5. Change the status without writing',
      text: [
        'Leave the reply box empty, choose a status and tap Change status. For example, mark a ticket Working on it so the learner knows someone has it.',
        'Every status change is saved on the ticket and in the audit log, with who did it and when.',
      ],
      shot: 'staff-5-status-only.png',
      alt: 'An empty reply box with the Change status button',
    },
  ],
  statusTitle: 'Which status to use',
  statuses: [
    { name: 'Open', meaning: 'New, or the learner wrote back. Nobody has picked it up yet.' },
    { name: 'Working on it', meaning: 'You have it and are looking into it.' },
    {
      name: 'Waiting on learner',
      meaning: 'You asked the learner something. Their portal shows "Waiting on you".',
    },
    {
      name: 'Resolved',
      meaning: 'You fixed it or answered it. If the learner replies, it opens again.',
    },
    { name: 'Closed', meaning: 'Finished for good (the learner can also close their own).' },
  ],
  faqTitle: 'Good to know',
  faq: [
    {
      q: 'Who answers: the organization’s admin or Soteria Forge?',
      a: 'Both can. Every ticket emails the Soteria Forge support address. Tenant admins can see and answer their own organization’s tickets in the admin app; switch on FORGE_SUPPORT_NOTIFY_TENANT_ADMINS on the server to email them too.',
    },
    {
      q: 'The learner has no email address.',
      a: 'Field workers who sign in with a username and PIN only see replies on their Support page. Tell their supervisor if it is urgent.',
    },
    {
      q: 'Can I delete a ticket?',
      a: 'No. Tickets are a record. Close it instead.',
    },
    {
      q: 'Emails are not arriving.',
      a: 'Ticket emails use the server’s outgoing email. Until that is set up, tickets still work: check the inbox here.',
    },
  ],
};

const STAFF_ES: Guide = {
  title: 'Cómo responder tickets de soporte',
  intro:
    'Los alumnos abren tickets desde la página “Support” de su portal. Tú los respondes aquí. Los administradores de cada organización ven los tickets de su organización en la app de administración; el equipo de soporte de Soteria Forge ve los de todas las organizaciones en la consola de la plataforma. Esta guía muestra cada paso con una imagen.',
  steps: [
    {
      title: '1. Encuentra los tickets',
      text: [
        'App de administración: en el panel, abre “Support tickets”. Consola de la plataforma: abre “Support tickets” en la página de inicio.',
        'La lista empieza en “Needs attention”: todos los tickets “Open”, “Working on it” o “Waiting on learner”. Los marcados “Stops work” van arriba, luego la actividad más reciente.',
        'Cada ticket nuevo también llega por correo a la dirección de soporte configurada en el servidor (FORGE_SUPPORT_NOTIFY_EMAIL). El enlace del correo abre el ticket.',
      ],
      shot: 'staff-1-inbox.png',
      alt: 'La bandeja de soporte con filtros, búsqueda y una lista de tickets',
    },
    {
      title: '2. Filtra y busca',
      text: [
        'Usa “Show” para elegir un estado (el número entre paréntesis es cuántos tickets lo tienen) o “All”.',
        '“Search” encuentra un ticket por su número, su asunto, o el nombre, correo o usuario del alumno.',
      ],
      shot: 'staff-2-filter.png',
      alt: 'Show en All y una búsqueda de simulator, con un ticket encontrado',
    },
    {
      title: '3. Abre un ticket y léelo',
      text: [
        'Arriba ves el número del ticket (siempre empieza con el Tenant ID de 6 dígitos de la organización), quién lo envió, su correo o usuario, la organización y el navegador o app que usó.',
        'Los mensajes del alumno están a la izquierda; las respuestas de soporte, a la derecha en naranja. Los cambios de estado aparecen como líneas grises pequeñas.',
      ],
      shot: 'staff-3-ticket.png',
      alt: 'Un ticket abierto por soporte con los datos del alumno y la conversación',
    },
    {
      title: '4. Responde y elige el estado',
      text: [
        'Escribe tu respuesta en “Reply to the learner”. Di qué debe probar o qué necesitas exactamente.',
        'En “Then set status” elige lo que sigue. Empieza en “Waiting on learner”, que es lo correcto si le preguntaste algo. Elige “Resolved” si lo arreglaste o “Working on it” si todavía lo estás revisando.',
        'Toca “Send reply”. El alumno lo ve en su página “Support” y, si tiene correo, recibe un aviso.',
      ],
      shot: 'staff-4-reply.png',
      alt: 'La caja de respuesta con el menú Then set status y el botón Send reply',
    },
    {
      title: '5. Cambia el estado sin escribir',
      text: [
        'Deja la caja vacía, elige un estado y toca “Change status”. Por ejemplo, marca un ticket “Working on it” para que el alumno sepa que alguien lo tiene.',
        'Cada cambio de estado queda guardado en el ticket y en el registro de auditoría, con quién y cuándo.',
      ],
      shot: 'staff-5-status-only.png',
      alt: 'La caja de respuesta vacía con el botón Change status',
    },
  ],
  statusTitle: 'Qué estado usar',
  statuses: [
    { name: 'Open', meaning: 'Nuevo, o el alumno respondió. Nadie lo ha tomado todavía.' },
    { name: 'Working on it', meaning: 'Lo tienes tú y lo estás revisando.' },
    {
      name: 'Waiting on learner',
      meaning: 'Le preguntaste algo al alumno. Su portal muestra “Waiting on you”.',
    },
    {
      name: 'Resolved',
      meaning: 'Lo arreglaste o lo respondiste. Si el alumno contesta, se vuelve a abrir.',
    },
    { name: 'Closed', meaning: 'Terminado (el alumno también puede cerrar los suyos).' },
  ],
  faqTitle: 'Bueno saber',
  faq: [
    {
      q: '¿Quién responde: el administrador de la organización o Soteria Forge?',
      a: 'Los dos pueden. Cada ticket envía un correo a la dirección de soporte de Soteria Forge. Los administradores ven y responden los tickets de su organización en la app de administración; activa FORGE_SUPPORT_NOTIFY_TENANT_ADMINS en el servidor para que también reciban correo.',
    },
    {
      q: 'El alumno no tiene correo.',
      a: 'Quienes entran con usuario y PIN solo ven las respuestas en su página “Support”. Si es urgente, avisa a su supervisor.',
    },
    { q: '¿Puedo borrar un ticket?', a: 'No. Los tickets son un registro. Ciérralo.' },
    {
      q: 'No llegan los correos.',
      a: 'Los correos de tickets usan el correo saliente del servidor. Mientras no esté configurado, los tickets funcionan igual: revisa esta bandeja.',
    },
  ],
};

export const SUPPORT_GUIDES: Record<GuideAudience, Record<GuideLang, Guide>> = {
  learner: { en: LEARNER_EN, es: LEARNER_ES },
  staff: { en: STAFF_EN, es: STAFF_ES },
};
