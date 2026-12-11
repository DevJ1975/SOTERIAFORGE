import type { SfTourStep } from '@assurance/ui';

/** The admin console's first-login tour (training admins and instructors), on the home page. */
export const ADMIN_TOUR: readonly SfTourStep[] = [
  {
    en: {
      title: 'Welcome to your admin console',
      body: 'A quick look at where things are and what to do first. It takes under a minute, and you can skip it.',
    },
    es: {
      title: 'Bienvenido a tu consola de administración',
      body: 'Un vistazo rápido a dónde está cada cosa y qué hacer primero. Toma menos de un minuto y puedes saltarlo.',
    },
  },
  {
    target: '[data-testid="tenant-id"]',
    en: {
      title: 'Your Tenant ID',
      body: 'Shared iPads and the Student login on soteriaforge.online use this 6-digit number to find your company. Share it with supervisors and workers.',
    },
    es: {
      title: 'Tu Tenant ID',
      body: 'Los iPad compartidos y el acceso de estudiantes en soteriaforge.online usan este número de 6 dígitos para encontrar tu empresa. Compártelo con supervisores y trabajadores.',
    },
  },
  {
    target: '.admin-dash__grid',
    en: {
      title: 'Every tool is a tile',
      body: 'Members, Courses, Training matrix, reports and more. Instructors will find Practical evaluations and Coach review here too.',
    },
    es: {
      title: 'Cada herramienta es un mosaico',
      body: 'Members, Courses, Training matrix, informes y más. Los instructores también encuentran aquí Practical evaluations y Coach review.',
    },
  },
  {
    target: 'a[href="/security"]',
    en: {
      title: 'Lock down your account first',
      body: 'Turn on two-step sign-in under Security. Admin accounts need it, and it keeps your people’s records safe.',
    },
    es: {
      title: 'Primero protege tu cuenta',
      body: 'Activa el inicio de sesión en dos pasos en Security. Las cuentas de administrador lo necesitan y protege los registros de tu gente.',
    },
  },
  {
    target: 'a[href="/training-matrix"]',
    en: {
      title: 'The fastest way to get going',
      body: 'Add your logo in Branding, list your positions and their courses in the Training matrix, then add people in Members. Forge assigns their training and sends the reminders.',
    },
    es: {
      title: 'La forma más rápida de empezar',
      body: 'Agrega tu logotipo en Branding, crea tus puestos y sus cursos en la Training matrix y luego agrega personas en Members. Forge asigna su formación y envía los recordatorios.',
    },
  },
  {
    en: {
      title: 'Help when you need it',
      body: 'The help center has step-by-step guides for admins, instructors and learners, in English and Spanish. Replay this tour from “Take the tour” at the bottom of the page.',
    },
    es: {
      title: 'Ayuda cuando la necesites',
      body: 'El centro de ayuda tiene guías paso a paso para administradores, instructores y estudiantes, en inglés y español. Repite este recorrido desde “Take the tour” al final de la página.',
    },
  },
];
