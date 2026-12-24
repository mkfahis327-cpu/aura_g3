export function normalizeVoiceCommand(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9 ]/g, " ")
    .replace(/\\s+/g, " ")
    .trim();
}

export function matchVoiceCommand(transcript, commands = {}) {
  const spoken = normalizeVoiceCommand(transcript);
  if (!spoken) return "";

  for (const key of ["read_aloud", "sleep", "stop"]) {
    const configured = normalizeVoiceCommand(commands[key]);
    const aliases = key === "read_aloud"
      ? [
          configured,
          "jarvis read aloud",
          "jarvis read out loud",
          "jarvis read a loud",
          "jarvis read allowed",
          "jarvis red aloud",
          "jarvis red allowed",
          "read aloud",
          "read out loud",
          "read a loud",
          "read allowed",
          "red aloud",
          "red allowed",
        ]
      : [configured];

    if (aliases.some(phrase => phrase && (spoken === phrase || spoken.endsWith(" " + phrase)))) {
      return key;
    }
  }

  return "";
}
