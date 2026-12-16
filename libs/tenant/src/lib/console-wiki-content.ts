/*
 * The superadmin console's wiki (route /wiki): step-by-step guides with screenshots and
 * FAQs, in English and Spanish. Screenshots live in libs/tenant/src/assets/wiki/console
 * (served at assets/wiki/console/); docs/admin-wiki.md says how to re-take them.
 * This book ships in the console bundle, which anyone can download, so it never names
 * private sign-in addresses, keys or server details.
 */
import type { WikiArticle, WikiBook, WikiCategory, WikiFaq } from './wiki-types';

const CATEGORIES: readonly WikiCategory[] = [
  { key: 'start', en: 'Getting started', es: 'Primeros pasos' },
  { key: 'tenants', en: 'Organizations (tenants)', es: 'Organizaciones (tenants)' },
  { key: 'library', en: 'Global course library', es: 'Biblioteca global de cursos' },
  { key: 'support', en: 'Support and errors', es: 'Soporte y errores' },
  { key: 'records', en: 'Analytics and records', es: 'Análisis y registros' },
  { key: 'security', en: 'Security', es: 'Seguridad' },
];

const ARTICLES: readonly WikiArticle[] = [
  {
    slug: 'console-home',
    category: 'start',
    route: '/',
    keywords: ['home', 'dashboard', 'platform', 'inicio'],
    en: {
      title: 'Find your way around the console',
      summary:
        'What the Platform Administration home page shows and how the console differs from a tenant’s admin app.',
      steps: [
        {
          title: '1. The home page',
          text: [
            'Platform Administration is the console home. Each card opens one area: Tenants, Invite people, Global Course Library, Cross-tenant Analytics, Support tickets, Error log, Audit log, Access review and Security.',
            'Feature Flags and Billing cards have no page yet; they are placeholders.',
          ],
          shot: 'home.png',
          alt: 'The Platform Administration home page with a card for each area',
        },
        {
          title: '2. Console or admin app?',
          text: [
            'The console works across every organization: creating and suspending tenants, the shared course library, platform analytics and every organization’s tickets and errors.',
            'Work inside one organization (its members, courses, matrix and reports) happens in that organization’s admin app, the same one its own admins use. Your superadmin account can sign in there too: open the organization’s admin address (its Tenant ID (subdomain) followed by .admin.soteriaforge.online) and sign in as usual. Its guides are in that app’s Wiki & FAQ.',
          ],
        },
      ],
    },
    es: {
      title: 'Ubícate en la consola',
      summary:
        'Qué muestra la página de inicio "Platform Administration" y en qué se diferencia la consola de la app de administración de un tenant.',
      steps: [
        {
          title: '1. La página de inicio',
          text: [
            '"Platform Administration" es el inicio de la consola. Cada tarjeta abre un área: Tenants, Invite people, Global Course Library, Cross-tenant Analytics, Support tickets, Error log, Audit log, Access review y Security.',
            'Las tarjetas Feature Flags y Billing aún no tienen página; son marcadores.',
          ],
          shot: 'home.png',
          alt: 'La página Platform Administration con una tarjeta por área',
        },
        {
          title: '2. ¿Consola o app de administración?',
          text: [
            'La consola trabaja con todas las organizaciones: crear y suspender tenants, la biblioteca compartida de cursos, los análisis de la plataforma y los tickets y errores de todas.',
            'El trabajo dentro de una organización (sus miembros, cursos, matriz e informes) se hace en la app de administración de esa organización, la misma que usan sus administradores. Tu cuenta de superadministrador también puede entrar ahí: abre la dirección de administración de la organización (su Tenant ID (subdominio) seguido de .admin.soteriaforge.online) e inicia sesión como siempre. Sus guías están en "Wiki & FAQ" de esa app.',
          ],
        },
      ],
    },
  },
  {
    slug: 'provision-a-tenant',
    category: 'tenants',
    route: '/tenants',
    keywords: [
      'new customer',
      'provision',
      'subdomain',
      'tenant id',
      'nuevo cliente',
      'subdominio',
    ],
    en: {
      title: 'Set up a new organization (provision a tenant)',
      summary: 'Create a customer’s tenant, its web addresses and its first admin in one step.',
      steps: [
        {
          title: '1. Fill in New Tenant',
          text: [
            'Click Tenants. Under New Tenant, type the Tenant ID (subdomain): short, lower-case letters, numbers and hyphens, for example granite. It becomes their web addresses: granite.soteriaforge.online for learners and granite.admin.soteriaforge.online for admins.',
            'Type the Display Name (the company name learners see), the First admin email and a Plan (for example starter). Click Provision Tenant.',
          ],
          shot: 'tenants.png',
          alt: 'The Tenant Management page with the New Tenant form and the list of tenants',
        },
        {
          title: '2. Check the new row',
          text: [
            'The tenant appears in the table with status active and its own 6-digit Tenant ID (the number support tickets start with and course builders type into the desktop app).',
            'The first admin is emailed an invite link that lasts 7 days. Their address gets its security certificate within minutes, so wait a few minutes before they open it.',
          ],
        },
        {
          title: '3. Hand over',
          text: [
            'Send the first admin to the admin app’s Wiki & FAQ, starting with "Find your way around the admin app" and "Invite people by email".',
          ],
        },
      ],
      tips: [
        'The Tenant ID (subdomain) can’t be changed later, so check the spelling.',
        'Outgoing email not working yet? Leave First admin email blank. Then sign in to the new organization’s admin app with your superadmin account, invite the admin on Members, and send them the Invite link shown there yourself.',
      ],
    },
    es: {
      title: 'Configura una organización nueva (crear un tenant)',
      summary:
        'Crea el tenant de un cliente, sus direcciones web y su primer administrador en un paso.',
      steps: [
        {
          title: '1. Llena "New Tenant"',
          text: [
            'Haz clic en "Tenants". En "New Tenant", escribe el "Tenant ID (subdomain)": corto, en minúsculas, con letras, números y guiones, por ejemplo granite. Se convierte en sus direcciones: granite.soteriaforge.online para alumnos y granite.admin.soteriaforge.online para administradores.',
            'Escribe el nombre ("Display Name", el que ven los alumnos), el correo del primer administrador ("First admin email") y un plan (por ejemplo starter). Haz clic en "Provision Tenant".',
          ],
          shot: 'tenants.png',
          alt: 'La página Tenant Management con el formulario New Tenant y la lista de tenants',
        },
        {
          title: '2. Revisa la fila nueva',
          text: [
            'El tenant aparece en la tabla con estado active y su propio Tenant ID de 6 dígitos (con el que empiezan sus tickets y que se escribe en la app de escritorio).',
            'El primer administrador recibe por correo un enlace de invitación que dura 7 días. Su dirección recibe su certificado de seguridad en unos minutos, así que espera un poco antes de que la abra.',
          ],
        },
        {
          title: '3. Entrega',
          text: [
            'Envía al primer administrador a "Wiki & FAQ" de la app de administración, empezando por "Ubícate en la app de administración" e "Invita personas por correo".',
          ],
        },
      ],
      tips: [
        'El Tenant ID (subdominio) no se puede cambiar después; revisa cómo se escribe.',
        '¿El correo saliente aún no funciona? Deja vacío "First admin email". Luego entra a la app de administración de la organización nueva con tu cuenta de superadministrador, invita al administrador en Members y envíale tú el "Invite link" que aparece ahí.',
      ],
    },
  },
  {
    slug: 'suspend-or-archive',
    category: 'tenants',
    route: '/tenants',
    keywords: ['suspend', 'archive', 'activate', 'cancel', 'non-payment', 'suspender', 'archivar'],
    en: {
      title: 'Suspend, reactivate or archive an organization',
      summary: 'Block sign-in for a tenant without losing anything, bring it back, or retire it.',
      steps: [
        {
          title: '1. Suspend',
          text: [
            'On Tenants, click Suspend on the organization’s row. Nobody in it can sign in and its data is hidden, but nothing is deleted. Use it for unpaid invoices or a paused contract.',
          ],
          shot: 'tenants.png',
          alt: 'The tenants table with Suspend, Activate and Archive buttons',
        },
        {
          title: '2. Reactivate',
          text: [
            'Click Activate on a suspended or archived tenant. Everyone can sign in again with everything as it was.',
          ],
        },
        {
          title: '3. Archive',
          text: [
            'Archive is the retired state for a customer who has left. Like suspend, it keeps the data. Deleting a tenant’s data for good is a separate, confirmed privacy process, never a button here.',
          ],
        },
      ],
      tips: [
        'The buttons act straight away, with no confirmation step. Every change is in the Audit log.',
      ],
    },
    es: {
      title: 'Suspende, reactiva o archiva una organización',
      summary: 'Bloquea el acceso de un tenant sin perder nada, regrésalo o retíralo.',
      steps: [
        {
          title: '1. Suspender',
          text: [
            'En Tenants, haz clic en "Suspend" en la fila de la organización. Nadie puede entrar y sus datos se ocultan, pero no se borra nada. Úsalo por facturas sin pagar o un contrato en pausa.',
          ],
          shot: 'tenants.png',
          alt: 'La tabla de tenants con los botones Suspend, Activate y Archive',
        },
        {
          title: '2. Reactivar',
          text: [
            'Haz clic en "Activate" en un tenant suspendido o archivado. Todos vuelven a entrar con todo como estaba.',
          ],
        },
        {
          title: '3. Archivar',
          text: [
            '"Archive" es el estado de retiro para un cliente que se fue. Igual que suspender, conserva los datos. Borrar los datos de un tenant para siempre es un proceso de privacidad aparte y confirmado, nunca un botón aquí.',
          ],
        },
      ],
      tips: [
        'Los botones actúan al instante, sin paso de confirmación. Cada cambio queda en el Audit log.',
      ],
    },
  },
  {
    slug: 'global-library',
    category: 'library',
    route: '/library',
    keywords: ['library', 'course', 'module', 'lesson', 'biblioteca', 'curso'],
    en: {
      title: 'Build a course in the global library',
      summary: 'Make a course once that you can share to any number of organizations.',
      steps: [
        {
          title: '1. Create the course',
          text: [
            'Click Course library. Under New Course, type the Course title and an optional description, then click New Course.',
          ],
          shot: 'library.png',
          alt: 'The Global Course Library with the New Course form and the list of courses',
        },
        {
          title: '2. Add modules and lessons',
          text: [
            'Click Edit. Change the title, description or status (draft or published) under Course details and click Save details.',
            'Under Add Module, type a Module title (and an optional label) and click Add Module. In a module, type a Lesson title, pick the Content type, add an external address or asset reference if it needs one, and click Add Lesson.',
          ],
          shot: 'library-editor.png',
          alt: 'The library course editor with course details, Add Module and lessons',
        },
      ],
      tips: [
        'Slide lessons, quizzes and games are built in a tenant’s admin app. The library editor holds the course outline.',
      ],
    },
    es: {
      title: 'Crea un curso en la biblioteca global',
      summary: 'Haz un curso una vez y compártelo con todas las organizaciones que quieras.',
      steps: [
        {
          title: '1. Crea el curso',
          text: [
            'Haz clic en "Course library". En "New Course", escribe el título y una descripción opcional y haz clic en "New Course".',
          ],
          shot: 'library.png',
          alt: 'La Global Course Library con el formulario New Course y la lista de cursos',
        },
        {
          title: '2. Agrega módulos y lecciones',
          text: [
            'Haz clic en "Edit". Cambia el título, la descripción o el estado (draft o published) en "Course details" y haz clic en "Save details".',
            'En "Add Module", escribe el título (y una etiqueta opcional) y haz clic en "Add Module". En un módulo, escribe el título de la lección, elige el tipo, agrega una dirección externa o referencia de recurso si la necesita, y haz clic en "Add Lesson".',
          ],
          shot: 'library-editor.png',
          alt: 'El editor de curso de la biblioteca con detalles, Add Module y lecciones',
        },
      ],
      tips: [
        'Las lecciones de diapositivas, exámenes y juegos se crean en la app de administración de un tenant. El editor de la biblioteca guarda el esquema del curso.',
      ],
    },
  },
  {
    slug: 'share-a-course',
    category: 'library',
    route: '/library',
    keywords: ['share', 'copy', 'tenants', 'compartir', 'copiar'],
    en: {
      title: 'Share a library course to organizations',
      summary:
        'Copy a library course into one or more tenants as a draft their admins can publish.',
      steps: [
        {
          title: '1. Choose the tenants',
          text: [
            'On Course library, click Share on the course. Tick the tenants to share it to and click Share.',
          ],
          shot: 'library-share.png',
          alt: 'The Share panel listing tenants with tick boxes',
        },
        {
          title: '2. Tell their admins',
          text: [
            'The page says how many draft courses were created. Each tenant gets its own copy as a draft, which its admins review and publish on their Courses page.',
          ],
        },
      ],
      tips: [
        'Each tenant’s copy is its own: later edits in the library don’t change copies already shared. Share again to send an updated copy.',
      ],
    },
    es: {
      title: 'Comparte un curso de la biblioteca con organizaciones',
      summary:
        'Copia un curso de la biblioteca a uno o varios tenants como borrador que sus administradores pueden publicar.',
      steps: [
        {
          title: '1. Elige los tenants',
          text: [
            'En Course library, haz clic en "Share" en el curso. Marca los tenants y haz clic en "Share".',
          ],
          shot: 'library-share.png',
          alt: 'El panel Share con la lista de tenants y casillas',
        },
        {
          title: '2. Avisa a sus administradores',
          text: [
            'La página dice cuántos cursos borrador se crearon. Cada tenant recibe su propia copia como borrador, que sus administradores revisan y publican en su página Courses.',
          ],
        },
      ],
      tips: [
        'La copia de cada tenant es suya: los cambios posteriores en la biblioteca no cambian las copias ya compartidas. Comparte otra vez para enviar una copia actualizada.',
      ],
    },
  },
  {
    slug: 'console-support',
    category: 'support',
    route: '/support',
    keywords: ['ticket', 'support', 'all tenants', 'soporte'],
    en: {
      title: 'Answer tickets from every organization',
      summary: 'One inbox for all tenants’ support tickets, with a tenant filter.',
      steps: [
        {
          title: '1. Open Support tickets',
          text: [
            'Click the Support tickets card on Home. Every organization’s tickets are here; each shows its tenant. Filter with Show, or search by ticket number (it starts with the tenant’s 6-digit ID), name or words.',
          ],
          shot: 'support.png',
          alt: 'The console Support tickets inbox with tickets from several organizations',
        },
        {
          title: '2. Reply',
          text: [
            'Open a ticket, type your reply, choose the status and click Send reply. The tenant’s admins see your reply too. "How to answer tickets" on the inbox page has the full guide with pictures.',
          ],
        },
      ],
      tips: [
        'New tickets are emailed to the support address set on the server, once outgoing email is working.',
      ],
    },
    es: {
      title: 'Responde tickets de todas las organizaciones',
      summary: 'Una sola bandeja para los tickets de todos los tenants, con filtro por tenant.',
      steps: [
        {
          title: '1. Abre Support tickets',
          text: [
            'Haz clic en la tarjeta "Support tickets" en Home. Aquí están los tickets de todas las organizaciones; cada uno muestra su tenant. Filtra con "Show" o busca por número (empieza con el ID de 6 dígitos del tenant), nombre o palabras.',
          ],
          shot: 'support.png',
          alt: 'La bandeja de tickets de la consola con tickets de varias organizaciones',
        },
        {
          title: '2. Responde',
          text: [
            'Abre un ticket, escribe tu respuesta, elige el estado y haz clic en "Send reply". Los administradores del tenant también ven tu respuesta. "How to answer tickets" en la bandeja tiene la guía completa con imágenes.',
          ],
        },
      ],
      tips: [
        'Los tickets nuevos se envían por correo a la dirección de soporte configurada en el servidor, cuando el correo saliente funciona.',
      ],
    },
  },
  {
    slug: 'console-errors',
    category: 'support',
    route: '/errors',
    keywords: ['error', 'traceback', 'crash', '500', 'falla'],
    en: {
      title: 'Read the error log with tracebacks',
      summary:
        'Server errors and app crashes from every organization, with the full traceback admins don’t see.',
      steps: [
        {
          title: '1. Filter',
          text: [
            'Click the Error log card on Home. Pick the Period, Where (Forge server or app crashes) and Organization (or "No organization (signed out)" for errors before sign-in), or search.',
          ],
          shot: 'errors.png',
          alt: 'The console Error log with totals, the organization filter and a list of errors',
        },
        {
          title: '2. Open one',
          text: [
            'Click an error to see where it happened, the device and the traceback. Copy for support copies it for a developer or a pull request.',
          ],
        },
      ],
      tips: [
        'Emails and secrets are scrubbed before errors are saved. Errors are kept for 90 days.',
      ],
    },
    es: {
      title: 'Lee el registro de errores con trazas',
      summary:
        'Errores del servidor y fallas de la app de todas las organizaciones, con la traza completa que los administradores no ven.',
      steps: [
        {
          title: '1. Filtra',
          text: [
            'Haz clic en la tarjeta "Error log" en Home. Elige el periodo, dónde ("Where": servidor o fallas de la app) y la organización (o "No organization (signed out)" para errores antes de iniciar sesión), o busca.',
          ],
          shot: 'errors.png',
          alt: 'El Error log de la consola con totales, el filtro de organización y una lista de errores',
        },
        {
          title: '2. Abre uno',
          text: [
            'Haz clic en un error para ver dónde pasó, el dispositivo y la traza. "Copy for support" lo copia para un desarrollador o un pull request.',
          ],
        },
      ],
      tips: ['Los correos y secretos se borran antes de guardar los errores. Se guardan 90 días.'],
    },
  },
  {
    slug: 'cross-tenant-analytics',
    category: 'records',
    route: '/analytics',
    keywords: ['analytics', 'totals', 'usage', 'análisis', 'uso'],
    en: {
      title: 'See platform totals (Cross-tenant Analytics)',
      summary:
        'Tenants, members, enrollments and completions across the platform, and per organization.',
      steps: [
        {
          title: '1. Read the totals',
          text: [
            'Click Analytics. The cards at the top show platform totals. The table lists each tenant with its status, plan, members, enrollments and completions.',
          ],
          shot: 'analytics.png',
          alt: 'Cross-tenant Analytics with total cards and the per-tenant table',
        },
      ],
      tips: [
        'Sales demo tenants (plan "demo") are left out of the platform totals.',
        'For one organization’s detail, use its admin app’s Analytics and Compliance & competency report.',
      ],
    },
    es: {
      title: 'Mira los totales de la plataforma (Cross-tenant Analytics)',
      summary:
        'Tenants, miembros, inscripciones y cursos terminados en toda la plataforma y por organización.',
      steps: [
        {
          title: '1. Lee los totales',
          text: [
            'Haz clic en "Analytics". Las tarjetas de arriba muestran los totales. La tabla lista cada tenant con su estado, plan, miembros, inscripciones y terminados.',
          ],
          shot: 'analytics.png',
          alt: 'Cross-tenant Analytics con las tarjetas de totales y la tabla por tenant',
        },
      ],
      tips: [
        'Los tenants de demostración (plan "demo") no cuentan en los totales.',
        'Para el detalle de una organización, usa Analytics y el informe "Compliance & competency" de su app de administración.',
      ],
    },
  },
  {
    slug: 'console-audit',
    category: 'records',
    route: '/audit',
    keywords: ['audit', 'evidence', 'soc 2', 'auditoría', 'evidencia'],
    en: {
      title: 'Search the audit log across organizations',
      summary: 'Every tenant and platform event, with CSV export for evidence requests.',
      steps: [
        {
          title: '1. Search',
          text: [
            'Click Audit log. Filter by Action, From and To. Tick Platform events only for console actions such as provisioning and suspending tenants. Click Search.',
            'The Tenant column shows which organization each event belongs to. Export CSV downloads what you see.',
          ],
          shot: 'audit.png',
          alt: 'The console Audit log with the Platform events only filter and the Tenant column',
        },
      ],
      tips: ['Entries can’t be edited or deleted, by anyone.'],
    },
    es: {
      title: 'Busca en el registro de auditoría de todas las organizaciones',
      summary:
        'Cada evento de tenants y de la plataforma, con exportación CSV para solicitudes de evidencia.',
      steps: [
        {
          title: '1. Busca',
          text: [
            'Haz clic en "Audit log". Filtra por acción, "From" y "To". Marca "Platform events only" para acciones de la consola como crear y suspender tenants. Haz clic en "Search".',
            'La columna "Tenant" muestra a qué organización pertenece cada evento. "Export CSV" descarga lo que ves.',
          ],
          shot: 'audit.png',
          alt: 'El Audit log de la consola con el filtro Platform events only y la columna Tenant',
        },
      ],
      tips: ['Nadie puede editar ni borrar las entradas.'],
    },
  },
  {
    slug: 'console-access-review',
    category: 'security',
    route: '/access-review',
    keywords: ['access review', 'soc 2', 'quarterly', 'revisión de accesos'],
    en: {
      title: 'Review who holds admin rights on the platform',
      summary:
        'The quarterly access review across organizations: roles, two-step status and last sign-in, then sign off.',
      steps: [
        {
          title: '1. Check and sign off',
          text: [
            'Click Access review. Check every account still needs its role, and that two-step sign-in is on. Fix anything out of date in that organization’s admin app.',
            'Type Notes and click Sign off review. Export CSV keeps the evidence.',
          ],
          shot: 'access-review.png',
          alt: 'The console Access review with accounts from every organization',
        },
      ],
    },
    es: {
      title: 'Revisa quién tiene permisos de administrador en la plataforma',
      summary:
        'La revisión trimestral de accesos de todas las organizaciones: roles, dos pasos y último inicio de sesión, y luego la firma.',
      steps: [
        {
          title: '1. Revisa y firma',
          text: [
            'Haz clic en "Access review". Revisa que cada cuenta aún necesite su rol y que tenga los dos pasos activados. Corrige lo que no esté al día en la app de administración de esa organización.',
            'Escribe notas y haz clic en "Sign off review". "Export CSV" guarda la evidencia.',
          ],
          shot: 'access-review.png',
          alt: 'El Access review de la consola con cuentas de todas las organizaciones',
        },
      ],
    },
  },
  {
    slug: 'console-security',
    category: 'security',
    route: '/security',
    keywords: ['two-step', 'mfa', 'password', 'session', 'dos pasos', 'contraseña'],
    en: {
      title: 'Keep the superadmin account safe',
      summary: 'Two-step sign-in, recovery codes, password changes and signing out other devices.',
      steps: [
        {
          title: '1. Open Security',
          text: [
            'Click Security on the console home (or next to your email at the top). Two-step sign-in is required for superadmins.',
            'Keep your recovery codes in a password manager. Change your password under Password (at least 8 characters); other devices are signed out. Sessions, Sign out of all other devices ends everything but this one.',
          ],
          shot: 'security.png',
          alt: 'The Security page with two-step sign-in, password and sessions',
        },
      ],
      tips: ['Only sign in to the console from your private sign-in address, and never share it.'],
    },
    es: {
      title: 'Mantén segura la cuenta de superadministrador',
      summary:
        'Dos pasos, códigos de recuperación, cambio de contraseña y cierre de otras sesiones.',
      steps: [
        {
          title: '1. Abre Security',
          text: [
            'Haz clic en "Security" en el inicio de la consola (o junto a tu correo arriba). Los dos pasos son obligatorios para superadministradores.',
            'Guarda tus códigos de recuperación en un gestor de contraseñas. Cambia tu contraseña en "Password" (mínimo 8 caracteres); los otros dispositivos se cierran. En "Sessions", "Sign out of all other devices" cierra todo menos esta sesión.',
          ],
          shot: 'security.png',
          alt: 'La página Security con dos pasos, contraseña y sesiones',
        },
      ],
      tips: [
        'Entra a la consola solo desde tu dirección privada de inicio de sesión y nunca la compartas.',
      ],
    },
  },
  {
    slug: 'invite-people',
    category: 'tenants',
    route: '/invites',
    keywords: [
      'invite',
      'invite link',
      'copy link',
      'demo tester',
      'new link',
      'invitar',
      'enlace',
      'probador',
    ],
    en: {
      title: 'Invite people to any organization (and demo testers)',
      summary:
        'Add an admin, instructor, learner or demo tester to any tenant, then send them the one-time link by email or by pasting it anywhere.',
      steps: [
        {
          title: '1. Open Invite people',
          text: [
            'Click Invite people in the console menu, or click the Invite button next to an organization on the Tenants page. The demo organization also has a Reset demo button there (see the guide "Reset the sales demo").',
          ],
          shot: 'invite-tenants.png',
          alt: 'The Tenants page with Invite next to every organization and Reset demo next to the demo',
        },
        {
          title: '2. Pick the organization, then fill in the person',
          text: [
            'Organization: pick from the list. Demo organizations end in "· demo". Type their Email. Name is optional and is only used in the message.',
            'Role: Admin runs the organization in the admin app. Instructor / supervisor teaches live classes, signs off practicals and sees their crews. Learner takes courses in the learner app. Demo tester is only offered for a demo organization (step 3).',
            'Email language: Organization default follows the organization’s Branding setting; pick English or Español to choose for this person. Leave "Also email the invite" ticked (the note under it says so if email isn’t set up on the server; then you copy the link instead). Click Create invite.',
          ],
          shot: 'invite-demo-tester.png',
          alt: 'The Invite people form for the demo organization with Demo tester picked and Access lasts 7 days',
        },
        {
          title: '3. Inviting a prospect to try the demo (Demo tester)',
          text: [
            'Pick the demo organization, then Demo tester, and choose Access lasts: 3, 7, 14 or 30 days.',
            'A demo tester sees the admin app (dashboards, matrix, reports, courses) and can use the learner app. They can’t add, change or remove people, so the demo logins on your sign-in sheet keep working. They don’t need an authenticator app, because the demo holds only made-up people. After their days run out they can’t sign in; click End access to stop it sooner.',
          ],
        },
        {
          title: '4. Forge emails it (copying the link is optional)',
          text: [
            'After Create invite Forge emails the invite on its own and says "Invite emailed to …": there is nothing else to do. Only if you want to send it yourself (or email isn’t set up), open "Send the link yourself instead" for the Invite link (it works once) with Copy link, and a ready-made Message to paste with Copy message.',
            'Paste it into a text, iMessage, Teams or your own email. The message says where to sign in afterwards: admins and demo testers at the organization’s admin address (for the demo, demo.admin.soteriaforge.online), learners at its learner address (demo.soteriaforge.online).',
          ],
          shot: 'invite-link.png',
          alt: 'An invite ready for a demo tester, with the link, the message to paste and the Waiting to accept list',
        },
        {
          title: '5. People who haven’t accepted yet',
          text: [
            'Under Waiting to accept (and demo testers, for the demo) you see each person and what happened to their invite email: email sent, email queued (it goes out within minutes), email failed, or email blocked (the address bounced before).',
            'Resend email makes a fresh link and emails it again. New link makes a fresh link without emailing, for you to send. Either way the old link stops working. Cancel invite takes back an invite they haven’t used. End access ends a demo tester’s access now. To see every email Forge sent, open Email in the menu (guide "Check that emails go out").',
          ],
          shot: 'invite-email-status.png',
          alt: 'Waiting to accept, with each person’s invite email status and the Resend email, New link and Cancel invite buttons',
        },
      ],
      tips: [
        'If you invite an email that already has an account there, Forge tells you so. Use New link, or if they already set a password, they click "Forgot password?" on the sign-in page.',
        'You can’t invite another superadmin from here. Superadmin is a platform role, not a tenant role.',
      ],
    },
    es: {
      title: 'Invita personas a cualquier organización (y probadores de la demo)',
      summary:
        'Agrega un administrador, instructor, alumno o probador de la demo a cualquier tenant y envíale el enlace de un solo uso por correo o pegándolo donde quieras.',
      steps: [
        {
          title: '1. Abre Invite people',
          text: [
            'Haz clic en "Invite people" en el menú de la consola, o en el botón "Invite" junto a una organización en la página Tenants. La organización de demostración también tiene ahí el botón "Reset demo" (ve la guía "Reinicia la demo de ventas").',
          ],
          shot: 'invite-tenants.png',
          alt: 'La página Tenants con "Invite" junto a cada organización y "Reset demo" junto a la demo',
        },
        {
          title: '2. Elige la organización y llena los datos de la persona',
          text: [
            '"Organization": elígela de la lista. Las organizaciones de demostración terminan en "· demo". Escribe su "Email". "Name" es opcional y solo se usa en el mensaje.',
            '"Role": "Admin" administra la organización en la app de administración. "Instructor / supervisor" da clases en vivo, aprueba prácticas y ve a sus cuadrillas. "Learner" toma cursos en la app de alumnos. "Demo tester" solo aparece para una organización de demostración (paso 3).',
            '"Email language": "Organization default" sigue lo que la organización eligió en Branding; elige "English" o "Español" para esta persona. Deja marcado "Also email the invite" (si el correo no está configurado en el servidor, la nota debajo lo indica y copias el enlace). Haz clic en "Create invite".',
          ],
          shot: 'invite-demo-tester.png',
          alt: 'El formulario Invite people para la demo con "Demo tester" elegido y acceso de 7 días',
        },
        {
          title: '3. Invitar a un prospecto a probar la demo (Demo tester)',
          text: [
            'Elige la organización de demostración, luego "Demo tester", y escoge "Access lasts": 3, 7, 14 o 30 días.',
            'Un probador de la demo ve la app de administración (paneles, matriz, reportes, cursos) y puede usar la app de alumnos. No puede agregar, cambiar ni quitar personas, así que los accesos de tu hoja de demo siguen funcionando. No necesita app de autenticación, porque la demo solo tiene personas inventadas. Cuando se acaban sus días ya no puede entrar; haz clic en "End access" para terminarlo antes.',
          ],
        },
        {
          title: '4. Forge lo envía por correo (copiar el enlace es opcional)',
          text: [
            'Después de "Create invite", Forge envía la invitación por correo solo y dice "Invite emailed to …": no tienes que hacer nada más. Solo si quieres enviarla tú (o el correo no está configurado), abre "Send the link yourself instead" para ver el "Invite link" (funciona una vez) con "Copy link" y un "Message to paste" listo con "Copy message".',
            'Pégalo en un mensaje de texto, iMessage, Teams o tu propio correo. El mensaje dice dónde entrar después: administradores y probadores en la dirección de administración de la organización (para la demo, demo.admin.soteriaforge.online), alumnos en su dirección de alumnos (demo.soteriaforge.online).',
          ],
          shot: 'invite-link.png',
          alt: 'Una invitación lista para un probador, con el enlace, el mensaje para pegar y la lista Waiting to accept',
        },
        {
          title: '5. Personas que aún no aceptan',
          text: [
            'En "Waiting to accept" (y probadores, en la demo) ves a cada persona y qué pasó con su correo de invitación: "email sent" (enviado), "email queued" (sale en unos minutos), "email failed" (falló) o "email blocked" (esa dirección rebotó antes).',
            '"Resend email" crea un enlace nuevo y lo vuelve a enviar por correo. "New link" crea un enlace nuevo sin enviarlo, para que tú lo mandes. En los dos casos el enlace anterior deja de funcionar. "Cancel invite" retira una invitación que no ha usado. "End access" termina ya el acceso de un probador. Para ver todos los correos que envió Forge, abre "Email" en el menú (guía "Revisa que salgan los correos").',
          ],
          shot: 'invite-email-status.png',
          alt: 'Waiting to accept, con el estado del correo de cada persona y los botones Resend email, New link y Cancel invite',
        },
      ],
      tips: [
        'Si invitas un correo que ya tiene cuenta ahí, Forge te lo dice. Usa "New link", o si ya creó su contraseña, que haga clic en "Forgot password?" en la página de inicio de sesión.',
        'Desde aquí no puedes invitar a otro superadministrador. Superadministrador es un rol de la plataforma, no de un tenant.',
      ],
    },
  },
  {
    slug: 'email',
    category: 'tenants',
    route: '/email',
    keywords: [
      'email',
      'mail',
      'bounce',
      'test email',
      'queued',
      'failed',
      'correo',
      'rebote',
      'prueba',
    ],
    en: {
      title: 'Check that emails go out (Email page)',
      summary:
        'See how sending is set up, send a test email, find any email Forge sent to anyone, and unblock an address that bounced.',
      steps: [
        {
          title: '1. Open Email and check the setup',
          text: [
            'Click Email in the console menu. The green Sending tag means email works. Not delivering means the server has no mail set up (emails are only written to the server log); Paused means the mail provider asked us to slow down and sending starts again at the time shown. Nothing is lost while paused.',
            'Below are where mail goes out through, the From address, where replies go, the hourly and daily limits, who hears about new support tickets, and counts for the last hour, the last 24 hours, the queue and failures this week.',
          ],
          shot: 'email-setup.png',
          alt: 'The Email page setup card: Sending, GoHighLevel, the From address, limits, counts and the Send test email form',
        },
        {
          title: '2. Send a test email',
          text: [
            'Type an address under Send a test email to, pick English or Español, and click Send test email. The line underneath says Sent, or the error from the mail provider.',
          ],
        },
        {
          title: '3. Find an email someone didn’t get',
          text: [
            'Under Sent and queued, filter by status, organization or kind (invite, password reset, certificate, reminder and so on), or type part of their address and click Search. Each row shows when, to whom, what, which organization and what happened, with the error if it failed.',
            'Queued emails are retried every minute on their own; Try now sends one straight away. Bodies are never shown, because they hold sign-in links and codes. For an invite, use Resend email on Invite people instead.',
          ],
          shot: 'email-log.png',
          alt: 'The Sent and queued list with filters, statuses and a Try now button, and the do-not-send list below',
        },
        {
          title: '4. Unblock an address',
          text: [
            'The Do-not-send list holds addresses that bounced or complained; Forge skips them so our emails keep landing in inboxes. Once the person has fixed their mailbox (or you fixed a typo), click Allow again.',
          ],
        },
      ],
      tips: [
        'Emails go out in the person’s language: their own choice on the admin People page, else their organization’s Branding setting, else English.',
        'Every kind of email goes through this one list, so if something wasn’t received, look here first.',
      ],
    },
    es: {
      title: 'Revisa que salgan los correos (página Email)',
      summary:
        'Mira cómo está configurado el envío, envía un correo de prueba, encuentra cualquier correo que Forge mandó y desbloquea una dirección que rebotó.',
      steps: [
        {
          title: '1. Abre Email y revisa la configuración',
          text: [
            'Haz clic en "Email" en el menú de la consola. La etiqueta verde "Sending" significa que el correo funciona. "Not delivering" significa que el servidor no tiene correo configurado (los correos solo se escriben en el registro del servidor); "Paused" significa que el proveedor pidió bajar el ritmo y el envío sigue a la hora que se muestra. No se pierde nada.',
            'Debajo ves por dónde sale el correo, la dirección "From", a dónde van las respuestas, los límites por hora y por día, quién recibe los tickets de soporte nuevos y los conteos de la última hora, las últimas 24 horas, la cola y las fallas de la semana.',
          ],
          shot: 'email-setup.png',
          alt: 'La tarjeta de configuración de Email: Sending, GoHighLevel, la dirección From, límites, conteos y el formulario de correo de prueba',
        },
        {
          title: '2. Envía un correo de prueba',
          text: [
            'Escribe una dirección en "Send a test email to", elige "English" o "Español" y haz clic en "Send test email". La línea de abajo dice "Sent" o el error del proveedor.',
          ],
        },
        {
          title: '3. Encuentra un correo que alguien no recibió',
          text: [
            'En "Sent and queued", filtra por estado, organización o tipo (invitación, restablecer contraseña, certificado, recordatorio, etc.), o escribe parte de su dirección y haz clic en "Search". Cada fila dice cuándo, a quién, qué, de qué organización y qué pasó, con el error si falló.',
            'Los correos en cola se reintentan solos cada minuto; "Try now" envía uno de inmediato. Nunca se muestra el contenido, porque lleva enlaces y códigos de acceso. Para una invitación, usa "Resend email" en "Invite people".',
          ],
          shot: 'email-log.png',
          alt: 'La lista Sent and queued con filtros, estados y un botón Try now, y la lista de no enviar debajo',
        },
        {
          title: '4. Desbloquea una dirección',
          text: [
            '"Do-not-send list" guarda las direcciones que rebotaron o se quejaron; Forge las salta para que nuestros correos sigan llegando a la bandeja de entrada. Cuando la persona arregle su buzón (o corrijas un error de escritura), haz clic en "Allow again".',
          ],
        },
      ],
      tips: [
        'Los correos salen en el idioma de la persona: el que se eligió para ella en la página People de administración, si no el de Branding de su organización, si no inglés.',
        'Todos los tipos de correo pasan por esta lista, así que si algo no llegó, busca aquí primero.',
      ],
    },
  },
  {
    slug: 'reset-the-demo',
    category: 'tenants',
    route: '/invites',
    keywords: ['reset demo', 'demo', 'granite peak', 'reiniciar', 'demostración'],
    en: {
      title: 'Reset the sales demo',
      summary:
        'Put the demo company (Granite Peak Distribution) back to its starting story after people have played with it.',
      steps: [
        {
          title: '1. Open Reset the demo',
          text: [
            'Click Reset demo next to the demo organization on the Tenants page, or open Invite people, pick the demo organization and scroll to Reset the demo at the bottom.',
            'Choose whether to keep demo testers’ access. Ticked, prospects you invited can still sign in; their own clicks are still cleared.',
            'Type demo in the box (so a reset is never one stray tap), then click Reset demo. It takes a few seconds.',
          ],
          shot: 'demo-reset-panel.png',
          alt: 'The Reset the demo panel with the keep testers box, the confirm box and the Reset demo button',
        },
        {
          title: '2. What a reset does',
          text: [
            'Clears what people did: progress, quiz attempts, XP, badges, streaks, practical evaluations, live classes, arcade scores, coach questions and training assignments.',
            'Puts the 18 demo people back with their names, roles, pictures and the same passwords and PINs as your sign-in sheet. People added during demos are removed, and courses built during demos are archived (not deleted). The company name, colours and modules go back, and the story is written again dated from today.',
            'Kept as they are: support tickets, the error log, the email log and the audit trail. The reset itself shows in the Audit log as tenant.demo.reset.',
          ],
          shot: 'demo-reset-done.png',
          alt: 'The Reset the demo panel after a reset finished',
        },
      ],
      tips: [
        'Only an organization on the demo plan can be reset. The database refuses to wipe history for any other organization, and a customer organization can’t be switched to the demo plan.',
      ],
    },
    es: {
      title: 'Reinicia la demo de ventas',
      summary:
        'Regresa la empresa de demostración (Granite Peak Distribution) a su historia inicial después de que la gente la haya usado.',
      steps: [
        {
          title: '1. Abre Reset the demo',
          text: [
            'Haz clic en "Reset demo" junto a la organización de demostración en la página Tenants, o abre "Invite people", elige la organización de demostración y baja hasta "Reset the demo".',
            'Decide si conservas el acceso de los probadores ("Keep demo testers’ access"). Marcado, los prospectos que invitaste pueden seguir entrando; lo que ellos hicieron igual se borra.',
            'Escribe demo en la casilla (para que un reinicio nunca sea un toque accidental) y haz clic en "Reset demo". Tarda unos segundos.',
          ],
          shot: 'demo-reset-panel.png',
          alt: 'El panel Reset the demo con la casilla de probadores, la casilla de confirmación y el botón Reset demo',
        },
        {
          title: '2. Qué hace un reinicio',
          text: [
            'Borra lo que hizo la gente: progreso, intentos de quiz, XP, insignias, rachas, evaluaciones prácticas, clases en vivo, puntajes del arcade, preguntas al coach y asignaciones de capacitación.',
            'Regresa a las 18 personas de la demo con sus nombres, roles, fotos y las mismas contraseñas y PIN de tu hoja de accesos. Se quitan las personas agregadas durante demos y se archivan (no se borran) los cursos creados en demos. Vuelven el nombre, los colores y los módulos de la empresa, y la historia se escribe de nuevo con fecha de hoy.',
            'Se conservan: tickets de soporte, registro de errores, registro de correos y la bitácora de auditoría. El reinicio aparece en "Audit log" como tenant.demo.reset.',
          ],
          shot: 'demo-reset-done.png',
          alt: 'El panel Reset the demo después de terminar un reinicio',
        },
      ],
      tips: [
        'Solo se puede reiniciar una organización con plan demo. La base de datos se niega a borrar el historial de cualquier otra, y una organización de cliente no se puede cambiar al plan demo.',
      ],
    },
  },
];

