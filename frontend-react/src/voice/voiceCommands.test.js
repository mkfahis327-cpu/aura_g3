import test from "node:test";
import assert from "node:assert/strict";
import { matchVoiceCommand, normalizeVoiceCommand } from "./voiceCommands.js";

const defaults = {
  sleep: "jarvis sleep",
  stop: "jarvis stop",
  read_aloud: "jarvis read aloud",
  stop_read: "jarvis stop read",
};

test("normalizes punctuation and repeated whitespace", () => {
  assert.equal(normalizeVoiceCommand("Jarvis,   READ   ALOUD!"), "jarvis read aloud");
});

test("recognizes configured read aloud command and Whisper variants", () => {
  for (const phrase of [
    "Jarvis read aloud",
    "Jarvis, red allowed",
    "Jarvis red aloud",
    "Jarvis read allowed",
    "Please Jarvis red allowed",
  ]) {
    assert.equal(matchVoiceCommand(phrase, defaults), "read_aloud", phrase);
  }
});

test("recognizes sleep and stop commands", () => {
  assert.equal(matchVoiceCommand("Jarvis sleep", defaults), "sleep");
  assert.equal(matchVoiceCommand("Jarvis stop", defaults), "stop");
});

test("checks stop read before read aloud", () => {
  assert.equal(matchVoiceCommand("Jarvis stop read", defaults), "stop_read");
});

test("supports phrases configured through environment settings", () => {
  const custom = { ...defaults, read_aloud: "computer speak answer" };
  assert.equal(matchVoiceCommand("Computer, speak answer", custom), "read_aloud");
});

test("does not match empty or unrelated speech", () => {
  assert.equal(matchVoiceCommand("", defaults), "");
  assert.equal(matchVoiceCommand("Open the browser", defaults), "");
});
