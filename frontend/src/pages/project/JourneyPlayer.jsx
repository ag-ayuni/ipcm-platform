/**
 * Journey video, played inside the Guided journeys page (6.25).
 *
 * The recorded videos (/journeys/<name>.mp4 with chapters, captions and a JSON index — see tools/journey-videos) play in
 * the page itself with IPCM's own controls: play / pause, 10 s back / forward, a seek bar with chapter marks, speed
 * 0.75× · 1× · 1.5× · 2× (remembered), captions and full screen; the chapter list sits beside the picture and the page
 * highlights the step being shown. Light: nothing but the poster and the small index load until Play; the video then
 * streams. Keys while the player has the focus: Space / K play-pause, ← → 5 s, N / P chapter, C captions, F full screen.
 */
import { Captions, Maximize, Minimize, Pause, Play, RotateCcw, RotateCw, SkipBack, SkipForward } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { APP_VERSION } from "../../utils";
import { VIDEOS, clock } from "./journeyVideos";
import "./JourneyPlayer.css";

export const SPEEDS = [0.75, 1, 1.5, 2];
const SPEED_KEY = "ipcm.journey.speed";
const savedSpeed = () => { try { const v = Number(localStorage.getItem(SPEED_KEY)); return SPEEDS.includes(v) ? v : 1; } catch { return 1; } };

/**
 * kind: "people" | "constraint" | "no-issue".
 * cmd: { chapter, play, n } — a request from the page (e.g. "Play from here"); n changes for every new request.
 * onChapter(index | null): the chapter being played, so the page can mark its step.
 */