const FAQS: readonly WikiFaq[] = [
  {
    category: 'tenants',
    slug: 'provision-a-tenant',
    en: {
      q: 'Can I rename a tenant’s subdomain?',
      a: 'No. The Tenant ID (subdomain) is permanent because addresses, records and ticket numbers hang off it. The Display Name can be different from it.',
    },
    es: {
      q: '¿Puedo cambiar el subdominio de un tenant?',
      a: 'No. El Tenant ID (subdominio) es permanente porque de él dependen direcciones, registros y números de ticket. El nombre visible ("Display Name") puede ser distinto.',
    },
  },
  {
    category: 'tenants',
    slug: 'suspend-or-archive',
    en: {
      q: 'Does suspending a tenant delete anything?',
      a: 'No. Suspend and Archive only block sign-in and hide the data. Activate brings everything back exactly as it was.',
    },
    es: {
      q: '¿Suspender un tenant borra algo?',
      a: 'No. "Suspend" y "Archive" solo bloquean el acceso y ocultan los datos. "Activate" regresa todo tal como estaba.',
    },
  },
  {
    category: 'tenants',
    slug: 'invite-people',
    en: {
      q: 'The first admin never got their invite email.',
      a: 'Open Invite people, pick their organization and find them under Waiting to accept: the line under their name says whether the email was sent, failed or blocked. Ask them to check spam, then click Resend email. If it still doesn’t arrive, click New link and send the link yourself (text, chat or your own email). The Email page shows every email and its error.',
    },
    es: {
      q: 'El primer administrador nunca recibió su invitación.',
      a: 'Abre "Invite people", elige su organización y búscalo en "Waiting to accept": la línea bajo su nombre dice si el correo se envió, falló o se bloqueó. Pídele que revise spam y haz clic en "Resend email". Si aún no llega, haz clic en "New link" y envía tú el enlace (mensaje, chat o tu propio correo). La página "Email" muestra cada correo y su error.',
    },
  },
  {
    category: 'library',
    slug: 'share-a-course',
    en: {
      q: 'I fixed a library course. Do tenants get the fix?',
      a: 'Not automatically. Each shared copy belongs to that tenant. Share the course again to send a new draft, or fix the tenant’s copy in its admin app.',
    },
    es: {
      q: 'Corregí un curso de la biblioteca. ¿Los tenants reciben la corrección?',
      a: 'No automáticamente. Cada copia compartida es del tenant. Comparte el curso otra vez para enviar un borrador nuevo, o corrige la copia en la app de administración del tenant.',
    },
  },
  {
    category: 'records',
    en: {
      q: 'Someone shows a certificate that looks fake, or one must be withdrawn.',
      a: 'Check its code at soteriaforge.online/verify. To withdraw a real one, a superadmin uses "Withdraw" on it under Issued certificates in the server’s break-glass Django admin (off unless turned on for that job). The check page then shows it as revoked.',
    },
    es: {
      q: 'Alguien muestra un certificado que parece falso, o hay que retirar uno.',
      a: 'Revisa su código en soteriaforge.online/verify. Para retirar uno real, un superadministrador usa "Withdraw" en "Issued certificates" del admin de Django de emergencia del servidor (apagado salvo que se active para eso). La página de verificación lo mostrará como revocado.',
    },
  },
  {
    category: 'records',
    slug: 'cross-tenant-analytics',
    en: {
      q: 'Why don’t the platform totals include the demo tenant?',
      a: 'Tenants on the "demo" plan are sales demos with made-up people, so they are left out of the platform totals on purpose.',
    },
    es: {
      q: '¿Por qué los totales no incluyen el tenant de demostración?',
      a: 'Los tenants con plan "demo" son demostraciones de ventas con personas inventadas, así que se excluyen a propósito.',
    },
  },
  {
    category: 'support',
    slug: 'console-support',
    en: {
      q: 'Who answers a ticket, the tenant’s admin or us?',
      a: 'Either. Tenant admins see and answer their own organization’s tickets; the console sees every organization’s. Both see each other’s replies, so check the conversation before answering.',
    },
    es: {
      q: '¿Quién responde un ticket, el administrador del tenant o nosotros?',
      a: 'Cualquiera. Los administradores ven y responden los de su organización; la consola ve los de todas. Ambos ven las respuestas del otro, así que revisa la conversación antes de responder.',
    },
  },
  {
    category: 'security',
    slug: 'console-security',
    en: {
      q: 'I lost the phone with my authenticator app.',
      a: 'Sign in with a recovery code and set up two-step sign-in again on Security. With no codes left, recovery needs someone with server access to reset two-step sign-in for your account.',
    },
    es: {
      q: 'Perdí el teléfono con mi app autenticadora.',
      a: 'Entra con un código de recuperación y configura de nuevo los dos pasos en Security. Sin códigos, recuperarla necesita a alguien con acceso al servidor para restablecer los dos pasos de tu cuenta.',
    },
  },
];

export const CONSOLE_WIKI: WikiBook = {
  en: {
    title: 'Console wiki and FAQ',
    intro:
      'Step-by-step guides for the superadmin console, each with a picture, plus answers to common questions. For work inside one organization, use the Wiki & FAQ in its admin app.',
  },
  es: {
    title: 'Wiki y preguntas frecuentes de la consola',
    intro:
      'Guías paso a paso para la consola de superadministración, cada una con una imagen, y respuestas a preguntas comunes. Para trabajar dentro de una organización, usa "Wiki & FAQ" de su app de administración.',
  },
  assetBase: 'assets/wiki/console',
  categories: CATEGORIES,
  articles: ARTICLES,
  faqs: FAQS,
};
