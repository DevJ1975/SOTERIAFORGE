// Card-game configuration model
export * from './lib/card-game.model';
// Activity grading: the browser sends answers, the server (forge_deck) grades them.
export * from './lib/activity-grade';
// Premium feel shared by games and quizzes: drag, particles, score ring, motion.
export * from './lib/fx';

// Accessible (keyboard + screen-reader) DOM game renderer — the default.
export * from './lib/accessible-card-game.component';
export * from './lib/hotspot-inspection.component';
export * from './lib/sort-board.component';
export * from './lib/story-cards.component';
export * from './lib/document-hunt.component';
export * from './lib/game-player.component';

// Game engine components
// These components are designed to be @defer-loaded by host apps.
// See libs/games/src/lib/README.md for usage guidance.
export * from './lib/phaser-host.component';
export * from './lib/rive-character.component';
export * from './lib/unity-embed.component';