export default function JourneyPlayer({ kind, cmd, onChapter }) {
  const v = VIDEOS[kind];
  const base = `/journeys/${v.file}`;
  const video = useRef(null), box = useRef(null);
  const [meta, setMeta] = useState(null);
  const [failed, setFailed] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [started, setStarted] = useState(false);
  const [t, setT] = useState(0);
  const [dur, setDur] = useState(0);
  const [cur, setCur] = useState(0);
  const [speed, setSpeedState] = useState(savedSpeed);
  const [cc, setCc] = useState(true);
  const [full, setFull] = useState(false);
  const [noPlay, setNoPlay] = useState(false);
  const chapters = meta?.chapters || [];
  const total = dur || meta?.duration || 0;

  useEffect(() => {                                            // the small index: length and chapters
    let live = true;
    setMeta(null); setFailed(false); setPlaying(false); setStarted(false); setT(0); setDur(0); setCur(0); setNoPlay(false);
    fetch(`${base}.json`, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : Promise.reject())).then((m) => live && setMeta(m)).catch(() => live && setFailed(true));
    return () => { live = false; };
  }, [base]);

  const chapterAt = useCallback((time) => { let k = 0; chapters.forEach((c, i) => { if (time >= c.start - 0.1) k = i; }); return k; }, [chapters]);
  const go = useCallback((i, play = true) => {
    const el = video.current;
    if (!el || !chapters.length) return;
    const k = Math.max(0, Math.min(chapters.length - 1, i));
    el.currentTime = chapters[k].start + 0.05;
    setT(el.currentTime); setCur(k); setStarted(true);
    if (play) el.play().catch(() => {});
  }, [chapters]);
  const toggle = () => { const el = video.current; if (!el) return; setStarted(true); if (el.paused) el.play().catch(() => {}); else el.pause(); };
  const seek = (s) => { const el = video.current; if (!el) return; el.currentTime = Math.max(0, Math.min(total || 0, s)); setT(el.currentTime); setStarted(true); };
  const setSpeed = (s) => { setSpeedState(s); try { localStorage.setItem(SPEED_KEY, String(s)); } catch { /* not remembered */ } };
  useEffect(() => { if (video.current) video.current.playbackRate = speed; }, [speed, meta]);
  useEffect(() => {                                            // captions on / off
    const tr = video.current?.textTracks;
    if (tr) for (const x of tr) if (x.kind === "captions") x.mode = cc ? "showing" : "hidden";
  }, [cc, meta, started]);
  useEffect(() => { if (cmd && meta) go(cmd.chapter || 0, cmd.play !== false); }, [cmd, meta, go]);   // a request from the page (new n each time)
  const report = useRef(onChapter);
  report.current = onChapter;
  useEffect(() => { report.current?.(started ? cur : null); }, [cur, started]);      // the page marks the step being shown
  useEffect(() => () => report.current?.(null), []);
  useEffect(() => {
    const f = () => setFull(document.fullscreenElement === box.current);
    const hide = () => document.hidden && video.current?.pause();
    document.addEventListener("fullscreenchange", f);
    document.addEventListener("visibilitychange", hide);
    return () => { document.removeEventListener("fullscreenchange", f); document.removeEventListener("visibilitychange", hide); };
  }, []);
  const fullscreen = () => (document.fullscreenElement ? document.exitFullscreen?.() : box.current?.requestFullscreen?.())?.catch?.(() => {});

  const onTime = () => {
    const el = video.current; if (!el) return;
    setT(el.currentTime);
    const k = chapterAt(el.currentTime);
    if (k !== cur) setCur(k);
  };
  const onKey = (e) => {
    if (e.target.closest("select,input[type=text],textarea") || e.altKey || e.ctrlKey || e.metaKey) return;
    const k = e.key;
    if (k === " " && e.target.tagName === "BUTTON") return;
    if (k === " " || k === "k" || k === "K") { e.preventDefault(); toggle(); }
    else if (k === "ArrowRight" && e.target.type !== "range") { e.preventDefault(); seek(t + 5); }
    else if (k === "ArrowLeft" && e.target.type !== "range") { e.preventDefault(); seek(t - 5); }
    else if (k === "n" || k === "N") go(cur + 1);
    else if (k === "p" || k === "P") go(t - (chapters[cur]?.start || 0) > 2 ? cur : cur - 1);
    else if (k === "c" || k === "C") setCc((x) => !x);
    else if (k === "f" || k === "F") fullscreen();
  };

  if (failed) return <div className="jvp jvp-missing"><b>The journey video is not available on this server.</b> Record it with <code>tools/journey-videos</code> (see its README).</div>;
  const ch = chapters[cur];
  return (
    <section className={`jvp ${full ? "full" : ""}`} ref={box} tabIndex={-1} onKeyDown={onKey} aria-label={`Journey video: ${v.title}`}>
      <div className="jvp-main">
        <div className="jvp-stage">
          <video ref={video} className="jvp-video" playsInline preload="none" poster={`${base}.jpg?v=${APP_VERSION}`} src={`${base}.mp4?v=${APP_VERSION}`}
            onError={() => setNoPlay(true)}
            onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} onTimeUpdate={onTime}
            onLoadedMetadata={(e) => { setDur(e.currentTarget.duration || 0); e.currentTarget.playbackRate = speed; }} onClick={toggle}>
            <track kind="captions" srcLang="en" label="English" src={`${base}.captions.vtt?v=${APP_VERSION}`} default />
            <track kind="chapters" srcLang="en" src={`${base}.chapters.vtt?v=${APP_VERSION}`} />
          </video>
          {noPlay && <div className="jvp-nop" role="alert"><b>This video could not be played here.</b> It needs a current version of Microsoft Edge, Chrome or Firefox. The steps below show the same journey.</div>}
          {!playing && !noPlay && <button className={`jvp-big ${started ? "small" : ""}`} onClick={toggle} aria-label={started ? "Play" : `Play the video: ${v.title}`}>
            <Play size={started ? 26 : 34} />{!started && meta && <span>{clock(meta.duration)} · {chapters.length} chapters</span>}</button>}
          {ch && started && <span className="jvp-chip">Chapter {ch.n} · {ch.title}<em>{ch.who}</em></span>}
        </div>
        {chapters.length > 0 && <aside className="jvp-list" aria-label="Chapters">
          <header>Chapters</header>
          {chapters.map((c, k) => <button key={c.n} className={started && k === cur ? "on" : ""} onClick={() => go(k)} aria-current={started && k === cur ? "step" : undefined}>
            <span className="jvp-n">{c.n}</span><span className="min-w-0"><b>{c.title}</b><em>{clock(c.start)} · {c.who}</em></span></button>)}
        </aside>}
      </div>

      <div className="jvp-bar">
        <div className="jvp-seek">
          <input type="range" min={0} max={Math.max(1, total)} step={0.1} value={Math.min(t, total || 0)} onChange={(e) => seek(Number(e.target.value))}
            aria-label="Seek" aria-valuetext={`${clock(t)} of ${clock(total)}${ch ? ` — chapter ${ch.n}: ${ch.title}` : ""}`}
            style={{ "--p": `${total ? (t / total) * 100 : 0}%` }} />
          {total > 0 && chapters.slice(1).map((c) => <span key={c.n} className="jvp-mark" style={{ left: `${(c.start / total) * 100}%` }} title={`${c.n}. ${c.title}`} />)}
        </div>
        <div className="jvp-ctrl">
          <button className="jvp-btn play" onClick={toggle} title={playing ? "Pause (Space)" : "Play (Space)"} aria-label={playing ? "Pause" : "Play"}>{playing ? <Pause size={20} /> : <Play size={20} />}</button>
          <button className="jvp-btn" onClick={() => go(t - (chapters[cur]?.start || 0) > 2 ? cur : cur - 1)} disabled={!chapters.length} title="Previous chapter (P)" aria-label="Previous chapter"><SkipBack size={17} /></button>
          <button className="jvp-btn" onClick={() => seek(t - 10)} title="Back 10 seconds" aria-label="Back 10 seconds"><RotateCcw size={17} /></button>
          <button className="jvp-btn" onClick={() => seek(t + 10)} title="Forward 10 seconds" aria-label="Forward 10 seconds"><RotateCw size={17} /></button>
          <button className="jvp-btn" onClick={() => go(cur + 1)} disabled={!chapters.length || cur >= chapters.length - 1} title="Next chapter (N)" aria-label="Next chapter"><SkipForward size={17} /></button>
          <span className="jvp-time">{clock(t)} / {clock(total)}</span>
          <span className="jvp-chname">{ch && started ? <><b>{ch.n}. {ch.title}</b> · {ch.who}</> : v.title}</span>
          <div className="jvp-speed" role="radiogroup" aria-label="Playback speed">
            <span>Speed</span>
            {SPEEDS.map((s) => <button key={s} role="radio" aria-checked={speed === s} className={speed === s ? "on" : ""} onClick={() => setSpeed(s)}>{s}×</button>)}
          </div>
          <button className={`jvp-btn ${cc ? "on" : ""}`} onClick={() => setCc((x) => !x)} title="Captions (C)" aria-label="Captions" aria-pressed={cc}><Captions size={18} /></button>
          <button className="jvp-btn" onClick={fullscreen} title="Full screen (F)" aria-label="Full screen">{full ? <Minimize size={17} /> : <Maximize size={17} />}</button>
        </div>
      </div>
    </section>
  );
}
