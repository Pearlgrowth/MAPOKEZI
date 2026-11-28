// Chime + spoken call for the waiting-room board, in English then Kiswahili.
// Uses only what the PC has: Web Audio for the chime (no sound file) and the installed speech voices.
// If there is no Kiswahili voice, only English is spoken; if there is no speech at all, just the chime.
// Browsers block sound until someone clicks, so the board calls unlockAudio() from its Start button.

let ctx: AudioContext | null = null;

export function unlockAudio() {
  try {
    ctx ??= new AudioContext();
    void ctx.resume();
  } catch { /* no audio on this PC: the board still works silently */ }
  window.speechSynthesis?.getVoices(); // voices load lazily in some browsers
}

export function chime() {
  if (!ctx) return;
  const now = ctx.currentTime;
  [880, 660].forEach((freq, i) => {
    const osc = ctx!.createOscillator();
    const gain = ctx!.createGain();
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.0001, now + i * 0.35);
    gain.gain.exponentialRampToValueAtTime(0.3, now + i * 0.35 + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.35 + 0.6);
    osc.connect(gain).connect(ctx!.destination);
    osc.start(now + i * 0.35);
    osc.stop(now + i * 0.35 + 0.65);
  });
}

/** "D007" -> "D 0 0 7" so voices read it character by character. */
const spell = (code: string) => code.split("").join(" ");
/** "Room 3" -> "chumba namba 3" for the Kiswahili announcement. */
const swCounter = (counter: string) => counter.replace(/^room\s*(\d+)$/i, "chumba namba $1");

function say(text: string, lang: string, voice?: SpeechSynthesisVoice) {
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang;
  u.rate = 0.9;
  if (voice) { try { u.voice = voice; } catch { /* keep the default voice */ } }
  window.speechSynthesis.speak(u);
}

export function announce(code: string, counter: string) {
  chime();
  const synth = window.speechSynthesis;
  if (!synth) return;
  const voices = synth.getVoices();
  const en = voices.find((v) => v.lang.toLowerCase().startsWith("en"));
  const sw = voices.find((v) => v.lang.toLowerCase().startsWith("sw"));
  setTimeout(() => {
    say(`Ticket ${spell(code)}, ${counter}`, "en-KE", en);
    if (sw) say(`Tiketi ${spell(code)}, ${swCounter(counter)}`, "sw-KE", sw);
  }, 800); // let the chime finish first
}
