import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { OtisComponent } from '@assurance/ai-tutor';
import { DemoFormComponent } from '../components/demo-form.component';
import { HeroComponent } from '../components/hero.component';
import { ParallaxDirective, RevealDirective, TiltDirective } from '../components/motion.directives';
import { ROADMAP_FEATURE, ROADMAP_GAMES, ROADMAP_ITEMS } from '../core/roadmap-content';
import { CASE_DOWNLOADS, FIRE_TRAINER, MANUFACTURING, REWARDS } from '../core/features-content';
import { CATALOG_COURSES, STATUS_LABEL } from '../core/catalog-data';
import { HAZCOM_SPOTLIGHT, LEARN_BY_SEEING, LIBRARY_INTRO } from '../core/library-content';
import { LoopVideoComponent } from '../components/loop-video.component';
import {
  LMS_COMPARE,
  LMS_FAQ,
  LMS_POINTS,
  LMS_SUMMARY,
  SCREEN_LOOPS,
  SCREENSHOTS,
  SEO_UPDATED,
} from '../core/lms-content';
import { OtisDock } from '../components/otis-dock.service';
import {
  BUILD_FEATURES,
  DEMO_LINKS,
  IMMERSIVE_CARDS,
  IMMERSIVE_STEPS,
  INDUSTRIES,
  PRODUCT,
  PROVE_POINTS,
  SECURITY_POINTS,
  SERVICE_PACKAGES,
  SERVICE_STEPS,
  SERVICES_TRUST,
  SITE,
} from '../core/site-content';
import { SeoService } from '../core/seo.service';

