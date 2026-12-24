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

  for (const key of ["stop_read", "read_aloud", "sleep", "stop"]) {
    const configured = normalizeVoiceCommand(commands[key]);
    const aliases = key === "read_aloud"
      ? [configured, "jarvis red allowed", "jarvis red aloud", "jarvis read allowed"]
      : [configured];

    if (aliases.some(phrase => phrase && (spoken === phrase || spoken.endsWith(" " + phrase)))) {
      return key;
    }
  }

  return "";
}
