import type { SfTourStep } from '@assurance/ui';

/**
 * The learner's first-login tour. Targets are shell selectors from SfAppShellComponent;
 * one that isn't on screen (search is hidden on phones, for example) just shows the card.
 */
export const LEARNER_TOUR: readonly SfTourStep[] = [
  {
    en: {
      title: 'Welcome to Soteria Forge',
      body: 'Here’s a 30-second look around so you know where everything is. You can skip it any time.',
    },
    es: {
      title: 'Bienvenido a Soteria Forge',
      body: 'Aquí tienes un recorrido de 30 segundos para que sepas dónde está todo. Puedes saltarlo cuando quieras.',
    },
  },
  {
    target: '.sf-shell__nav',
    en: {
      title: 'Your training, one tap away',
      body: 'Home shows the courses assigned to you and when they’re due. Courses has everything you can take, Engage is for live classes, and Progress shows your XP and your crew.',
    },
    es: {
      title: 'Tu formación, a un toque',
      body: 'Home muestra los cursos asignados y sus fechas límite. Courses tiene todo lo que puedes tomar, Engage es para clases en vivo y Progress muestra tus XP y tu equipo.',
    },
  },
  {
    target: '.sf-shell__search',
    en: {
      title: 'Find a course fast',
      body: 'Search by topic, like “forklift” or “lockout”.',
    },
    es: {
      title: 'Encuentra un curso rápido',
      body: 'Busca por tema, como “montacargas” o “bloqueo”.',
    },
  },
  {
    en: {
      title: 'Stuck? Ask Otis',
      body: 'Inside any lesson, Otis answers questions from your company’s own course. Mark an answer unhelpful and your instructor will improve it.',
    },
    es: {
      title: '¿Atorado? Pregúntale a Otis',
      body: 'En cualquier lección, Otis responde con el curso de tu propia empresa. Marca una respuesta como poco útil y tu instructor la mejorará.',
    },
  },
  {
    target: '.sf-shell__user--link, .sf-shell__rail-avatar',
    en: {
      title: 'Make it yours',
      body: 'Open your profile to pick an avatar or add a photo. Your day streak grows each day you train.',
    },
    es: {
      title: 'Hazlo tuyo',
      body: 'Abre tu perfil para elegir un avatar o agregar una foto. Tu racha de días crece cada día que entrenas.',
    },
  },
  {
    en: {
      title: 'Help is always here',
      body: 'Step-by-step guides are in the help center, in English and Spanish. Replay this tour any time from “Take the tour” at the bottom of the page.',
    },
    es: {
      title: 'La ayuda siempre está aquí',
      body: 'Las guías paso a paso están en el centro de ayuda, en inglés y español. Repite este recorrido cuando quieras desde “Take the tour” al final de la página.',
    },
  },
];
