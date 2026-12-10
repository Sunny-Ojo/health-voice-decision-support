/**
 * Browser Web Speech API Adapter (Adapter Pattern + SRP).
 *
 * Encapsulates vendor-prefixed SpeechRecognition and SpeechSynthesis behind
 * a clean TypeScript interface so React components stay browser-agnostic.
 */

interface BrowserSpeechRecognitionEvent {
  results: {
    length: number;
    [index: number]: {
      isFinal: boolean;
      [altIndex: number]: { transcript: string };
    };
  };
}

interface BrowserSpeechRecognitionErrorEvent {
  error: string;
}

interface BrowserSpeechRecognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: BrowserSpeechRecognitionEvent) => void) | null;
  onerror: ((event: BrowserSpeechRecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => BrowserSpeechRecognition;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

export function isSpeechRecognitionSupported(): boolean {
  return getSpeechRecognitionCtor() !== null;
}

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export interface ListenCallbacks {
  onTranscript: (text: string, isFinal: boolean) => void;
  onError: (message: string) => void;
  onEnd: () => void;
}

export function startBrowserListening(callbacks: ListenCallbacks): () => void {
  const Ctor = getSpeechRecognitionCtor();
  if (!Ctor) {
    callbacks.onError("Browser Speech Recognition is not supported in this browser.");
    callbacks.onEnd();
    return () => undefined;
  }

  let stoppedByUser = false;
  let fatalError = false;
  let priorSessionsTranscript = "";
  let currentSessionFinal = "";

  const recognition = new Ctor();
  recognition.lang = "en-US";
  recognition.continuous = true;
  recognition.interimResults = true;

  recognition.onresult = (event) => {
    let sessionFinal = "";
    let sessionInterim = "";
    for (let i = 0; i < event.results.length; i += 1) {
      const result = event.results[i];
      if (result.isFinal) {
        sessionFinal += `${result[0].transcript.trim()} `;
      } else {
        sessionInterim += result[0].transcript;
      }
    }
    currentSessionFinal = sessionFinal.trim();
    const combined = `${priorSessionsTranscript} ${currentSessionFinal} ${sessionInterim}`
      .replace(/\s+/g, " ")
      .trim();
    callbacks.onTranscript(combined, sessionInterim.trim().length === 0);
  };

  recognition.onerror = (event) => {
    // Ignore transient 'no-speech' pauses so listening continues until user stops
    if (event.error === "no-speech") {
      return;
    }
    if (
      event.error === "not-allowed" ||
      event.error === "service-not-allowed" ||
      event.error === "audio-capture"
    ) {
      fatalError = true;
      callbacks.onError(`Voice capture error: ${event.error}`);
    }
  };

  recognition.onend = () => {
    if (currentSessionFinal) {
      priorSessionsTranscript = `${priorSessionsTranscript} ${currentSessionFinal}`
        .replace(/\s+/g, " ")
        .trim();
      currentSessionFinal = "";
    }
    if (!stoppedByUser && !fatalError) {
      // Seamlessly continue listening until user clicks Stop Listening
      try {
        recognition.start();
        return;
      } catch {
        // Fall through if browser rejects restart
      }
    }
    callbacks.onEnd();
  };

  recognition.start();
  return () => {
    stoppedByUser = true;
    try {
      recognition.stop();
    } catch {
      // recognition may already be stopped
    }
  };
}

export function speakWithBrowser(text: string, onEnd?: () => void): boolean {
  if (!isSpeechSynthesisSupported()) return false;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 0.98;
  utterance.onend = () => onEnd?.();
  utterance.onerror = () => onEnd?.();
  window.speechSynthesis.speak(utterance);
  return true;
}

export function stopBrowserSpeech(): void {
  if (isSpeechSynthesisSupported()) {
    window.speechSynthesis.cancel();
  }
}
