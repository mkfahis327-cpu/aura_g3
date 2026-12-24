import test from "node:test";
import assert from "node:assert/strict";
import { matchVoiceCommand, normalizeVoiceCommand } from "./voiceCommands.js";

const defaults = {
  sleep: "jarvis sleep",
  stop: "jarvis stop",
  read_aloud: "jarvis read aloud",
};

test("normalizes punctuation and repeated whitespace", () => {
  assert.equal(normalizeVoiceCommand("Jarvis,   READ   ALOUD!"), "jarvis read aloud");
});

test("recognizes common Whisper variations of the read aloud command", () => {
  for (const phrase of [
    "Jarvis read aloud",
    "Jarvis read out loud",
    "Jarvis read a loud",
    "Jarvis, read allowed",
    "Jarvis red aloud",
    "Jarvis red allowed",
    "Please Jarvis red allowed",
    "Read aloud",
    "Read out loud",
    "Read allowed",
    "Red allowed",
  ]) {
    assert.equal(matchVoiceCommand(phrase, defaults), "read_aloud", phrase);
  }
});

test("recognizes sleep and stop commands", () => {
  assert.equal(matchVoiceCommand("Jarvis sleep", defaults), "sleep");
  assert.equal(matchVoiceCommand("Jarvis stop", defaults), "stop");
});

test("does not recognize the removed stop read voice command", () => {
  assert.equal(matchVoiceCommand("Jarvis stop read", defaults), "");
});

test("supports phrases configured through environment settings", () => {
  const custom = { ...defaults, read_aloud: "computer speak answer" };
  assert.equal(matchVoiceCommand("Computer, speak answer", custom), "read_aloud");
});

test("does not match empty or unrelated speech", () => {
  assert.equal(matchVoiceCommand("", defaults), "");
  assert.equal(matchVoiceCommand("Open the browser", defaults), "");
});