/** The marketing home page: one long scroll from the hero to the demo form. */
@Component({
  selector: 'assurance-landing',
  standalone: true,
  imports: [
    RouterLink,
    LoopVideoComponent,
    OtisComponent,
    DemoFormComponent,
    HeroComponent,
    RevealDirective,
    ParallaxDirective,
    TiltDirective,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <sf-hero />

    <!-- Who it's for -->
    <section class="band band--cream" id="industries" aria-labelledby="ind-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Built for crews on their feet</p>
          <h2 id="ind-title" class="section-title">Wherever the work is dangerous, Forge fits.</h2>
        </div>
        <ul class="industry-grid">
          @for (ind of industries; track ind.title; let i = $index) {
            <li class="industry" [sfReveal]="i * 80">
              <img [src]="ind.image" alt="" loading="lazy" />
              <div class="industry__text">
                <h3>{{ ind.title }}</h3>
                <p>{{ ind.line }}</p>
              </div>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- What it is: the safety training LMS, answer first -->
    <section class="band band--white" id="lms" aria-labelledby="lms-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Safety training LMS</p>
          <h2 id="lms-title" class="section-title">
            The LMS built for safety training, not bolted onto it.
          </h2>
          <p class="section-lede">{{ lmsSummary }}</p>
        </div>
        <ul class="ticks lms-points" sfReveal="80">
          @for (p of lmsPoints; track p) {
            <li>{{ p }}</li>
          }
        </ul>
        <div class="lms-compare" sfReveal="120">
          <table>
            <caption>
              Soteria Forge compared with a general-purpose LMS
            </caption>
            <thead>
              <tr>
                <th scope="col">What you need</th>
                <th scope="col">General-purpose LMS</th>
                <th scope="col">Soteria Forge</th>
              </tr>
            </thead>
            <tbody>
              @for (r of lmsCompare; track r.need) {
                <tr>
                  <th scope="row">{{ r.need }}</th>
                  <td data-label="General-purpose LMS">{{ r.generic }}</td>
                  <td data-label="Soteria Forge">{{ r.forge }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- Walkthrough video -->
    <section class="band band--dark band--photo" id="tour" aria-labelledby="tour-title">
      <div class="band__bg" aria-hidden="true">
        <img sfParallax="0.18" [src]="site + '/aerial.webp'" alt="" loading="lazy" />
      </div>
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">Product tour · under 4 minutes</p>
          <h2 id="tour-title" class="section-title">See the whole platform, start to finish.</h2>
          <p class="section-lede">
            A course, the forklift simulator, a live class and the reports your auditors ask for.
          </p>
        </div>
        <div class="tour" sfReveal="100">
          <video
            class="tour__video"
            controls
            playsinline
            preload="none"
            [poster]="site + '/explainer-poster.jpg'"
            [src]="site + '/soteria-forge-explainer.mp4'"
            aria-label="Soteria Forge explainer video, with captions"
          ></video>
        </div>
        <div class="center-ctas" sfReveal="150">
          <a class="site-btn site-btn--ember" routerLink="/demo">Book a live demo</a>
          <button type="button" class="site-btn site-btn--glass" (click)="dock.open()">
            Ask Otis a question
          </button>
        </div>
      </div>
    </section>

    <!-- Course library: every course, released or coming, with its trailer. The list is
         in core/catalog-data.ts so the /catalog page and this section never disagree. -->
    <section class="band band--cream" id="library" aria-labelledby="lib-title">
      <div class="site-wrap">
        <div class="split lib-intro">
          <div class="split__text" sfReveal>
            <p class="eyebrow">The course library</p>
            <h2 id="lib-title" class="section-title">
              Safety courses, <span class="ember-text">ready to assign.</span>
            </h2>
            <p class="section-lede">{{ libraryIntro.lede }}</p>
            <div class="center-ctas center-ctas--left">
              <a class="site-btn site-btn--ember" routerLink="/demo">See them on a demo</a>
              <a class="text-link" routerLink="/catalog">Open the course catalog →</a>
            </div>
          </div>
          <figure class="split__media" sfReveal="120">
            <div class="screen">
              <sf-loop-video
                [src]="libraryIntro.clip.src"
                [label]="libraryIntro.clip.label"
                [ratio]="libraryIntro.clip.ratio"
              />
            </div>
            <figcaption class="lib-intro__cap">
              What learners see: folders with a trailer for each course.
            </figcaption>
          </figure>
        </div>

        <h3 class="lib-heading" sfReveal>Available now</h3>
        <ul class="lib-grid">
          @for (c of coursesNow; track c.id; let i = $index) {
            <li class="lib-card" [sfReveal]="(i % 2) * 90">
              <div class="lib-card__media">
                <sf-loop-video [src]="c.trailer" [label]="c.trailerLabel" ratio="16 / 9" />
                <span class="lib-status lib-status--now">{{ statusLabel[c.status] }}</span>
              </div>
              <div class="lib-card__body">
                <p class="lib-card__aud">{{ c.audience }}</p>
                <h4>{{ c.title }}</h4>
                <p>{{ c.description }}</p>
                <ul class="lib-facts" aria-label="Course facts">
                  @for (f of c.facts; track f) {
                    <li>{{ f }}</li>
                  }
                </ul>
                <p class="lib-card__covers">{{ c.covers }}</p>
                <a class="text-link" routerLink="/demo" [queryParams]="{ course: c.id }"
                  >Ask about this course →</a
                >
              </div>
            </li>
          }
        </ul>

        <h3 class="lib-heading" sfReveal>Coming soon</h3>
        <p class="lib-sub" sfReveal>
          Built and in final review. Customers get them as each one is released.
        </p>
        <ul class="lib-grid lib-grid--soon">
          @for (c of coursesSoon; track c.id; let i = $index) {
            <li class="lib-card" [sfReveal]="(i % 4) * 80">
              <div class="lib-card__media">
                <sf-loop-video [src]="c.trailer" [label]="c.trailerLabel" ratio="16 / 9" />
                <span class="lib-status">{{ statusLabel[c.status] }}</span>
              </div>
              <div class="lib-card__body">
                <p class="lib-card__aud">{{ c.audience }}</p>
                <h4>{{ c.title }}</h4>
                <p>{{ c.description }}</p>
                <p class="lib-card__covers">{{ c.covers }}</p>
              </div>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Low-literacy design: photo-first activities and read-aloud. A selling point. -->
    <section class="band band--dark band--glow" id="learn-by-seeing" aria-labelledby="see-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Built for every reader</p>
          <h2 id="see-title" class="section-title">
            For crews who <span class="ember-text">learn by seeing.</span>
          </h2>
          <p class="section-lede">{{ seeing.lede }}</p>
          <ul class="ticks see-points">
            @for (pt of seeing.points; track pt) {
              <li>{{ pt }}</li>
            }
          </ul>
        </div>
        <ul class="reward-grid see-grid">
          @for (s of seeing.screens; track s.title; let i = $index) {
            <li class="reward-card" [sfReveal]="(i % 2) * 120">
              <div class="screen">
                <sf-loop-video [src]="s.clip.src" [label]="s.clip.label" [ratio]="s.clip.ratio" />
              </div>
              <h3>{{ s.title }}</h3>
              <p>{{ s.body }}</p>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- New: Forge Manufacturing -->
    <section class="band band--cream" id="manufacturing" aria-labelledby="mfg-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">New course · Forge Manufacturing</p>
          <h2 id="mfg-title" class="section-title">
            Manufacturing safety, <span class="ember-text">fourteen lessons</span> deep.
          </h2>
          <p class="section-lede">{{ mfg.lede }}</p>
        </div>
        <div class="feature-duo" sfReveal="80">
          <figure class="feature-duo__main">
            <div class="screen screen--dark">
              <div class="screen__bar" aria-hidden="true">
                <span></span><span></span><span></span>
              </div>
              <sf-loop-video
                [src]="mfg.slides.src"
                [label]="mfg.slides.label"
                [ratio]="mfg.slides.ratio"
              />
            </div>
            <figcaption>Narrated slides with captions, tied to the standard.</figcaption>
          </figure>
          <figure class="feature-duo__side">
            <div class="screen">
              <sf-loop-video
                [src]="mfg.sort.src"
                [label]="mfg.sort.label"
                [ratio]="mfg.sort.ratio"
              />
            </div>
            <figcaption>Hands-on practice: sort, match, find the hazard.</figcaption>
          </figure>
        </div>
        <div class="feature-points" sfReveal="120">
          <ul class="ticks">
            @for (pt of mfg.points; track pt) {
              <li>{{ pt }}</li>
            }
          </ul>
          <div class="center-ctas center-ctas--left">
            <a class="site-btn site-btn--ember" routerLink="/demo">See it on a demo</a>
            <a class="text-link" routerLink="/catalog">Browse the course catalog →</a>
          </div>
        </div>
      </div>
    </section>

    <!-- New: Hazard Communication -->
    <section class="band band--white" id="hazcom" aria-labelledby="hz-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">New course · Hazard Communication</p>
          <h2 id="hz-title" class="section-title">
            Your right to know, <span class="ember-text">learned hands-on.</span>
          </h2>
          <p class="section-lede">{{ hazcom.lede }}</p>
        </div>
        <div class="feature-duo" sfReveal="80">
          <figure class="feature-duo__main">
            <div class="screen screen--dark">
              <div class="screen__bar" aria-hidden="true">
                <span></span><span></span><span></span>
              </div>
              <sf-loop-video
                [src]="hazcom.slides.src"
                [label]="hazcom.slides.label"
                [ratio]="hazcom.slides.ratio"
              />
            </div>
            <figcaption>Narrated slides with captions and the standard behind them.</figcaption>
          </figure>
          <figure class="feature-duo__side">
            <div class="screen">
              <sf-loop-video
                [src]="hazcom.sort.src"
                [label]="hazcom.sort.label"
                [ratio]="hazcom.sort.ratio"
              />
            </div>
            <figcaption>Drag each pictogram to the harm it warns about.</figcaption>
          </figure>
        </div>
        <div class="feature-points" sfReveal="120">
          <ul class="ticks">
            @for (pt of hazcom.points; track pt) {
              <li>{{ pt }}</li>
            }
          </ul>
          <div class="center-ctas center-ctas--left">
            <a
              class="site-btn site-btn--ember"
              routerLink="/demo"
              [queryParams]="{ course: 'hazcom' }"
              >See it on a demo</a
            >
            <a class="text-link" routerLink="/" fragment="library">See the whole library →</a>
          </div>
        </div>
      </div>
    </section>

    <!-- New: fire extinguisher sim -->
    <section class="band band--dark band--glow" id="fire-trainer" aria-labelledby="fire-title">
      <div class="site-wrap split">
        <div class="split__text" sfReveal>
          <p class="eyebrow">New simulator · Fire extinguisher trainer</p>
          <h2 id="fire-title" class="section-title">
            Pull, aim, squeeze, sweep. <span class="ember-text">Before the real thing.</span>
          </h2>
          <p class="section-lede">
            A 3D training bay where Coach Ray walks every learner through choosing the right
            extinguisher and putting out a live fire, safely, on any screen.
          </p>
          <ul class="ticks">
            @for (pt of fire.points; track pt) {
              <li>{{ pt }}</li>
            }
          </ul>
          <div class="center-ctas center-ctas--left">
            <a class="site-btn site-btn--ember" [href]="fire.url" target="_blank" rel="noopener"
              >Try the fire trainer</a
            >
            <a class="site-btn site-btn--glass" routerLink="/demo">Book a demo</a>
          </div>
        </div>
        <figure class="split__media" sfReveal="120">
          <div class="screen screen--dark">
            <div class="screen__bar" aria-hidden="true">
              <span></span><span></span><span></span>
            </div>
            <sf-loop-video
              [src]="fire.clip.src"
              [label]="fire.clip.label"
              [ratio]="fire.clip.ratio"
            />
          </div>
          <img class="split__photo" [src]="fire.still" [alt]="fire.stillAlt" loading="lazy" />
        </figure>
      </div>
    </section>

    <!-- Build -->
    @for (f of build; track f.id) {
      <section class="band band--cream" [id]="f.id" [attr.aria-labelledby]="f.id + '-title'">
        <div class="site-wrap split">
          <div class="split__text" sfReveal>
            <p class="eyebrow">{{ f.eyebrow }}</p>
            <h2 [id]="f.id + '-title'" class="section-title">{{ f.title }}</h2>
            <p class="section-lede">{{ f.body }}</p>
            <ul class="ticks">
              @for (p of f.points; track p) {
                <li>{{ p }}</li>
              }
            </ul>
            <a class="text-link" routerLink="/catalog">Browse the course catalog →</a>
          </div>
          <figure class="split__media" sfReveal="120">
            <div class="screen" sfTilt>
              <div class="screen__bar" aria-hidden="true">
                <span></span><span></span><span></span>
              </div>
              <img [src]="f.image" [alt]="f.imageAlt" loading="lazy" />
            </div>
            <img
              class="split__photo"
              sfParallax="-0.08"
              [src]="site + '/ppe-640.webp'"
              alt=""
              aria-hidden="true"
              loading="lazy"
            />
          </figure>
        </div>
      </section>
    }

    <!-- Immersive showcase -->
    <section class="band band--dark band--glow" id="immersive" aria-labelledby="imm-title">
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Immersive lessons · Real product</p>
          <h2 id="imm-title" class="section-title">
            Put them on the forklift <span class="ember-text">before</span> they're on the forklift.
          </h2>
          <p class="section-lede">
            A 3D forklift simulator that runs in the browser. Coach Ray walks the learner around the
            truck, they run the pre-shift check, find the defect, tag it out and drive the route,
            with every step tied to 29 CFR 1910.178.
          </p>
        </div>
        <div class="showcase" sfReveal="80">
          <div class="showcase__main screen screen--dark" sfTilt>
            <div class="screen__bar" aria-hidden="true">
              <span></span><span></span><span></span>
            </div>
            <img
              [src]="product + '/sim-gameplay.webp'"
              alt="The Soteria Forge forklift simulator: Coach Ray coaching a pre-shift check in a 3D warehouse"
              loading="lazy"
            />
          </div>
          <div class="showcase__side">
            <div class="screen screen--dark">
              <video
                muted
                loop
                playsinline
                autoplay
                preload="none"
                [poster]="product + '/sim-launch.webp'"
                [src]="product + '/sim-clip.mp4'"
                aria-label="Short clip of the simulator in action"
              ></video>
            </div>
            <p class="showcase__caption">
              Real captures from Soteria Forge. Keyboard or touch controls, with a slide version for
              anyone who can't run the sim.
            </p>
            <a class="site-btn site-btn--ember" routerLink="/demo">Try it on a demo</a>
          </div>
        </div>
        <ul class="card-grid">
          @for (c of immersiveCards; track c.title; let i = $index) {
            <li class="shot-card" [sfReveal]="i * 90">
              <div class="shot-card__img">
                <img [src]="c.image" [alt]="c.imageAlt" loading="lazy" />
              </div>
              <h3>{{ c.title }}</h3>
              <p>{{ c.body }}</p>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Forge Immersive in the classroom -->
    <section class="band band--cream" id="immersive-live" aria-labelledby="live-title">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">Forge Immersive · Live in the training room</p>
          <h2 id="live-title" class="section-title">
            One scene on the big screen. Every phone in the game.
          </h2>
          <p class="section-lede">
            The instructor drives an immersive scene on the TV while the crew plays along on their
            phones. Nobody's staring at slides; everyone's hunting hazards.
          </p>
        </div>
        <div class="classroom" sfReveal="80">
          <div class="classroom__photo">
            <img
              sfParallax="0.06"
              [src]="site + '/classroom.webp'"
              alt="A crew in hi-vis vests answering on their phones while an immersive warehouse scene plays on the training-room TV"
              loading="lazy"
            />
          </div>
          <ol class="classroom__steps">
            @for (s of immersiveSteps; track s.title; let i = $index) {
              <li [sfReveal]="i * 90">
                <span class="classroom__num">{{ i + 1 }}</span>
                <div>
                  <h3>{{ s.title }}</h3>
                  <p>{{ s.body }}</p>
                </div>
              </li>
            }
          </ol>
        </div>
        <div class="trio">
          <figure class="trio__item" sfReveal>
            <img
              [src]="site + '/presenter-640.webp'"
              alt="An instructor running the lesson from a laptop while the scene shows on the TV"
              loading="lazy"
            />
            <figcaption>
              <strong>Instructor view</strong> Notes, answers and names stay on the laptop.
            </figcaption>
          </figure>
          <figure class="trio__item" sfReveal="90">
            <img
              [src]="site + '/classroom-game-640.webp'"
              alt="Workers cheering during a Hazard Board crew game"
              loading="lazy"
            />
            <figcaption>
              <strong>Crew games</strong> Hazard Board and team challenges, scored live.
            </figcaption>
          </figure>
          <figure class="trio__item" sfReveal="180">
            <img
              [src]="product + '/engage-live.webp'"
              alt="Forge Engage live class screen with Zoom mode"
              loading="lazy"
            />
            <figcaption>
              <strong>Remote crews too</strong> Forge Engage runs live classes with Zoom built in.
            </figcaption>
          </figure>
        </div>
      </div>
    </section>

    <!-- Prove it -->
    <section class="band band--dark band--photo" id="prove-it" aria-labelledby="prove-title">
      <div class="band__bg" aria-hidden="true">
        <img sfParallax="0.14" [src]="site + '/safety-manager.webp'" alt="" loading="lazy" />
      </div>
      <div class="site-wrap split split--reverse">
        <div class="split__text" sfReveal>
          <p class="eyebrow">Training matrix · Compliance reports</p>
          <h2 id="prove-title" class="section-title">
            Audit day, <span class="ember-text">handled.</span>
          </h2>
          <p class="section-lede">
            The right training for every position, on autopilot, and a report that proves it.
          </p>
          <ul class="points">
            @for (p of provePoints; track p.title) {
              <li>
                <strong>{{ p.title }}</strong
                ><span>{{ p.body }}</span>
              </li>
            }
          </ul>
          <a class="site-btn site-btn--ember" routerLink="/demo">See your report on a demo</a>
        </div>
        <figure class="split__media split__media--phone" sfReveal="120">
          <div class="screen screen--tall" sfTilt>
            <img
              [src]="product + '/client-report.webp'"
              alt="The Soteria Forge compliance and competency report screen with PDF and PowerPoint export"
              loading="lazy"
            />
          </div>
        </figure>
      </div>
    </section>

    <!-- On the floor -->
    <section class="band band--cream" id="mobile" aria-labelledby="mobile-title">
      <div class="site-wrap split">
        <div class="split__text" sfReveal>
          <p class="eyebrow">iPhone and iPad app · Works offline</p>
          <h2 id="mobile-title" class="section-title">No Wi-Fi on the dock? No problem.</h2>
          <p class="section-lede">
            Lessons save to the device and progress syncs when it's back online. Shared floor iPads
            sign in with your company's Tenant ID, then each worker uses a username and PIN.
          </p>
          <ul class="ticks">
            <li>Offline lessons, quizzes and activities</li>
            <li>Shared-device mode with PIN sign-in</li>
            <li>Join a live class with a code or QR</li>
            <li>Optimized for iPhone, iPad and foldables</li>
          </ul>
        </div>
        <figure class="split__media device-stack" sfReveal="120">
          <img
            class="device-stack__photo"
            sfParallax="0.06"
            [src]="site + '/ipad-dock.webp'"
            alt="Gloved hands holding an iPad with a Forge lesson on a loading dock"
            loading="lazy"
          />
          <div class="device-stack__phone">
            <img
              [src]="product + '/phone-lesson.webp'"
              alt="A Forge lesson on a phone"
              loading="lazy"
            />
          </div>
        </figure>
      </div>
    </section>

    <!-- Arcade, certificates and badges -->
    <section class="band band--dark band--glow" id="rewards" aria-labelledby="rewards-title">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">Arcade · Certificates · Badges</p>
          <h2 id="rewards-title" class="section-title">Reasons to come back tomorrow.</h2>
        </div>
        <ul class="reward-grid">
          @for (r of rewards; track r.title; let i = $index) {
            <li class="reward-card" [sfReveal]="i * 100">
              <div class="screen screen--dark">
                <sf-loop-video [src]="r.clip.src" [label]="r.clip.label" [ratio]="r.clip.ratio" />
              </div>
              <p class="eyebrow">{{ r.eyebrow }}</p>
              <h3>{{ r.title }}</h3>
              <p>{{ r.body }}</p>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Otis -->
    <section class="band band--dark band--otis" id="meet-otis" aria-labelledby="otis-title">
      <div class="site-wrap split">
        <div class="otis-stage" sfReveal>
          <div class="otis-stage__glow" aria-hidden="true"></div>
          <assurance-otis [mood]="'happy'" [size]="220" />
        </div>
        <div class="split__text" sfReveal="100">
          <p class="eyebrow eyebrow--cyan">Meet Otis · AI tutor</p>
          <h2 id="otis-title" class="section-title">
            A tutor who's read every one of your courses.
          </h2>
          <p class="section-lede">
            Inside lessons, Otis answers learners' questions from your own approved course content,
            shows where each answer came from, and says so when he isn't sure. Learners can type or
            just talk to him.
          </p>
          <div class="otis-demo" aria-label="Example conversation">
            <p class="otis-demo__q">Can I raise the forks while I'm moving?</p>
            <p class="otis-demo__a">
              Keep the forks low while you travel and only raise them once you've stopped at the
              rack. <span class="otis-demo__src">Source: your company's forklift course</span>
            </p>
          </div>
          <div class="center-ctas center-ctas--left">
            <button type="button" class="site-btn site-btn--cyan" (click)="dock.welcome()">
              <span aria-hidden="true">🔊</span> Hear Otis
            </button>
            <button type="button" class="site-btn site-btn--glass" (click)="dock.open()">
              Ask Otis now
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- Coming next: upcoming courses, sims and apps -->
    <section class="band band--dark band--glow" id="coming-next" aria-labelledby="next-title">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">In the workshop · Coming next</p>
          <h2 id="next-title" class="section-title">New sims and courses on the way.</h2>
          <p class="section-lede">
            Here’s what our team is building right now. Customers get early access as each one
            lands.
          </p>
        </div>
        <article class="next-feature" sfReveal="80">
          <div class="next-feature__img">
            <img
              [src]="feature.image"
              [attr.srcset]="feature.imageSmall + ' 640w, ' + feature.image + ' 1280w'"
              sizes="(max-width: 52rem) 100vw, 50vw"
              [alt]="feature.imageAlt"
              loading="lazy"
            />
          </div>
          <div class="next-feature__body">
            <p class="next-tag">
              <span>{{ feature.kind }}</span
              ><span class="next-status">{{ feature.status }}</span>
            </p>
            <h3>{{ feature.title }}</h3>
            <p>{{ feature.body }}</p>
            <ul class="ticks">
              @for (pt of feature.points; track pt) {
                <li>{{ pt }}</li>
              }
            </ul>
          </div>
        </article>
        <ul class="next-grid">
          @for (item of roadmap; track item.title; let i = $index) {
            <li class="next-card" [sfReveal]="i * 90">
              <div class="next-card__img">
                <img
                  [src]="item.imageSmall"
                  [attr.srcset]="item.imageSmall + ' 640w, ' + item.image + ' 1280w'"
                  sizes="(max-width: 40rem) 100vw, (max-width: 64rem) 50vw, 25vw"
                  [alt]="item.imageAlt"
                  loading="lazy"
                />
                <span class="next-status next-status--float">{{ item.status }}</span>
              </div>
              <p class="next-tag">
                <span>{{ item.kind }}</span>
              </p>
              <h3>{{ item.title }}</h3>
              <p>{{ item.body }}</p>
            </li>
          }
        </ul>
        <div class="next-games" sfReveal>
          <p><strong>New crew games for live classes:</strong></p>
          <ul>
            @for (g of games; track g) {
              <li>{{ g }}</li>
            }
          </ul>
        </div>
        <div class="center-ctas" sfReveal="120">
          <a class="site-btn site-btn--ember" routerLink="/demo">Get early access</a>
          <button type="button" class="site-btn site-btn--glass" (click)="dock.open()">
            Ask Otis what’s coming
          </button>
        </div>
      </div>
    </section>

    <!-- Security -->
    <section class="band band--cream" id="security" aria-labelledby="sec-title">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">Security</p>
          <h2 id="sec-title" class="section-title">Built to SOC 2 controls from day one.</h2>
          <p class="section-lede">
            Your training records are compliance records. We treat them that way.
          </p>
        </div>
        <ul class="sec-grid">
          @for (s of securityPoints; track s.title; let i = $index) {
            <li [sfReveal]="i * 80">
              <span class="sec-grid__icon" aria-hidden="true">
                <img src="assets/forge/logo/forge-shield.svg" alt="" />
              </span>
              <h3>{{ s.title }}</h3>
              <p>{{ s.body }}</p>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Implementation and Enablement Services -->
    <section class="band band--dark band--photo" id="services" aria-labelledby="services-title">
      <div class="band__bg" aria-hidden="true">
        <img sfParallax="0.12" [src]="site + '/manufacturing.webp'" alt="" loading="lazy" />
      </div>
      <div class="site-wrap">
        <div class="section-head" sfReveal>
          <p class="eyebrow">Implementation and Enablement Services</p>
          <h2 id="services-title" class="section-title">
            We don't just hand you software. <span class="ember-text">We make it work.</span>
          </h2>
          <p class="section-lede">
            Anyone can buy a training app. Our team comes on site, finds the gaps, builds the
            training with ADDIE, sets Forge up, teaches it in your classroom and proves the results.
            The industry calls it tech-enabled services: software plus the people who make it stick.
          </p>
          <p class="svc-trust"><span aria-hidden="true">✓</span>{{ servicesTrust }}</p>
        </div>
        <ol class="svc-steps">
          @for (s of serviceSteps; track s.phase; let i = $index) {
            <li class="svc-step" [sfReveal]="i * 80">
              <span class="svc-step__letter" aria-hidden="true">{{ s.letter }}</span>
              <p class="svc-step__phase">{{ s.phase }}</p>
              <h3>{{ s.title }}</h3>
              <p>{{ s.body }}</p>
            </li>
          }
        </ol>
        <ul class="svc-packs">
          @for (p of servicePackages; track p.name; let i = $index) {
            <li class="svc-pack" [sfReveal]="i * 90">
              <h3>{{ p.name }}</h3>
              <p class="svc-pack__who">{{ p.who }}</p>
              <ul class="ticks">
                @for (pt of p.points; track pt) {
                  <li>{{ pt }}</li>
                }
              </ul>
            </li>
          }
        </ul>
        <div class="center-ctas" sfReveal="150">
          <a class="site-btn site-btn--ember" routerLink="/demo">Book a discovery call</a>
          <button type="button" class="site-btn site-btn--glass" (click)="dock.open()">
            Ask Otis a question
          </button>
        </div>
      </div>
    </section>

    <!-- Make the case to management -->
    <section class="band band--cream" id="make-the-case" aria-labelledby="case-title">
      <div class="site-wrap case-band" sfReveal>
        <div>
          <p class="eyebrow">For your next budget meeting</p>
          <h2 id="case-title" class="section-title">Making the case to your management?</h2>
          <p class="section-lede">
            Take these to the meeting. The business case has a worksheet for your own numbers.
          </p>
        </div>
        <ul class="case-links">
          @for (d of caseDownloads; track d.href) {
            <li>
              <a class="case-link" [href]="d.href" download>
                <span class="case-link__icon" aria-hidden="true">PDF</span>
                <span>
                  <strong>{{ d.label }}</strong>
                  <small>{{ d.detail }}</small>
                </span>
              </a>
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Buyer FAQ (also FAQPage JSON-LD and /llms.txt) -->
    <section class="band band--white" id="faq" aria-labelledby="faq-title">
      <div class="site-wrap">
        <div class="section-head section-head--center" sfReveal>
          <p class="eyebrow">Safety training LMS · FAQ</p>
          <h2 id="faq-title" class="section-title">Questions buyers ask us.</h2>
        </div>
        <div class="faq" sfReveal>
          @for (item of lmsFaq; track item.q) {
            <details class="faq__item">
              <summary>
                <h3>{{ item.q }}</h3>
              </summary>
              <p>{{ item.a }}</p>
            </details>
          }
        </div>
      </div>
    </section>

    <!-- Three ways to see it -->
    <section class="band band--ember" aria-labelledby="ways-title">
      <div class="site-wrap">
        <h2 id="ways-title" class="section-title section-title--center" sfReveal>
          Three ways to see it
        </h2>
        <ul class="ways">
          @for (w of demoLinks; track w.title; let i = $index) {
            <li class="ways__card" [sfReveal]="i * 90">
              <h3>{{ w.title }}</h3>
              <p>{{ w.body }}</p>
              @if (w.href === '#otis') {
                <button type="button" class="site-btn site-btn--dark" (click)="dock.welcome()">
                  {{ w.cta }}
                </button>
              } @else if (w.href.startsWith('/#')) {
                <a class="site-btn site-btn--dark" routerLink="/" [fragment]="w.href.slice(2)">{{
                  w.cta
                }}</a>
              } @else {
                <a class="site-btn site-btn--dark" [routerLink]="w.href">{{ w.cta }}</a>
              }
            </li>
          }
        </ul>
      </div>
    </section>

    <!-- Demo form -->
    <section class="band band--dark band--photo" id="book" aria-labelledby="book-title">
      <div class="band__bg" aria-hidden="true">
        <img sfParallax="0.12" [src]="site + '/crew-huddle.webp'" alt="" loading="lazy" />
      </div>
      <div class="site-wrap demo-split">
        <div class="demo-split__pitch" sfReveal>
          <p class="eyebrow">Book a demo · Free 90-day trial</p>
          <h2 id="book-title" class="section-title">Ready when your crew is.</h2>
          <ol class="steps">
            <li>
              <strong>30-minute live demo.</strong> On your training, your equipment, your crew.
            </li>
            <li>
              <strong>Your free 90-day trial.</strong> Full access for your team, with setup help.
            </li>
            <li>
              <strong>First course live.</strong> Import what you have or start from our library.
            </li>
          </ol>
          <p class="demo-split__student">
            Already training with Forge? <a routerLink="/login">Student login →</a>
          </p>
        </div>
        <div class="demo-split__card" sfReveal="120">
          <h3 class="demo-split__card-title">Request your demo</h3>
          <sf-demo-form />
        </div>
      </div>
    </section>
  `,
})
export class LandingComponent {
  protected readonly dock = inject(OtisDock);
  protected readonly site = SITE;
  protected readonly product = PRODUCT;
  protected readonly industries = INDUSTRIES;
  protected readonly build = BUILD_FEATURES;
  protected readonly immersiveCards = IMMERSIVE_CARDS;
  protected readonly immersiveSteps = IMMERSIVE_STEPS;
  protected readonly provePoints = PROVE_POINTS;
  protected readonly securityPoints = SECURITY_POINTS;
  protected readonly mfg = MANUFACTURING;
  protected readonly fire = FIRE_TRAINER;
  protected readonly libraryIntro = LIBRARY_INTRO;
  protected readonly coursesNow = CATALOG_COURSES.filter((c) => c.status === 'available');
  protected readonly coursesSoon = CATALOG_COURSES.filter((c) => c.status === 'coming-soon');
  protected readonly statusLabel = STATUS_LABEL;
  protected readonly seeing = LEARN_BY_SEEING;
  protected readonly hazcom = HAZCOM_SPOTLIGHT;
  protected readonly rewards = REWARDS;
  protected readonly caseDownloads = CASE_DOWNLOADS;
  protected readonly lmsSummary = LMS_SUMMARY;
  protected readonly lmsPoints = LMS_POINTS;
  protected readonly lmsCompare = LMS_COMPARE;
  protected readonly lmsFaq = LMS_FAQ;
  protected readonly feature = ROADMAP_FEATURE;
  protected readonly roadmap = ROADMAP_ITEMS;
  protected readonly games = ROADMAP_GAMES;
  protected readonly demoLinks = DEMO_LINKS;
  protected readonly serviceSteps = SERVICE_STEPS;
  protected readonly servicePackages = SERVICE_PACKAGES;
  protected readonly servicesTrust = SERVICES_TRUST;

  constructor() {
    const seo = inject(SeoService);
    const o = seo.origin;
    const abs = (path: string) => `${o}/${path.replace(/^\//, '')}`;
    seo.setSeo({
      title: 'Safety Training LMS with OSHA Courses and 3D Simulators | Soteria Forge',
      description:
        'Safety training LMS for warehouses, plants and construction: OSHA-aligned courses, 3D forklift and fire simulators, an offline app and audit-ready reports.',
      path: '/',
      type: 'website',
      imageAlt: 'Soteria Forge safety training LMS: a crew training in a warehouse',
      jsonLd: {
        '@context': 'https://schema.org',
        '@graph': [
          {
            '@type': 'WebPage',
            '@id': `${o}/#webpage`,
            url: `${o}/`,
            name: 'Soteria Forge: the safety training LMS',
            description: LMS_SUMMARY,
            isPartOf: { '@id': `${o}/#website` },
            about: { '@id': `${o}/#product` },
            primaryImageOfPage: { '@id': `${o}/#shot-forklift-sim` },
            dateModified: SEO_UPDATED,
            inLanguage: 'en-US',
          },
          {
            '@type': 'SoftwareApplication',
            '@id': `${o}/#product`,
            name: 'Soteria Forge',
            alternateName: ['Soteria Forge LMS', 'Soteria Forge safety training LMS'],
            applicationCategory: 'EducationalApplication',
            applicationSubCategory: 'Safety training LMS',
            operatingSystem: 'Web, iOS, iPadOS, macOS',
            url: `${o}/`,
            image: abs('assets/site/og-image.jpg'),
            screenshot: SCREENSHOTS.map((s) => ({
              '@type': 'ImageObject',
              '@id': `${o}/#shot-${s.id}`,
              contentUrl: abs(s.path),
              url: abs(s.path),
              caption: s.caption,
              representativeOfPage: s.id === 'forklift-sim',
            })),
            description: LMS_SUMMARY,
            keywords:
              'safety training LMS, OSHA training LMS, safety learning management system, compliance training LMS, forklift training software, manufacturing safety training, workplace safety training software',
            audience: {
              '@type': 'BusinessAudience',
              audienceType:
                'Safety managers, EHS teams and training managers at warehouses, manufacturing plants, forklift fleets and construction companies',
            },
            featureList: [
              'Safety course library: Forge Manufacturing (14 OSHA-aligned lessons), forklift, Hazard Communication, Hospitality Safety and fire extinguisher training',
              'Photo-first activities, picture questions and a Listen (read-aloud) button for learners who struggle to read',
              '3D forklift simulator and fire extinguisher trainer in the browser',
              'Course builder with narrated slides, video, quizzes and drag-and-drop activities',
              'SCORM and cmi5 import; xAPI statements to your own LRS',
              'Training matrix by position with automatic enrollment and due-date reminders',
              'Compliance and competency reports as PDF or PowerPoint',
              'Certificates with a public QR check and 90/60/30-day expiry reminders',
              'Forge Immersive live classes on the training-room TV, and Zoom live classes',
              'Offline iPhone and iPad app with shared-device PIN sign-in',
              'Otis AI tutor that answers from your own approved courses',
              'Forge Arcade and 22 signed badges',
              'Built to SOC 2 controls: MFA, audit log, row-level tenant isolation, encryption',
            ],
            publisher: { '@id': `${o}/#organization` },
          },
          {
            '@type': 'Course',
            '@id': `${o}/#course-forge-manufacturing`,
            name: 'Forge Manufacturing',
            description:
              'Fourteen narrated manufacturing safety lessons aligned with, and going beyond, the OSHA 10 General Industry topics, with 52 hands-on activities and a 50-question final exam. Not an OSHA Outreach course; no DOL card.',
            provider: { '@id': `${o}/#organization` },
            inLanguage: 'en-US',
            teaches: [
              'Lockout/tagout (29 CFR 1910.147)',
              'Machine guarding (29 CFR 1910.212)',
              'Hazard communication (29 CFR 1910.1200)',
              'Powered industrial trucks (29 CFR 1910.178)',
              'Personal protective equipment (29 CFR 1910.132)',
              'Exit routes and fire prevention (29 CFR 1910.36-39)',
            ],
            image: abs('assets/site/features/mfg-slides.webp'),
          },
          {
            '@type': 'Course',
            '@id': `${o}/#course-hazcom`,
            name: 'Hazard Communication: Your Right to Know',
            description:
              'Ten lessons on labels, pictograms, safety data sheets, exposure, PPE, storage and spills, with 3D storeroom, glove and eyewash games and a supervisor floor check. Covers the training topics in 29 CFR 1910.1200(h); a California add-on covers the topics in 8 CCR 5194.',
            provider: { '@id': `${o}/#organization` },
            inLanguage: 'en-US',
            teaches: [
              'Hazard communication (29 CFR 1910.1200)',
              'GHS labels and pictograms',
              'Safety data sheets',
            ],
            image: abs('assets/site/learn/hz-slides.webp'),
          },
          {
            '@type': 'Course',
            '@id': `${o}/#course-hospitality`,
            name: 'Hospitality Safety: Front to Back of House',
            description:
              'Safety training for hotels, casinos, restaurants and venues: slips and trips, cleaning chemicals, needles and blood, alarms and exits, heat, threats and lifting, with housekeeping, kitchen and Nevada add-ons.',
            provider: { '@id': `${o}/#organization` },
            inLanguage: 'en-US',
            image: abs('assets/site/courses/hospitality.webp'),
          },
          {
            '@type': 'FAQPage',
            '@id': `${o}/#faq`,
            mainEntity: LMS_FAQ.map((f) => ({
              '@type': 'Question',
              name: f.q,
              acceptedAnswer: { '@type': 'Answer', text: f.a },
            })),
          },
          {
            '@type': 'VideoObject',
            name: 'Soteria Forge product tour',
            description:
              'A tour of the Soteria Forge safety training LMS: courses, the forklift simulator, Forge Immersive live classes and compliance reports.',
            thumbnailUrl: abs('assets/site/explainer-poster.jpg'),
            contentUrl: abs('assets/site/soteria-forge-explainer.mp4'),
            uploadDate: '2026-12-09',
            duration: 'PT3M45S',
            publisher: { '@id': `${o}/#organization` },
          },
          ...SCREEN_LOOPS.map((v) => ({
            '@type': 'VideoObject',
            name: v.name,
            description: v.description,
            thumbnailUrl: abs(`${v.path}.webp`),
            contentUrl: abs(`${v.path}.mp4`),
            uploadDate: v.uploadDate ?? '2026-12-12',
            duration: v.duration,
            publisher: { '@id': `${o}/#organization` },
          })),
        ],
      },
    });
  }
}
