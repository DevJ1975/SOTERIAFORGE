using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Sound for every Forge game: one-shot effects by cue name, and music in three
    /// intensity layers (calm, build, intense) that crossfade as a run heats up.
    ///
    /// Clips load from Resources/ForgeAudio (ElevenLabs, see docs/forge-games-rules.md),
    /// so a scene needs nothing wired: add this component, or let
    /// <see cref="Instance"/> create one.
    /// </summary>
    public sealed class ForgeGameAudio : MonoBehaviour
    {
        /// <summary>Cue names, matching the files in Resources/ForgeAudio/Sfx.</summary>
        public static class Cue
        {
            public const string Tap = "ui-tap", Whoosh = "ui-whoosh";
            public const string Correct = "correct", Wrong = "wrong", Critical = "critical";
            public const string TagPlace = "tag-place", TagOut = "tag-out";
            public const string ItemDrop = "item-drop", ItemFall = "item-fall";
            public const string Patch = "switch-patch", CallRing = "call-ring", CallDrop = "call-drop";
            public const string Stop = "stop-slam", Hats = "hat-coin";
            public const string Lock = "lock-click", Valve = "valve-turn", Bleed = "pressure-bleed";
            public const string WaveStart = "wave-start", Win = "win-sting", Fail = "fail-sting";
            public const string Tick = "countdown-tick";
        }

        private static ForgeGameAudio _instance;

        public static ForgeGameAudio Instance
        {
            get
            {
                if (_instance == null)
                {
                    _instance = FindAnyObjectByType<ForgeGameAudio>();
                    if (_instance == null) _instance = new GameObject("Forge Game Audio").AddComponent<ForgeGameAudio>();
                }
                return _instance;
            }
        }

        [Range(0f, 1f)] public float EffectsVolume = 0.9f;
        [Range(0f, 1f)] public float MusicVolume = 0.45f;
        [Tooltip("Seconds to crossfade between music layers.")]
        public float Crossfade = 1.5f;

        private static readonly string[] Layers = { "music-1-calm", "music-2-build", "music-3-intense" };
        private readonly Dictionary<string, AudioClip> _clips = new Dictionary<string, AudioClip>();
        private readonly AudioSource[] _music = new AudioSource[3];
        private AudioSource _effects, _loop, _voice;
        private int _intensity = -1;
        private Coroutine _fade;
        private bool _fadeRunning;

        private void Awake()
        {
            if (_instance != null && _instance != this) { Destroy(gameObject); return; }
            _instance = this;
            DontDestroyOnLoad(gameObject);
            _effects = gameObject.AddComponent<AudioSource>();
            _effects.playOnAwake = false;
            _voice = gameObject.AddComponent<AudioSource>();
            _voice.playOnAwake = false;
            _loop = gameObject.AddComponent<AudioSource>();
            _loop.loop = true;
            _loop.playOnAwake = false;
            for (var i = 0; i < 3; i++)
            {
                var source = gameObject.AddComponent<AudioSource>();
                source.clip = Resources.Load<AudioClip>("ForgeAudio/Music/" + Layers[i]);
                source.loop = true;
                source.volume = 0f;
                source.playOnAwake = false;
                _music[i] = source;
            }
        }

        private AudioClip Clip(string cue)
        {
            if (!_clips.TryGetValue(cue, out var clip))
            {
                clip = Resources.Load<AudioClip>("ForgeAudio/Sfx/" + cue);
                if (clip == null) Debug.LogWarning($"[Forge] no sound for cue {cue}");
                _clips[cue] = clip;
            }
            return clip;
        }

        /// <summary>Play a one-shot effect. Pitch varies a little so repeats don't grate.</summary>
        public void Play(string cue, float volume = 1f, bool vary = true)
        {
            var clip = Clip(cue);
            if (clip == null) return;
            _effects.pitch = vary ? Random.Range(0.95f, 1.05f) : 1f;
            _effects.PlayOneShot(clip, volume * EffectsVolume);
        }

        /// <summary>
        /// Coach Ray says a line from Resources/ForgeAudio/Ray (for example
        /// "ray-store-intro"). A new line cuts off the one before, so Ray never talks
        /// over himself, and the music dips under him while he speaks.
        ///
        /// A line with a folder in it ("RolePlay/fw-edge-foreman") loads from that folder
        /// under Resources/ForgeAudio instead: the role-play cast speak through the same
        /// voice channel as Ray, so two people never talk over each other either.
        /// </summary>
        public void Voice(string line, float volume = 1f)
        {
            if (string.IsNullOrEmpty(line)) return;
            var path = line.Contains("/") ? "ForgeAudio/" + line : "ForgeAudio/Ray/" + line;
            var clip = Resources.Load<AudioClip>(path);
            if (clip == null) { Debug.LogWarning($"[Forge] no voice line {line}"); return; }
            _voice.Stop();
            _voice.clip = clip;
            _voice.volume = volume;
            _voice.Play();
        }

        /// <summary>Seconds left in the line being spoken (0 when quiet), so a screen
        /// can wait for one speaker to finish before the next one starts.</summary>
        public float VoiceLeft => _voice != null && _voice.isPlaying && _voice.clip != null ? Mathf.Max(0f, _voice.clip.length - _voice.time) : 0f;

        /// <summary>True while Ray is talking.</summary>
        public bool Speaking => _voice != null && _voice.isPlaying;

        private void Update()
        {
            // Duck the music to a third while Ray speaks, back up when he's done.
            if (_intensity < 0 || _fadeRunning) return;
            var target = (Speaking ? MusicVolume / 3f : MusicVolume);
            var source = _music[_intensity];
            source.volume = Mathf.MoveTowards(source.volume, target, Time.unscaledDeltaTime * MusicVolume * 2f);
        }

        /// <summary>Start or stop a looping bed (the conveyor's rumble).</summary>
        public void Loop(string cue, float volume = 0.5f)
        {
            if (cue == null) { _loop.Stop(); return; }
            _loop.clip = Clip(cue);
            _loop.volume = volume * EffectsVolume;
            if (_loop.clip != null) _loop.Play();
        }

        /// <summary>0 calm, 1 build, 2 intense. All three layers play in sync; only the
        /// audible one changes, so a switch never restarts the beat.</summary>
        public void SetIntensity(int level)
        {
            level = Mathf.Clamp(level, 0, 2);
            if (level == _intensity) return;
            if (_intensity < 0)
            {
                var start = AudioSettings.dspTime + 0.1;
                foreach (var source in _music) if (source.clip != null) source.PlayScheduled(start);
            }
            _intensity = level;
            if (_fade != null) StopCoroutine(_fade);
            _fadeRunning = false;
            _fade = StartCoroutine(FadeTo(level));
        }

        public void StopMusic()
        {
            if (_fade != null) StopCoroutine(_fade);
            _fadeRunning = false;
            foreach (var source in _music) source.Stop();
            _intensity = -1;
        }

        private IEnumerator FadeTo(int level)
        {
            var from = new float[3];
            for (var i = 0; i < 3; i++) from[i] = _music[i].volume;
            _fadeRunning = true;
            for (var t = 0f; t < Crossfade; t += Time.unscaledDeltaTime)
            {
                var k = t / Crossfade;
                for (var i = 0; i < 3; i++)
                    _music[i].volume = Mathf.Lerp(from[i], i == level ? MusicVolume : 0f, k);
                yield return null;
            }
            for (var i = 0; i < 3; i++) _music[i].volume = i == level ? MusicVolume : 0f;
            _fadeRunning = false;
        }
    }
}
